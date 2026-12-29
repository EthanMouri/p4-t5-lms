from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import json
import sqlite3
import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from project4.contracts import Chunk, Evidence, Page, Principal, Problem
from project4.module1_ingestion.ingestion import Ingestion, extract, MAX_BYTES, VisibleHTML
from project4.module2_embeddings.embedding import HashEmbedder, OllamaEmbedder, chunk_pages, terms
from project4.module3_retrieval.store import Store
from project4.module4_rag.rag import ABSTAIN, ExtractiveAnswer, OllamaAnswer, RAG, Sessions, validate_quotes
from project4.module5_api.app import create_app, local_app, token_from
from project4.module6_evaluation.metrics import Metrics
from project4.module6_evaluation.p3_client import P3Client

@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "rag.sqlite3")

@pytest.fixture
def ingest(store):
    return Ingestion(store, HashEmbedder())

def problem(status):
    return pytest.raises(Problem, match=".")

def assert_problem(status, fn, *args, **kwargs):
    with problem(status) as exc:
        fn(*args, **kwargs)
    assert exc.value.status == status

@pytest.mark.parametrize("name,raw,status", [
    ("", b"x",400), ("../x.txt",b"x",400),("a\\x.txt",b"x",400),
    ("." , b"x",400), ("a"*181+".txt",b"x",400),("a.exe",b"x",415),
    ("a.txt",b"",400),("a.txt", b"a"*(MAX_BYTES+1),413),("a.txt",b"\xff",415),
    ("a.txt",b"a\x00b",415),("a.pdf",b"not PDF",415),("a.pdf",b"%PDF-1.0",415),
    ("a.txt",b"   ",400),("long.txt",b"word "*50001,400),
])
def test_validation(name,raw,status):
    assert_problem(status,extract,name,raw)

def test_formats(tmp_path):
    assert extract("test.MD", b"# Heading")[0] == [Page("# Heading",1)]
    html=b"<head>hidden</head><p>Java</p><style>bad</style><script>hide</script><template>secret</template>visible</head>"
    assert extract("lesson.html",html)[0][0].text=="Java visible"
    writer=PdfWriter(); writer.add_blank_page(width=100,height=100)
    path=tmp_path/"blank.pdf"; writer.write(path)
    assert_problem(400,extract,"blank.pdf",path.read_bytes())
    writer.encrypt("password"); writer.write(path)
    assert_problem(415,extract,"encrypted.pdf",path.read_bytes())

def test_chunks_embeddings():
    assert terms("What is Java? C++ _Python") == ["java","c","python"]
    pages=[Page("a b c d e f g",1),Page("",2)]
    chunks=chunk_pages("d",2,pages,size=4,overlap=1)
    assert [c.text for c in chunks]==["a b c d","d e f g"]
    assert chunks[1].id=="d-v2-p1-c3"
    assert chunk_pages("x",1,[Page("hello",3)])[0].page==3
    for size,overlap in [(1,0),(4,-1),(3,3)]:
        with pytest.raises(ValueError): chunk_pages("x",1,pages,size,overlap)
    model=HashEmbedder()
    assert sum(v*v for v in model.embed("java java")) == 1
    assert sum(model.embed("what is the")) == 0

def mock_http(fn):
    return httpx.Client(base_url="http://127.0.0.1:8080",transport=httpx.MockTransport(fn))

@pytest.mark.parametrize("data,status", [({"embeddings":[[3,4]]},200),({"embeddings":[[]]},503),
    ({"embeddings":[[0,0]]},503),({"embeddings":[["x"]]},503),
    ({"embeddings":[[float("inf")]]},503),({"embeddings":[]},503),({},503)])
def test_ollama_embeddings(data,status):
    if status==200:
        model=OllamaEmbedder(mock_http(lambda r:httpx.Response(200,json=data)), "test")
        assert model.embed("query")==[.6,.8]
        assert model.model=="ollama:test"
    elif "inf" in str(data):
        model=OllamaEmbedder(mock_http(lambda r:httpx.Response(200,content=b'{"embeddings":[[Infinity]]}')), "x")
        assert_problem(503,model.embed,"x")
    else:
        model=OllamaEmbedder(mock_http(lambda r:httpx.Response(200,json=data)), "x")
        assert_problem(503,model.embed,"x")

def test_ollama_unavailable():
    model=OllamaEmbedder(mock_http(lambda r:httpx.Response(500)), "x")
    assert_problem(503, model.embed,"x")

def test_storage_lifecycle_permissions(ingest,store):
    global_doc=ingest.upload("policy.md",b"Java prerequisites require programming knowledge.",None,1)
    assert global_doc["version"]==1 and global_doc["chunk_count"]==1 and not global_doc["duplicate"]
    assert ingest.upload("policy.md",b"Java prerequisites require programming knowledge.",None,1)["duplicate"]
    private=ingest.upload("policy.md",b"Java restricted course secrets.",7,2)
    embed=HashEmbedder()
    def search(course): return store.search(embed.embed("Java"),embed.model,course)
    assert [e.document for e in search(None)]==["policy.md"]
    assert {e.chunk.document_id for e in search(7)}=={global_doc["id"],private["id"]}
    assert len(search(8))==1
    assert len(store.list_documents(7))==2 and len(store.list_documents(8))==1
    assert store.search([1],"missing",7)==[]
    assert store.search([1],embed.model,7)==[]
    evidence=search(None)[0]
    assert store.source(global_doc["id"],evidence.chunk.id,None)==Evidence(evidence.chunk,evidence.document,1,None)
    assert_problem(404,store.source,private["id"],search(7)[0].chunk.id,None)
    updated=ingest.upload("policy.md",b"Java prerequisites changed.",None,2)
    assert updated["id"]==global_doc["id"] and updated["version"]==2
    assert_problem(404,store.source,global_doc["id"],evidence.chunk.id,None)
    assert ingest.reindex(updated["id"],2)["version"]==3
    assert_problem(409,ingest.upload,"policy.md",b"x",None,1,False,1)
    assert_problem(409,ingest.upload,"new.md",b"x",None,1,False,1)
    store.remove(private["id"],2)
    assert_problem(404,store.remove,private["id"],2)
    assert_problem(404,store.metadata,private["id"])
    assert_problem(404,store.original,private["id"])
    with store.connection() as db:
        assert [r["action"] for r in db.execute("SELECT action FROM audit")]==["upload","upload","upload","reindex","delete"]

def test_atomic_failure_and_concurrency(ingest,store):
    doc=ingest.upload("a.txt",b"Java study",None,1)
    saved=store.original(doc["id"])
    c=Chunk("xx",doc["id"],2,"x",1)
    assert_problem(409,store.save,saved,[(c,[1])],2,1,"upload")
    collision={**saved,"id":"new"}
    assert_problem(409,store.save,collision,[],None,1,"upload")
    class Broken:
        model="broken"
        def embed(self,text): raise Problem(503,"broken")
    assert_problem(503,Ingestion(store,Broken()).upload,"a.txt",b"different",None,1)
    assert store.metadata(doc["id"])["version"]==1

def test_model_change_and_sql_scores(ingest,store):
    doc=ingest.upload("a.txt",b"Java study",None,1)
    class Other(HashEmbedder):
        model="other"
    updated=Ingestion(store,Other()).upload("a.txt",b"Java study",None,1)
    assert updated["version"]==2
    assert not store.search(HashEmbedder().embed("java"),"hash-stem-v2-512",None)
    assert store.search(Other().embed("java"),"other",None)
    with store.connection() as db:
        db.execute("UPDATE chunks SET vector=? WHERE document_id=?", (json.dumps([float("nan")]),doc["id"]))
    assert not store.search([1],"other",None)

def test_sessions(store):
    now=[100]
    sessions=Sessions(store,lambda:now[0])
    sid,history=sessions.load(None,1,None)
    assert history==[]
    for n in range(5):
        sessions.append(sid,1,None,str(n),history)
        _,history=sessions.load(sid,1,None)
    assert history==["2","3","4"]
    assert_problem(404,sessions.load,sid,2,None)
    assert_problem(404,sessions.load,sid,1,1)
    now[0]+=1801
    assert_problem(404,sessions.load,sid,1,None)

def test_answer_validation_and_rag(ingest,store):
    ingest.upload("course.txt",b"Java prerequisites are programming basics. Java uses classes.",None,1)
    actor=Principal(1,"STUDENT","token")
    metrics=Metrics()
    rag=RAG(store,HashEmbedder(),ExtractiveAnswer(),Sessions(store),metrics)
    output=rag.ask(actor,"Java prerequisites?",None,None)
    assert output["grounded"] and "programming basics" in output["answer"]
    assert output["sources"][0]["document"]=="course.txt"
    assert rag.ask(actor,"quasar",None,output["session_id"])["answer"]==ABSTAIN
    assert b"p4_answers" in metrics.render()
    e=Evidence(Chunk("id","doc",1,"exact source",1),"source",.9,None)
    quotes=[{"chunk_id":"id","quote":"exact source"}]
    assert validate_quotes(quotes,[e])==[("exact source",e)]
    for invalid in [None,["str"],[{}],[{"chunk_id":3,"quote":"exact source"}],
                    [{"chunk_id":"id","quote":42}],[{"chunk_id":"evil","quote":"exact source"}],
                    [{"chunk_id":"id","quote":"wrong"}],[{"chunk_id":"id","quote":" "}],
                    [{"chunk_id":"id","quote":"x"*501}]]:
        assert not validate_quotes(invalid,[e])
    assert len(validate_quotes(quotes*2,[e]))==1
    assert ExtractiveAnswer().select("java",[Evidence(Chunk("id","doc",1,"java "+"x"*501,1),"source",.9,None)],[])[0]==[]

def test_ollama_answer():
    seen=[]
    def reply(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200,json={"message":{"content":'{"quotes":[{"chunk_id":"c","quote":"Java"}]}'},
                                        "prompt_eval_count":2,"eval_count":3})
    gen=OllamaAnswer(mock_http(reply),"local")
    e=Evidence(Chunk("c","doc",1,"Java",1),"doc",1,None)
    quotes,tokens=gen.select("What?",[e],["previous"])
    assert quotes==[{"chunk_id":"c","quote":"Java"}] and tokens==5
    assert seen[0]["model"]=="local" and seen[0]["messages"][1]["role"]=="user"
    assert OllamaAnswer(mock_http(lambda r:httpx.Response(200,json={})), "x").select("q",[],[])==([],0)
    assert_problem(503,OllamaAnswer(mock_http(lambda r:httpx.Response(503)), "x").select,"q",[],[])

@pytest.fixture(scope="module")
def signing():
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    jwk=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key())); jwk["kid"]="local"
    now=datetime.now(timezone.utc)
    claims=dict(sub="1",email="one@example.invalid",roles=["STUDENT"],iat=now,exp=now+timedelta(minutes=5),
                iss="http://127.0.0.1:8081",aud=["lms-api"])
    return key,jwk,claims

def make_token(signing, **claims):
    key,jwk,base=signing
    return jwt.encode({**base,**claims},key,algorithm="RS256",headers={"kid":"local"})

def test_p3_jwt(signing):
    _,jwk,_=signing
    p3=P3Client(mock_http(lambda r:httpx.Response(200,json={"keys":[jwk]})))
    t=make_token(signing)
    assert p3.authenticate(t)==Principal(1,"STUDENT",t)
    for bad in ["bad",jwt.encode({"sub":"1"},"x"*32,algorithm="HS256"),
                make_token(signing,roles=["ADMIN","TEACHER"]),make_token(signing,roles="ADMIN"),
                make_token(signing,roles=["UNKNOWN"]),make_token(signing,sub="0"),
                make_token(signing,sub="not-int"),make_token(signing,status="INACTIVE"),
                make_token(signing,aud=["other"]),make_token(signing,iss="other"),
                make_token(signing,exp=datetime.now(timezone.utc)-timedelta(minutes=1))]:
        assert_problem(401,p3.authenticate,bad)
    assert_problem(401,P3Client(mock_http(lambda r:httpx.Response(200,json={"keys":[]}))).authenticate,t)
    assert_problem(401,P3Client(mock_http(lambda r:httpx.Response(200,json={"keys":[{**jwk,"kid":"other"}]}))).authenticate,t)

def test_p3_client_contracts(signing):
    student=Principal(1,"STUDENT","signed")
    teacher=Principal(2,"TEACHER","signed")
    admin=Principal(3,"ADMIN","signed")
    def handler(request):
        assert request.headers["authorization"]=="Bearer signed"
        path=request.url.path
        if path=="/api/classes/enrolled":
            return httpx.Response(200,json=[{"id":7,"title":"Active","courseStatus":"PUBLISHED"},{"id":6,"title":"Old","courseStatus":"ARCHIVED"}])
        if path=="/api/classes/management":
            return httpx.Response(200,json=[{"id":7,"title":"Active"}])
        if path.endswith("/7/modules"):
            return httpx.Response(200,json={"courseId":7,"canManage":True})
        if path.endswith("/8/modules"):
            return httpx.Response(200,json={"courseId":8,"canManage":False})
        if path.endswith("/9/modules"): return httpx.Response(200,json={"courseId":10})
        if path.endswith("/10/modules"): return httpx.Response(401)
        if path.endswith("/11/modules"): return httpx.Response(404)
        return httpx.Response(500)
    p3=P3Client(mock_http(handler))
    assert p3.courses(student)==p3.courses(teacher)==[{"id":7,"title":"Active"}]
    p3.require_course(student,7); p3.require_course(teacher,7,True); p3.require_course(admin,None,True)
    p3.require_course(student,None)
    for actor,course,manage,status in [(student,None,True,403),(student,7,True,403),(teacher,8,True,403),
                                       (student,9,False,503),(student,10,False,401),(student,11,False,403),(student,12,False,503)]:
        assert_problem(status,p3.require_course,actor,course,manage)
    assert_problem(503,P3Client(mock_http(lambda r:httpx.Response(200,json=[{}]))).courses,student)

@pytest.fixture
def api(store,signing):
    _,jwk,_=signing
    def handler(request):
        if request.url.path=="/.well-known/jwks.json": return httpx.Response(200,json={"keys":[jwk]})
        claim=jwt.decode(request.headers["authorization"].split()[1],options={"verify_signature":False})
        role=claim["roles"][0]
        if request.url.path=="/api/classes/enrolled": return httpx.Response(200,json=[{"id":7,"title":"Java","courseStatus":"PUBLISHED"}])
        if request.url.path=="/api/classes/management": return httpx.Response(200,json=[{"id":7,"title":"Java"}])
        if request.url.path.endswith("/7/modules"): return httpx.Response(200,json={"courseId":7,"canManage":role!="STUDENT","modules":[]})
        return httpx.Response(403)
    p3=P3Client(mock_http(handler))
    client=TestClient(create_app(store,p3,HashEmbedder(),ExtractiveAnswer()))
    return client, {role:{"Authorization":"Bearer "+make_token(signing,roles=[role],sub=str(i))}
                    for i,role in enumerate(("ADMIN","TEACHER","STUDENT"),1)}

def test_api_complete(api):
    c, roles=api; a,t,s=(roles[x] for x in ("ADMIN","TEACHER","STUDENT"))
    assert c.get("/health").json()["status"]=="UP"
    assert c.get("/metrics").status_code==200
    assert c.get("/api/v1/knowledge/health",headers=a).status_code==200
    assert c.get("/api/v1/knowledge/courses",headers=s).json()==[{"id":7,"title":"Java"}]
    assert c.get("/api/v1/documents").status_code==401
    assert c.get("/api/v1/documents",headers={"Authorization":"Basic x"}).status_code==401
    def upload(headers,course=None,approve=True):
        data={"approved":str(approve).lower()}
        if course: data["course_id"]=str(course)
        return c.post("/api/v1/documents",headers=headers,files={"file":("java.txt",b"Java requires programming basics.")},data=data)
    assert upload(s).status_code==403
    assert upload(t).status_code==403
    assert upload(t,7,False).status_code==400
    assert upload(t,8).status_code==403
    global_doc=upload(a).json()
    course=upload(t,7).json()
    assert upload(t,7).json()["duplicate"]
    assert c.get("/api/v1/documents",headers=s).json()[0]["id"]==global_doc["id"]
    assert len(c.get("/api/v1/documents?course_id=7",headers=s).json())==2
    assert c.get("/api/v1/documents?course_id=0",headers=s).status_code==400
    assert c.get("/api/v1/documents?course_id=8",headers=s).status_code==403
    assert c.get(f"/api/v1/documents/{course['id']}",headers=s).status_code==200
    assert c.delete(f"/api/v1/documents/{course['id']}",headers=s).status_code==404
    assert c.delete(f"/api/v1/documents/{global_doc['id']}",headers=t).status_code==404
    assert c.post("/api/v1/ask",headers=s,json={"question":"Java", "course_id":8}).status_code==403
    assert c.post("/api/v1/ask",headers=s,json={"question":"   "}).status_code==400
    answer=c.post("/api/v1/ask",headers=s,json={"question":"Java", "course_id":7}).json()
    assert answer["grounded"]
    source=answer["sources"][0]
    assert c.get(f"/api/v1/documents/{source['document_id']}/source/{source['chunk_id']}",headers=s).json()["text"]
    assert c.get(f"/api/v1/documents/{source['document_id']}/source/missing",headers=s).status_code==404
    assert c.post("/api/v1/ask",headers=a,json={"question":"Java","course_id":7,"session_id":answer["session_id"]}).status_code==404
    assert c.post("/api/v1/reindex",headers=t,json={"document_ids":[course["id"]]}).json()[0]["version"]==2
    assert c.delete(f"/api/v1/documents/{course['id']}",headers=t).status_code==204
    assert c.get(f"/api/v1/documents/{course['id']}",headers=s).status_code==404
    assert c.post("/api/v1/reindex",headers=t,json={"document_ids":[course["id"]]}).status_code==404
    assert c.get("/metrics").headers["x-request-id"]

def test_cookie_origin(api):
    c,roles=api
    c.cookies.set("access_token",roles["ADMIN"]["Authorization"].split()[1])
    assert c.get("/api/v1/documents").status_code==200
    for headers in [{},{"Origin":"https://evil.invalid"},{"Referer":"https://evil.invalid/a"},{"Referer":"http://["}]:
        assert c.post("/api/v1/ask",headers=headers,json={"question":"Java"}).status_code==403
    for headers in [{"Origin":"http://localhost:5173"},{"Referer":"http://localhost:5173/dashboard"}]:
        assert c.post("/api/v1/ask",headers=headers,json={"question":"Java"}).status_code==200

def test_setup(monkeypatch,tmp_path):
    monkeypatch.setenv("P4_DATABASE",str(tmp_path/"local.sqlite"))
    for mode,emb in [("extractive","hash"),("ollama","ollama")]:
        monkeypatch.setenv("P4_ANSWER_MODE",mode); monkeypatch.setenv("P4_EMBEDDINGS",emb)
        with TestClient(local_app()) as c:
            assert c.get("/health").json()["answer_mode"]==mode
    monkeypatch.setenv("P4_ANSWER_MODE","bad")
    with pytest.raises(ValueError): local_app()

def test_safe_500(store):
    class BrokenP3:
        def authenticate(self, token): raise RuntimeError("secret")
    with TestClient(create_app(store,BrokenP3(),HashEmbedder(),ExtractiveAnswer()),raise_server_exceptions=False) as c:
        response=c.get("/api/v1/documents",headers={"Authorization":"Bearer x"})
        assert response.status_code==500 and "secret" not in response.text

def test_published_lesson_import(store,signing,monkeypatch):
    _,jwk,_=signing
    lesson="ac6e2a1c-113f-4e56-8ee6-78da37c1ce28"
    published={"name":"Java classes", "learningObjectives":["Learn classes"],
               "description":{"type":"doc","content":[{"type":"paragraph","content":[{"type":"text","text":"Java uses classes to organize code."}]}]},
               "practiceSolution":{"type":"text","text":"SECRET ANSWER"},
               "realWorldExample":{"type":"text","text":"A class models an object."},
               "implementation":{"type":"text","text":12}, "practiceActivity":None}
    state={"gone":False,"bad":False,"failure":False,"bad_editor":False}
    def handler(r):
        path=r.url.path
        if path=="/.well-known/jwks.json": return httpx.Response(200,json={"keys":[jwk]})
        role=jwt.decode(r.headers["authorization"].split()[1],options={"verify_signature":False})["roles"][0]
        if path.endswith("/7/modules"):
            return httpx.Response(200,json={"courseId":7,"canManage":role!="STUDENT","modules":[{"items":[
                {"kind":"lesson","lessonId":lesson,"title":"Java classes"},{"kind":"assessment"}]}]})
        if path.endswith("/editor"):
            return httpx.Response(200,json={"id":"bad" if state["bad_editor"] else lesson,"courseId":7})
        if state["gone"]: return httpx.Response(404)
        if state["failure"]: return httpx.Response(503)
        return httpx.Response(200,json={"id":"bad" if state["bad"] else lesson,"courseId":7,"content":published})
    p3=P3Client(mock_http(handler))
    actor=Principal(1,"ADMIN",make_token(signing,roles=["ADMIN"]))
    assert_problem(400,p3.published_lesson,actor,7,"bad")
    assert_problem(400,p3.published_lesson,actor,7,lesson.replace("-",""))
    state["bad"]=True
    assert_problem(503,p3.published_lesson,actor,7,lesson)
    state["bad"]=False
    assert b"SECRET ANSWER" not in p3.published_lesson(actor,7,lesson)
    assert_problem(503,P3Client(mock_http(lambda r:httpx.Response(200,json={"courseId":7,"canManage":True}))).published_lessons,actor,7)
    admin={"Authorization":"Bearer "+actor.token}
    student={"Authorization":"Bearer "+make_token(signing,sub="2")}
    c=TestClient(create_app(store,p3,HashEmbedder(),ExtractiveAnswer()))
    assert c.get("/api/v1/knowledge/courses/7/lessons",headers=admin).json()==[{"id":lesson,"title":"Java classes","enabled":True}]
    assert c.get("/api/v1/knowledge/courses/7/lessons",headers=student).status_code==403
    body={"course_id":7,"lesson_id":lesson,"approved":True}
    assert c.post("/api/v1/knowledge/import-lesson",headers=admin,json={**body,"approved":False}).status_code==400
    assert c.post("/api/v1/knowledge/import-lesson",headers=student,json=body).status_code==403
    # A learner's first question automatically indexes the published snapshot.
    first=c.post("/api/v1/ask",headers=student,json={"question":"Java classes","course_id":7}).json()
    assert first["grounded"] and first["sources"][0]["lesson_id"]==lesson
    doc=c.post("/api/v1/knowledge/import-lesson",headers=admin,json=body).json()
    assert doc["lesson_id"]==lesson and doc["chunk_count"]==1
    assert c.post("/api/v1/knowledge/import-lesson",headers=admin,json=body).json()["duplicate"]
    assert_problem(400,Ingestion(store,HashEmbedder()).upload,"p3-lesson-hijack.txt",b"x",7,1)
    ans=c.post("/api/v1/ask",headers=student,json={"question":"Java classes", "course_id":7}).json()
    assert ans["grounded"] and ans["sources"][0]["lesson_id"]==lesson
    ref=ans["sources"][0]
    link=f"/api/v1/documents/{doc['id']}/source/{ref['chunk_id']}"
    assert c.get(link,headers=student).status_code==200
    assert c.post("/api/v1/ask",headers=student,json={"question":"Java classes"}).json()["answer"]==ABSTAIN
    published["description"]={"type":"text","text":"New Java classes explanation."}
    assert c.get(link,headers=student).status_code==404
    assert c.get(f"/api/v1/documents/{doc['id']}",headers=student).status_code==404
    assert c.get("/api/v1/documents?course_id=7",headers=student).json()==[]
    assert c.get("/api/v1/documents?course_id=7",headers=admin).json()
    refreshed=c.post("/api/v1/ask",headers=student,json={"question":"New Java classes explanation","course_id":7}).json()
    assert refreshed["grounded"] and refreshed["sources"][0]["version"]==2
    assert c.post("/api/v1/reindex",headers=admin,json={"document_ids":[doc["id"]]}).json()[0]["version"]==3
    path=f"/api/v1/knowledge/courses/7/lessons/{lesson}"
    assert c.get(path+"/indexing",headers=admin).json()=={"enabled":True}
    assert c.put(path+"/indexing",headers=student,json={"enabled":False}).status_code==403
    assert c.post(path+"/sync",headers=student).status_code==403
    assert c.put(path+"/indexing",headers=admin,json={"enabled":"false"}).status_code==400
    state["bad_editor"]=True
    assert c.get(path+"/indexing",headers=admin).status_code==503
    state["bad_editor"]=False
    assert c.put(path+"/indexing",headers=admin,json={"enabled":False}).json()=={"enabled":False}
    assert Store(store.path).lesson_enabled(7,lesson) is False
    assert c.get(path+"/indexing",headers=admin).json()=={"enabled":False}
    assert c.get("/api/v1/knowledge/courses/7/lessons",headers=admin).json()[0]["enabled"] is False
    assert c.get("/api/v1/documents?course_id=7",headers=student).json()==[]
    assert c.post(path+"/sync",headers=admin).json() is None
    assert c.post("/api/v1/knowledge/import-lesson",headers=admin,json=body).status_code==409
    assert c.post("/api/v1/ask",headers=student,json={"question":"Java classes","course_id":7}).json()["answer"]==ABSTAIN
    assert c.put(path+"/indexing",headers=admin,json={"enabled":True}).json()=={"enabled":True}
    doc=c.post(path+"/sync",headers=admin).json()
    assert doc["lesson_id"]==lesson
    assert c.post(path+"/sync",headers=admin).json()["duplicate"]
    state["gone"]=True
    assert c.get(f"/api/v1/documents/{doc['id']}",headers=student).status_code==404
    assert not c.post("/api/v1/ask",headers=student,json={"question":"Java classes","course_id":7}).json()["grounded"]
    state["gone"]=False; state["failure"]=True
    assert c.get(f"/api/v1/documents/{doc['id']}",headers=student).status_code==503
    assert c.post("/api/v1/ask",headers=student,json={"question":"Java classes","course_id":7}).status_code==503
    state["failure"]=False
    # Simulate the preference changing after the source metadata was loaded.
    metadata = store.metadata
    def opt_out_after_metadata(doc_id):
        result = metadata(doc_id)
        store.set_lesson_enabled(7,lesson,False,1)
        return result
    with monkeypatch.context() as patch:
        patch.setattr(store,"metadata",opt_out_after_metadata)
        assert c.get(f"/api/v1/documents/{doc['id']}",headers=student).status_code==404
    store.set_lesson_enabled(7,lesson,True,1)
    doc=c.post(path+"/sync",headers=admin).json()
    assert c.delete(f"/api/v1/documents/{doc['id']}",headers=admin).status_code==204
    assert not store.lesson_enabled(7,lesson)

def test_document_unauthorized_and_provider_error(store,signing):
    _,jwk,_=signing
    doc=Ingestion(store,HashEmbedder()).upload("course.txt",b"restricted",7,1)
    actor={"Authorization":"Bearer "+make_token(signing)}
    def handler(r):
        if r.url.path=="/.well-known/jwks.json": return httpx.Response(200,json={"keys":[jwk]})
        return httpx.Response(503)
    c=TestClient(create_app(store,P3Client(mock_http(handler)),HashEmbedder(),ExtractiveAnswer()))
    assert c.get(f"/api/v1/documents/{doc['id']}",headers=actor).status_code==503


def test_rate_limit_and_swagger(api):
    from project4.module5_api.rate_limit import RateLimiter
    now=[0]
    limiter=RateLimiter(lambda:now[0])
    limiter.check(1,"ask",1)
    assert_problem(429,limiter.check,1,"ask",1)
    limiter.check(2,"ask",1)
    now[0]=61
    limiter.check(1,"ask",1)
    c,roles=api
    schema=c.get("/openapi.json").json()
    assert "HTTPBearer" in schema["components"]["securitySchemes"]
    assert "APIKeyCookie" in schema["components"]["securitySchemes"]
    for _ in range(30):
        assert c.post("/api/v1/ask",headers=roles["STUDENT"],json={"question":"Java"}).status_code==200
    limited=c.post("/api/v1/ask",headers=roles["STUDENT"],json={"question":"Java"})
    assert limited.status_code==429 and limited.headers["retry-after"]=="60"

def test_gateway_config():
    import yaml
    root=Path(__file__).resolve().parents[2]
    config=yaml.safe_load((root/"platform/api-gateway/src/main/resources/application.yml").read_text())
    routes=config["spring"]["cloud"]["gateway"]["server"]["webflux"]["routes"]
    route=next(item for item in routes if item["id"]=="knowledge-assistant-api")
    assert route["uri"]=="http://127.0.0.1:8087"
    assert set(route["predicates"][0].removeprefix("Path=").split(","))=={"/api/v1/ask","/api/v1/documents","/api/v1/documents/**","/api/v1/reindex","/api/v1/knowledge/**"}
    assert route["order"]<min(item.get("order",0) for item in routes if item is not route)

def test_opt_out_blocks_inflight_index(store):
    lesson="ac6e2a1c-113f-4e56-8ee6-78da37c1ce28"
    store.set_lesson_enabled(7,lesson,False,1)
    assert_problem(409,Ingestion(store,HashEmbedder()).upload,
                   f"p3-lesson-{lesson}.txt",b"Lesson",7,1,lesson_id=lesson)
    assert store.list_documents(7)==[]
