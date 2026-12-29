"""Contextual assistant behavior, realistic gateway data and authorization regressions."""
import json
from datetime import datetime, timezone
from pathlib import Path
import httpx
import pytest
from fastapi.testclient import TestClient
from project4.contracts import Principal, Problem, Chunk, Evidence
from project4.module1_ingestion.ingestion import Ingestion
from project4.module2_embeddings.embedding import HashEmbedder, chunk_pages
from project4.module3_retrieval.store import Store
from project4.module4_rag.assistant import ContextAssistant, Conversations, REFUSAL, WITHDRAWN, schedule, choose_module
from project4.module4_rag.rag import ABSTAIN, OllamaAnswer, ExtractiveAnswer
from project4.module5_api.app import create_app
from project4.module6_evaluation.metrics import Metrics
from project4.module6_evaluation.p3_client import tiptap_text
from project4.contracts import Page

NOW = datetime(2026, 12, 29, tzinfo=timezone.utc)
L1 = "83d3e262-fd55-43f3-a1df-32118d4ec7ef"
L2 = "a638ed2b-21dd-44e8-963f-b846d9076bf8"
L3 = "2c535652-278f-4af2-b96f-39d0ccab1239"
STUDENT = Principal(7, "STUDENT", "student")
OTHER = Principal(8, "STUDENT", "other")
ADMIN = Principal(9, "ADMIN", "admin")
def item(lid,title):
    return {"kind":"lesson","lessonId":lid,"title":title}
def assessment(id,title,**kw):
    return {"id":id,"title":title,"archived":False,"completed":False,"attemptsRemaining":2,
            "activeAttemptId":None,"dueAt":"2026-12-30T15:00:00Z","startAt":"2026-12-28T12:00:00Z",
            # The assistant must not copy description, questions or answers from metadata.
            "description":"SECRET ASSESSMENT ANSWERS","questions":["SECRET QUESTIONS"], **kw}
def course(cid,title,modules,assessments):
    return {"courseId":cid,"courseTitle":title,"modules":modules,
            "assessments":{str(a["id"]):a for a in assessments},"assessmentsAvailable":True,"canManage":True}
def module(name,items):
    return {"name":name,"items":items}
def aitem(id):
    return {"kind":"assessment","assessmentId":id,"title":"Quiz"}

class P3:
    def __init__(self):
        self.denied=set()
        self.failed=set()
        self.content={
            L1:b"# Arithmetic and Percentage Calculations\n\n## Learning objectives\n\nUse arithmetic expressions.\n\nUnderstand integer division.\n\n## Lesson content\n\nInteger division discards the fractional part. Parentheses make formulas easier to read.\n\n```java\nint result = (5 + 4) / 2;\n    System.out.println(result);\n```",
            L2:b"# Types and Strings\n\n## Learning objectives\n\nExplain strings and numeric types.\n\n## Lesson content\n\nStrings represent text.",
            L3:b"SECRET PRIVATE COURSE advanced photography."
        }
        self.courses_data={
            2:course(2,"Java Foundations",[module("Arithmetic and calculations",[item(L1,"Arithmetic and Percentage Calculations"),aitem(12)]),
                                         module("Types and Strings",[item(L2,"Types and Strings"),aitem(13)])],
                   [assessment(12,"Arithmetic quiz"),assessment(13,"Types quiz",dueAt="2027-01-01T10:00:00Z")]),
            99:course(99,"Private Photography",[module("Lighting",[item(L3,"Lighting")])],[])
        }
        self.calls=[]
    def authenticate(self,token):
        return {"student":STUDENT,"other":OTHER,"admin":ADMIN}[token]
    def courses(self,actor):
        ids=[2,99] if actor==ADMIN else [2] if actor==STUDENT else []
        return [{"id":i,"title":self.courses_data[i]["courseTitle"]} for i in ids]
    def require_course(self,actor,cid,manage=False):
        if cid is None:return None
        if cid in self.failed:raise Problem(503,"Unavailable")
        if cid in self.denied or cid not in {c["id"] for c in self.courses(actor)}:raise Problem(403,"Denied")
        return self.courses_data[cid]
    def published_lesson(self,actor,cid,lid):
        self.require_course(actor,cid)
        self.calls.append((cid,lid))
        if lid not in self.content:raise Problem(403,"Gone")
        return self.content[lid]
    def published_lessons(self,actor,cid,manage=False):
        return [{"id":i["lessonId"],"title":i["title"]} for m in self.require_course(actor,cid)["modules"] for i in m["items"] if i["kind"]=="lesson"]

@pytest.fixture
def setup(tmp_path):
    store=Store(tmp_path/"assistant.sqlite")
    p3=P3()
    embed=HashEmbedder()
    ingestion=Ingestion(store,embed)
    ingestion.upload("policy.md",b"Password resets are handled by the LMS administrator. Java prerequisites include programming fundamentals.",None,9)
    ingestion.upload("private.txt",b"SECRET PRIVATE COURSE",99,9)
    def sync(actor,cid,lid):
        if not store.lesson_enabled(cid,lid) or lid not in p3.content:return None
        return ingestion.upload(f"p3-lesson-{lid}.txt",p3.published_lesson(actor,cid,lid),cid,actor.user_id,lesson_id=lid)
    def current(doc,actor):
        if doc["lesson_id"] is None:return True
        return store.lesson_enabled(doc["course_id"],doc["lesson_id"]) and doc["lesson_id"] in p3.content and __import__("hashlib").sha256(p3.published_lesson(actor,doc["course_id"],doc["lesson_id"])).hexdigest()==doc["checksum"]
    service=ContextAssistant(store,p3,embed,ExtractiveAnswer(),Metrics(),sync,current,lambda:NOW.timestamp())
    return store,p3,embed,ingestion,service

def mock_model(handler):
    return OllamaAnswer(httpx.Client(base_url="http://fake",transport=httpx.MockTransport(handler)),"qwen2.5:7b")
def response(answer,cites):
    return httpx.Response(200,json={"message":{"content":json.dumps({"answer":answer,"citations":cites})},"prompt_eval_count":123,"eval_count":42})

@pytest.mark.parametrize("question",["Explain why whole-number quotient calculations are useful","Give an example of arithmetic in Java",
                                    "Why is integer division useful? And how do parentheses help?"])
def test_semantic_full_passages_and_generated_explanations(setup,question):
    store,p3,embed,ingestion,service=setup
    calls=[]
    # Simulate semantic similarity even for paraphrases with zero lexical overlap.
    class Semantic:
        model="semantic"
        def embed(self,text):return [1.]
    service.embedder=Semantic()
    from project4.module1_ingestion.ingestion import Ingestion
    ingest=Ingestion(store,service.embedder)
    service.sync_lesson=lambda actor,cid,lid:ingest.upload(f"p3-lesson-{lid}.txt",p3.published_lesson(actor,cid,lid),cid,actor.user_id,lesson_id=lid)
    def model(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        assert payload["question"]==question
        assert "SECRET" not in str(payload)
        assert any("System.out.println" in e["text"] and "\n    " in e["text"] for e in payload["sources"])
        calls.append(payload)
        idx=next(e["number"] for e in payload["sources"] if "Integer division" in e["text"])
        return response("## Why it matters\nWhole-number division is useful.\n```java\nint n = 9 / 2;\n    System.out.println(n);\n```",[idx])
    service.generator=mock_model(model)
    result=service.ask(STUDENT,question,course_hint=2,lesson_hint=L1)
    assert result["grounded"] and "Why it matters" in result["answer"]
    assert result["sources"][0]["lesson_id"]==L1 and len(calls)==1

def test_history_followups_reopen_and_permissions(setup):
    store,p3,embed,ingest,svc=setup
    result=svc.ask(STUDENT,"Integer division?",course_hint=2)
    sid=result["session_id"]
    assert result["grounded"]
    assert svc.conversations.list(STUDENT)[0]["id"]==sid
    assert svc.conversations.list(OTHER)==[]
    conv=svc.history(STUDENT,sid)
    assert conv["messages"][0]["response"]["answer"]==result["answer"]
    assert svc.ask(STUDENT,"Explain this",sid)["grounded"]
    assert len(svc.history(STUDENT,sid)["messages"])==2
    with pytest.raises(Problem):svc.history(OTHER,sid)
    with pytest.raises(Problem):svc.conversations.delete(OTHER,sid)
    with pytest.raises(Problem):svc.conversations.save(OTHER,sid,"bad",{},set())
    store.set_lesson_enabled(2,L1,False,9)
    assert svc.history(STUDENT,sid)["messages"][0]["response"]["answer"]==WITHDRAWN
    p3.denied.add(2)
    assert svc.history(STUDENT,sid)["messages"][-1]["response"]["answer"]==WITHDRAWN
    svc.conversations.delete(STUDENT,sid)
    assert not svc.conversations.list(STUDENT)

def test_schedule_and_study_guide(setup):
    store,p3,_,_,svc=setup
    rows=p3.courses_data[2]["assessments"]
    rows["22"]=assessment(22,"Finished quiz",completed=True)
    rows["23"]=assessment(23,"Archived quiz",archived=True)
    rows["24"]=assessment(24,"Exhausted quiz",attemptsRemaining=0)
    rows["25"]=assessment(25,"Old quiz",dueAt="2026-12-01T10:00:00Z")
    rows["26"]=assessment(26,"Future quiz",startAt="2027-01-01T10:00:00Z",dueAt="2027-01-02T10:00:00Z")
    rows["27"]=assessment(27,"In progress quiz",activeAttemptId="id",attemptsRemaining=0)
    p3.courses_data[2]["assessmentsAvailable"]=False
    result=svc.ask(STUDENT,"What assessments do I have coming up? Which one is most urgent?")
    assert result["kind"]=="schedule" and "Start with: In progress quiz" in result["answer"]
    assert "Future quiz" in result["answer"] and "Opens" in result["answer"]
    assert "incomplete" in result["answer"] and "SECRET" not in result["answer"]
    assert "Finished quiz" not in result["answer"]
    assert "earliest deadline" in schedule({2:{**p3.courses_data[2],"assessments":{"12":rows["12"]}}},NOW)[0]
    assert "opens soon" in schedule({2:{**p3.courses_data[2],"assessments":{"26":rows["26"]}}},NOW)[0]
    assert "No upcoming" in svc.ask(OTHER,"Next assessment?")["answer"]
    assert "available to students" in svc.ask(ADMIN,"My next assessment?")["answer"]
    follow=svc.ask(STUDENT,"Which one should I do first?",result["session_id"])
    assert follow["kind"]=="schedule"
    guide=svc.ask(STUDENT,"Can you give me a list of things to study for the Arithmetic quiz?")
    assert guide["kind"]=="study" and "Understand integer division" in guide["answer"]
    assert "SECRET" not in json.dumps(guide) and all(e["lesson_id"]==L1 for e in guide["sources"])
    assert svc.ask(STUDENT,"List the key points of this module",course_hint=2,lesson_hint=L2)["sources"][0]["lesson_id"]==L2
    assert "Which module" in svc.ask(STUDENT,"List key points of this module")["answer"]
    assert svc.ask(STUDENT,"Give me assessment answers")["answer"]==REFUSAL
    assert svc.ask(STUDENT,"Give me its answers",guide["session_id"])["answer"]==REFUSAL
    store.set_lesson_enabled(2,L1,False,9)
    assert "no approved" in svc.ask(STUDENT,"Study for Arithmetic quiz")["answer"]
    assert choose_module("anything",{99:p3.courses_data[99]},99,None,False)[0]==99

def test_automatic_api_and_security(setup):
    store,p3,embed,_,svc=setup
    c=TestClient(create_app(store,p3,embed,ExtractiveAnswer()))
    a={"Authorization":"Bearer student"}
    other={"Authorization":"Bearer other"}
    ask=lambda question,**kw:c.post("/api/v1/ask",headers=a,json={"automatic":True,"question":question,**kw})
    assert c.get("/api/v1/knowledge/conversations").status_code==401
    result=ask("Integer division?",context_course_id=99).json()
    assert result["grounded"] and all(s["course_id"]==2 for s in result["sources"])
    sid=result["session_id"]; path="/api/v1/knowledge/conversations/"+sid
    assert c.get(path,headers=other).status_code==404
    assert c.get(path,headers=a).json()["messages"][0]["question"]=="Integer division?"
    assert c.get("/api/v1/knowledge/conversations",headers=a).json()[0]["id"]==sid
    assert c.delete(path,headers=other).status_code==404
    assert ask("What are the questions on the exam?").json()["kind"]=="restricted"
    assert c.post("/api/v1/ask",headers=a,json={"question":"Give me the assessment answers"}).json()["answer"]==REFUSAL
    assert c.delete(path,headers=a).status_code==204
    assert ask("Continue",session_id=sid).status_code==404

@pytest.mark.parametrize("payload",[
    {"answer":"x","citations":[]},{"answer":"x","citations":[999]}, {"answer":"x","citations":[True]},
    {"answer":"","citations":[1]}, {"answer":12,"citations":[1]}, {"answer":"x","citations":"1"},
    {"answer":"x"*12001,"citations":[1]}, {"x":5}
])
def test_invalid_generated_answers(payload,setup):
    evidence=[Evidence(Chunk("id","d",1,"Integer division discards the fractional part.",1),"doc",.9,2)]
    model=mock_model(lambda _:httpx.Response(200,json={"message":{"content":json.dumps(payload)}}))
    assert model.explain("Why?",evidence,[])[0]==ABSTAIN
    assert model.explain("Why?",[],[])[0]==ABSTAIN

def test_model_errors_and_formatting(setup):
    evidence=[Evidence(Chunk("id","d",1,"Integer division discards the fractional part.",1),"doc",.9,2)]
    assert mock_model(lambda _:httpx.Response(200,json={})).explain("Why?",evidence,[])==(ABSTAIN,[],0)
    with pytest.raises(Problem):mock_model(lambda _:httpx.Response(503)).explain("Why?",evidence,[])
    assert mock_model(lambda _:response("Explanation",[1,1])).explain("Why?",evidence,[])[1]==evidence
    assert ExtractiveAnswer().explain("Missing?",evidence,[])[0]==ABSTAIN
    assert ExtractiveAnswer().explain("Anything",evidence,[],"Guide")[0]=="Guide"
    nodes={"type":"doc","content":[{"type":"paragraph","content":[{"type":"text","text":"first"},{"type":"hardBreak"},{"type":"text","text":"second"}]},
        {"type":"codeBlock","attrs":{"language":"java"},"content":[{"type":"text","text":"int x=1;\n    x++;"}]},
        {"type":"codeBlock","content":[{"type":"text","text":"x"}]}]}
    text="\n".join(tiptap_text(nodes))
    assert "first\nsecond" in text and "```java\nint x=1;\n    x++;\n```" in text
    assert "\n    x++;" in chunk_pages("id",1,[Page(text,1)])[0].text

def test_stale_sources_refreshed_and_retired(setup):
    store,p3,embed,ingest,svc=setup
    result=svc.ask(STUDENT,"Integer division")
    src=result["sources"][0]
    p3.content[L1]+=b"\n\nUpdated division example."
    assert not svc.valid_source(STUDENT,src,svc.accessible(STUDENT))
    refreshed=svc.ask(STUDENT,"Integer division")
    assert refreshed["sources"][0]["version"]==2
    assert not svc.valid_source(STUDENT,src,svc.accessible(STUDENT))
    doc=store.metadata(src["document_id"])
    store.remove(doc["id"],9)
    assert not svc.valid_source(STUDENT,src,svc.accessible(STUDENT))
    p3.failed.add(2)
    with pytest.raises(Problem):svc.accessible(STUDENT)

def test_module_tutor_and_scope_change(setup):
    store,p3,embed,ingest,svc=setup
    svc.generator=mock_model(lambda req:response("## Study these concepts\n- Whole-number calculations.",[1]))
    out=svc.ask(STUDENT,"Prepare for Arithmetic quiz")
    assert out["grounded"] and "Study these concepts" in out["answer"]
    svc.generator=mock_model(lambda req:response("Unsupported",[]))
    assert "Study guide" in svc.ask(STUDENT,"Study for Arithmetic quiz")["answer"]
    store.set_lesson_enabled(2,L1,False,9)
    p3.content.pop(L2)
    assert "no approved" in svc.ask(STUDENT,"Key points of Types and Strings module")["answer"]

def test_search_filters_and_ranking(setup):
    store,p3,embed,ingest,svc=setup
    svc.ask(STUDENT,"Integer division")
    assert not store.search_accessible([1],embed.model,[2],[],[])
    assert not store.search_accessible(embed.embed("private"),embed.model,[],[],["privat"])
    assert all(e.course_id in (2,None) for e in store.search_accessible(embed.embed("integer"),embed.model,[2],[f"2:{L1}"],["integ"],2))
    with store.connection() as db:
        db.execute("UPDATE chunks SET vector=?", (json.dumps([float("inf")]*512),))
    assert not store.search_accessible(embed.embed("integer"),embed.model,[2],[f"2:{L1}"],["integ"],2)

def test_module_ambiguity_and_named_lesson(setup):
    store,p3,embed,ingest,svc=setup
    mods=p3.courses_data[2]["modules"]
    mods.append(module("Types quiz",[item(L2,"Types and Strings"),aitem(13)]))
    assert choose_module("study Types quiz",svc.accessible(STUDENT),2,None,True) is None
    assert choose_module("study Types quiz",svc.accessible(STUDENT),2,L1,True)[1]["name"]=="Arithmetic and calculations"
    # An explicit authorized lesson name contributes indexed evidence.
    result=svc.ask(STUDENT,"Explain Arithmetic and Percentage Calculations",course_hint=2)
    assert result["sources"] and result["sources"][0]["course_id"]==2
    assert svc.ask(STUDENT,"Can you explain this?",course_hint=2,lesson_hint=L1)
    assert not svc.valid_source(OTHER,result["sources"][0],{})
    with pytest.raises(Problem):
        svc.current_import=lambda *_:(_ for _ in ()).throw(Problem(503,"down"))
        svc.valid_source(STUDENT,result["sources"][0],svc.accessible(STUDENT))

def test_multi_lesson_guide_keeps_outline_and_citations(setup):
    store,p3,embed,ingest,svc=setup
    p3.courses_data[2]["modules"][0]["items"].append(item(L2,"Types and Strings"))
    svc.generator=mock_model(lambda _:response("Understand whole-number calculations.",[1]))
    result=svc.ask(STUDENT,"Study for Arithmetic quiz")
    assert "Types and Strings" in result["answer"]
    assert {e["lesson_id"] for e in result["sources"]}=={L1,L2}
    svc.generator=ExtractiveAnswer()
    p3.content[L2]=b"Types have distinct properties." # older/plain imported text with no objective heading
    out=svc.ask(STUDENT,"Study for Arithmetic quiz")
    assert "review the explanations" in out["answer"]

def test_source_becomes_stale_while_model_runs(setup):
    store,p3,embed,ingest,svc=setup
    def model(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        idx=next(e["number"] for e in payload["sources"] if "Integer division" in e["text"])
        store.set_lesson_enabled(2,L1,False,9)
        return response("Integer division explanation",[idx])
    svc.generator=mock_model(model)
    assert svc.ask(STUDENT,"Integer division?")["answer"]==WITHDRAWN

def test_refresh_cache_and_missing_chunk_guide(setup):
    store,p3,embed,ingest,svc=setup
    out=svc.ask(STUDENT,"Integer division?")
    e=store.source(out["sources"][0]["document_id"],out["sources"][0]["chunk_id"],2)
    cache={}
    assert svc.refresh(STUDENT,e,cache)
    assert svc.refresh(STUDENT,e,cache)
    svc.sync_lesson=lambda *_: {"id":"fake"}
    with store.connection() as db:db.execute("delete from chunks")
    assert "no approved" in svc.ask(STUDENT,"Study for Arithmetic quiz")["answer"]

def test_intent_ordinary_programming_and_numbered_quiz(setup):
    _,_,_,_,svc=setup
    assert svc.ask(STUDENT,"Answer question 1")["kind"]=="restricted"
    assert svc.ask(STUDENT,"Explain integer division before assignment")["kind"]=="learning"
    assert svc.ask(STUDENT,"What unit tests should I write first?")["kind"]=="learning"
    assert svc.ask(STUDENT,"Complete my quiz")["kind"]=="restricted"
    assert svc.ask(STUDENT,"What assignments are due?")["kind"]=="schedule"

def test_refresh_missing_and_error(setup):
    store,p3,embed,ingest,svc=setup
    result=svc.ask(STUDENT,"Integer division")
    source=result["sources"][0]
    e=store.source(source["document_id"],source["chunk_id"],2)
    store.remove(source["document_id"],9)
    assert not svc.refresh(STUDENT,e,{})
    svc.store.metadata=lambda *_:(_ for _ in ()).throw(Problem(503,"down"))
    with pytest.raises(Problem):svc.refresh(STUDENT,e,{})

def add_public_lesson(p3, course_id, lid, title, text):
    p3.courses_data[course_id]["modules"][0]["items"].append(item(lid,title))
    p3.content[lid] = text.encode()

def test_reported_followups_never_search_other_courses(setup):
    store,p3,embed,ingest,svc=setup
    for cid,title in ((3,"JavaScript"),(4,"Statistics"),(5,"Photography")):
        p3.courses_data[cid]=course(cid,title,[module(title,[])],[])
    original_courses=p3.courses
    p3.courses=lambda actor: original_courses(actor)+([{"id":cid,"title":p3.courses_data[cid]["courseTitle"]} for cid in (3,4,5)] if actor==STUDENT else [])
    add_public_lesson(p3,3,"js-form","Form submission: Common mistakes",
                      "Prevent form submission with preventDefault. Why does this happen? How would I prevent it?")
    add_public_lesson(p3,4,"stats","Scatterplots: Core ideas",
                      "Scatterplots show paired numerical observations. Summarize everything we just discussed.")
    add_public_lesson(p3,5,"photo","RAW and JPEG", "RAW and JPEG store different data. Color temperature affects colors.")
    questions=["What is integer division?", "Can you give me an example of that?",
               "Why does that happen?", "How would I prevent it?"]
    answers=["Integer division discards the fractional part.",
             "For example, 3 / 4 is 0.",
             "Java uses integer arithmetic when both operands are integers.",
             "Cast an operand before division, for example (double) completed / total."]
    calls=[]
    def model(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        current=payload["question"]
        assert all("p3-lesson-"+L1+".txt" == e["document"] for e in payload["sources"]), payload
        if calls:
            assert payload["previous_turns"][0]["question"] == questions[0]
        calls.append(current)
        return response(answers[questions.index(current)],[1])
    svc.generator=mock_model(model)
    sid=None
    for question, answer in zip(questions, answers):
        result=svc.ask(STUDENT,question,sid)
        assert result["answer"]==answer and result["grounded"]
        assert {s["lesson_id"] for s in result["sources"]}=={L1}
        sid=result["session_id"]
    # No embedding lookup or language-model call is required for the recap.
    svc.generator=mock_model(lambda _:pytest.fail("Recaps must not use the model"))
    recap=svc.ask(STUDENT,"Summarize everything we just discussed.",sid)
    assert recap["grounded"] and {s["lesson_id"] for s in recap["sources"]}=={L1}
    for answer in answers:
        assert answer in recap["answer"]
    for bad in ("Scatterplots","RAW","Form submission","preventDefault"):
        assert bad not in recap["answer"]
    assert calls==questions
    assert svc.ask(STUDENT,"Recap this conversation",sid)["answer"]==recap["answer"]
    assert svc.ask(STUDENT,"What did we talk about?",sid)["answer"]==recap["answer"]
    # An unrelated, explicitly named question can still switch topics.
    svc.generator=ExtractiveAnswer()
    new=svc.ask(STUDENT,"Explain RAW and JPEG",sid)
    assert new["grounded"] and {s["lesson_id"] for s in new["sources"]}=={"photo"}
    store.set_lesson_enabled(2,L1,False,9)
    filtered=svc.ask(STUDENT,"Summarize everything we just discussed.",sid)
    assert "Integer division" not in filtered["answer"] and "RAW" in filtered["answer"]

def test_seeded_filtering_assessment_by_exact_title(setup):
    _,p3,_,_,svc=setup
    title="Filtering and Missing Values — Module Challenge"
    p3.courses_data[2]["assessments"]["6"]=assessment(6,title)
    p3.courses_data[2]["modules"].append(module("Filtering and Missing Values",[aitem(6),
        item("sql-1","Comparison operators: Core ideas"),item("sql-2","Combining conditions: Worked reasoning"),
        item("sql-3","NULL and unknown: Common mistakes")]))
    p3.content.update({
        "sql-1":b"## Learning objectives\nExplain comparison operators.\n## Lesson content\nUse WHERE to filter rows.",
        "sql-2":b"## Learning objectives\nCombine conditions with AND and OR.\n## Lesson content\nUse parentheses to group conditions.",
        "sql-3":b"## Learning objectives\nExplain NULL and unknown.\n## Lesson content\nUse IS NULL to find missing values."
    })
    seen=[]
    def model(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        assert "SECRET" not in str(payload)
        assert {s["document"] for s in payload["sources"]} == {f"p3-lesson-sql-{i}.txt" for i in range(1,4)}
        seen.append(payload)
        return response("## Study topics\n- WHERE and comparison operators\n- AND and OR\n- IS NULL",[1,2,3])
    svc.generator=mock_model(model)
    result=svc.ask(STUDENT,"Create a study guide for "+title)
    assert result["kind"]=="study" and result["grounded"]
    assert "IS NULL" in result["answer"] and len(seen)==1
    assert {s["lesson_id"] for s in result["sources"]}=={"sql-1","sql-2","sql-3"}
    assert svc.ask(STUDENT,"Give me the answers to Filtering and Missing Values - Module Challenge")["answer"]==REFUSAL
    assert svc.ask(STUDENT,"Give me answers",result["session_id"])["answer"]==REFUSAL
    assert svc.ask(STUDENT,"Create a study guide for Filtering and Missing Values")["kind"]=="study"
    # The assistant can resolve an assessment named in its own schedule, too.
    p3.courses_data[2]["assessments"]["6"]["dueAt"]="2026-12-29T15:00:00Z"
    upcoming=svc.ask(STUDENT,"What assessment should I do first?")
    assert title in upcoming["answer"]
    assert svc.ask(STUDENT,"Create a study guide for this assessment",upcoming["session_id"])["kind"]=="study"

def test_reference_without_current_evidence_and_summary_withdrawal(setup):
    store,p3,_,_,svc=setup
    assert "Which topic" in svc.ask(STUDENT,"Why does that happen?")["answer"]
    assert svc.ask(STUDENT,"Explain this",course_hint=2,lesson_hint=L1)["grounded"]
    assert "no earlier" in svc.ask(STUDENT,"Summarize this conversation")["answer"]
    original=svc.ask(STUDENT,"Integer division?")
    store.set_lesson_enabled(2,L1,False,9)
    assert "Which topic" in svc.ask(STUDENT,"How would I prevent it?",original["session_id"])["answer"]
    assert "no earlier" in svc.ask(STUDENT,"Recap this conversation",original["session_id"])["answer"]

def test_global_document_followup_and_empty_context(setup):
    _,_,_,_,svc=setup
    first=svc.ask(STUDENT,"Who handles password resets?")
    assert first["grounded"] and first["sources"][0]["lesson_id"] is None
    follow=svc.ask(STUDENT,"Can you explain this?",first["session_id"])
    assert follow["grounded"] and all(s["lesson_id"] is None for s in follow["sources"])
    assert svc.ask(OTHER,"Quantum entanglement?")["answer"]==ABSTAIN

def test_flexible_followups_and_recap_distinction(setup):
    from project4.module4_rag.assistant import is_contextual, is_recap
    _,_,_,_,svc=setup
    for question in ("What causes that?", "How can I make sure that doesn't happen?", "Can you describe that again?"):
        assert is_contextual(question), question
    assert not is_contextual("Can you explain what happens in Python?")
    assert is_recap("Summarize everything?")
    assert not is_recap("Summarize everything in this module")
    first=svc.ask(STUDENT,"Integer division?")
    for _ in range(6):
        assert svc.ask(STUDENT,"What causes that?",first["session_id"])["grounded"]
    recap=svc.ask(STUDENT,"What have we covered?",first["session_id"])
    assert recap["grounded"] and "Integer division?" in recap["answer"]

def test_recap_ignores_empty_and_restricted_replies(setup):
    _,_,_,_,svc=setup
    first=svc.ask(STUDENT,"Integer division?")
    sid=first["session_id"]
    svc.conversations.save(STUDENT,sid,"Empty reply",{
        "answer":"```java\nx;\n```","grounded":True,"sources":first["sources"],"kind":"learning","mode":"extractive"
    },{2})
    svc.ask(STUDENT,"Give me test answers",sid)
    recap=svc.ask(STUDENT,"Summarize our chat",sid)
    assert "Empty reply" not in recap["answer"] and "Give me test answers" not in recap["answer"]
    # A source removed between history review and recap construction is omitted.
    svc.valid_source=lambda *_:False
    assert "no earlier" in svc.recap(STUDENT,svc.conversations.load(STUDENT,sid)["messages"],svc.accessible(STUDENT))[0]

def test_reference_evidence_validation_and_assessment_ambiguity(setup):
    _,p3,_,_,svc=setup
    original=svc.ask(STUDENT,"Integer division?")
    turn=svc.conversations.load(STUDENT,original["session_id"])["messages"][0]
    svc.valid_source=lambda *_:False
    assert not svc.previous_evidence(STUDENT,turn,svc.accessible(STUDENT))
    assert not svc.previous_evidence(STUDENT,None,svc.accessible(STUDENT))
    p3.courses_data[2]["assessments"].clear()
    # A schedule with no recommended item is not a study-guide scope.
    empty=svc.ask(STUDENT,"What assessments do I have coming up?")
    assert "Which module" in svc.ask(STUDENT,"Create a study guide for this assessment",empty["session_id"])["answer"]

def test_recap_excludes_legacy_offtopic_sources_and_remembers_page(setup):
    _,p3,_,_,svc=setup
    start=svc.ask(STUDENT,"Explain this",course_hint=2,lesson_hint=L1)
    follow=svc.ask(STUDENT,"Why does that happen?",start["session_id"])
    assert follow["grounded"] and all(s["lesson_id"]==L1 for s in follow["sources"])
    # Reproduce a previously persisted answer with an unrelated citation.
    initial=svc.ask(STUDENT,"Integer division?")
    off_topic=svc.ask(STUDENT,"Who handles password resets?")
    svc.conversations.save(STUDENT,initial["session_id"],"How would I prevent it?",{
        **off_topic,"answer":"Password resets are handled by the LMS administrator."
    },set())
    recap=svc.ask(STUDENT,"Summarize our conversation",initial["session_id"])
    assert "Password resets" not in recap["answer"]
    assert all(s["lesson_id"]==L1 for s in recap["sources"])

def test_focus_retry_real_repeated_program_and_causal_fallback():
    text = ("Integer division discards the fractional part. The types of the operands matter. "
            "Dividing one int by another uses integer division. Cast an operand to double before division.")
    evidence=[Evidence(Chunk("id","d",1,text,1),"Java lesson",.9,2)]
    repeated="Integer division discards the fractional part.\n\n```java\npublic class Main {\n  int completed=3;\n  int total=4;\n  int result=completed/total;\n}\n```"
    history=[{"question":"What is integer division?","response":{"answer":repeated}}]
    seen=[]
    def handler(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        seen.append(payload)
        assert "underlying rule" in payload["response_goal"]
        assert "public class Main" not in str(payload["previous_turns"])
        assert payload["previous_turns"][0]["code_numbers_already_used"]==["3","4"]
        return response(repeated,[1])
    out,used,tokens=mock_model(handler).explain("Why does that happen?",evidence,history,topic="Integer division")
    assert "types of the operands matter" in out and "public class" not in out and used==evidence
    assert len(seen)==2 and "revision" in seen[1] and tokens==330
    # A successful retry must replace the duplicate with an actual new example.
    replies=iter([repeated,"For example, 9 / 2 evaluates to 4."])
    out,used,_=mock_model(lambda _:response(next(replies),[1])).explain("Can you give me an example?",evidence,history,topic="Arithmetic")
    assert out=="For example, 9 / 2 evaluates to 4." and used==evidence

def test_study_guide_shared_content_and_no_double_outline(setup):
    _,p3,_,_,svc=setup
    title="Filtering and Missing Values — Module Challenge"
    p3.courses_data[2]["assessments"]["6"]=assessment(6,title)
    p3.courses_data[2]["modules"].append(module("Filtering and Missing Values",[aitem(6),item("sql-a","Conditions"),item("sql-b","Ranges")]))
    common="WHERE keeps rows for which its condition is true. BETWEEN includes both endpoints. AND requires both conditions."
    for lid,topic in [("sql-a","Conditions"),("sql-b","Ranges")]:
        p3.content[lid]=(f"# {topic}\n\n## Learning objectives\n\nExplain {topic}.\n\n## Lesson content\n\n{common}\n\nCheck your understanding\n\nWhich condition is correct?\n\nAnswer: SECRET PRACTICE\n\nA reliable approach\n\nTrace the input and values.").encode()
    def model(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        assert sum(e["text"].count(common) for e in payload["sources"])==1
        assert "SECRET PRACTICE" not in str(payload)
        return response("## Study guide\n- WHERE filters rows.\n- BETWEEN includes both endpoints.",[1,2])
    svc.generator=mock_model(model)
    result=svc.ask(STUDENT,"Create a study guide for "+title)
    assert result["grounded"] and result["answer"].count("Study guide")==1
    assert "Lessons to review" not in result["answer"]
    svc.generator=mock_model(lambda _:response("**Question**: Which one?\n**Answer**: x",[1,2]))
    fallback=svc.ask(STUDENT,"Create a study guide for "+title)
    assert "BETWEEN includes both endpoints." in fallback["answer"]
    assert fallback["answer"].count("BETWEEN includes both endpoints.")==1
    assert "SECRET PRACTICE" not in fallback["answer"]

def test_schedule_short_list_and_explicit_full_list(setup):
    _,p3,_,_,svc=setup
    for n in range(20,29):
        p3.courses_data[2]["assessments"][str(n)]=assessment(n,f"Extra assessment {n}")
    result=svc.ask(STUDENT,"Which assessment should I complete first, and why?")
    assert "one of 10 assessments" in result["answer"] and "Showing 5 of 11" in result["answer"]
    assert result["answer"].count("Due ")==5
    out=svc.ask(STUDENT,"List all upcoming assessments",result["session_id"])
    assert out["answer"].count("Due ")==11 and "Showing" not in out["answer"]

def test_summary_extracts_facts_not_repeated_questions(setup):
    _,_,_,_,svc=setup
    first=svc.ask(STUDENT,"Integer division?")
    common={"sources":first["sources"],"grounded":True,"kind":"learning","mode":"ollama"}
    svc.conversations.save(STUDENT,first["session_id"],"Can you give me an example of that?",{
        **common,"answer":"Sure! Here's an example to illustrate integer division. For example, 9 / 2 is 4. Integer division discards the fractional part."
    },{2})
    svc.conversations.save(STUDENT,first["session_id"],"Why does that happen?",{
        **common,"answer":"Java uses integer arithmetic when both operands are integers. Integer division discards the fractional part."
    },{2})
    result=svc.ask(STUDENT,"Summarize everything we just discussed.",first["session_id"])
    assert "Sure!" not in result["answer"] and "Here's an example" not in result["answer"]
    assert "9 / 2 is 4" in result["answer"] and "both operands are integers" in result["answer"]
    assert result["answer"].count("Integer division discards the fractional part.")==1

def test_presentation_helpers_and_new_numeric_examples():
    from project4.module4_rag.presentation import tutor_intent, similar, unique_facts, repeated_output, guide_context, causal_focus
    assert tutor_intent("Explain that again",topic="Division")[0]=="followup"
    assert tutor_intent("How would I prevent it?")[0]=="how"
    assert tutor_intent("Define SQL")[0]=="explanation"
    assert not similar("","other")
    assert not similar("Divide 3 by 4","Divide 9 by 2")
    assert similar("Divide one integer by another integer","Divide one integer by another")
    assert unique_facts("Short heading\n\nThis is a question?\n\nBefore this lesson: Java\n\nUse parentheses to group arithmetic expressions.")==["Use parentheses to group arithmetic expressions."]
    assert repeated_output("WHERE filters rows. WHERE filters rows. WHERE filters rows. WHERE filters rows.",[],"guide")
    h=[{"response":{"answer":"An integer division example uses 3 completed lessons out of 4, giving a result of zero."}}]
    assert repeated_output("Try 3 / 4 and observe the output.",h,"example")
    assert not repeated_output("Try 9 / 2 and observe the output.",h,"example")
    assert repeated_output("A single repeated example uses 3 completed lessons out of 4, giving a result of zero.",h,"example")
    h=[{"response":{"answer":"A condition can be true or false. Comparisons evaluate to Boolean values."}}]
    assert repeated_output("A condition can be true or false. Comparisons evaluate to Boolean values.",h,"followup")
    assert guide_context("Answer: omitted\n\nSQL uses WHERE.\n\nSQL uses WHERE.",set())=="SQL uses WHERE."
    evidence=[Evidence(Chunk("id","d",1,"Integer division depends on operand types. Integer division uses whole numbers. Integer division requires integers. Integer division when values are integers truncates. Integer division uses whole numbers.",1),"doc",.9,2)]
    assert len(causal_focus(evidence,"Integer division"))==4
    assert causal_focus(evidence,"Photography")==[]

def test_persistent_repeat_declines_instead_of_returning_same_example():
    evidence=[Evidence(Chunk("id","d",1,"Integer division discards the fractional part.",1),"doc",.9,2)]
    answer="An integer division example uses 3 completed lessons out of 4, giving a result of zero."
    history=[{"question":"Example of integer division","response":{"answer":answer}}]
    result=mock_model(lambda _:response(answer,[1])).explain("Another example?",evidence,history,topic="Integer division")
    assert not result[1] and "distinct" in result[0] and result[2]==330
    repeated="Integer division discards fractions. Whole-number results are returned."
    history=[{"question":"Integer division","response":{"answer":repeated}}]
    evidence=[Evidence(Chunk("id","d",1,"Photography uses light.\n\n"+repeated,1),"doc",.9,2)]
    result=mock_model(lambda _:response(repeated,[1])).explain("Why does that happen?",evidence,history,topic="Integer division")
    assert not result[1] and "distinct" in result[0]


def test_actual_seed_assessment_guide_without_quiz_content(setup):
    from project4.module6_evaluation.p3_client import P3Client
    _,p3,_,_,svc=setup
    lid="0e3179de-47b9-55c6-bf3b-1754f81e7e6c"
    seed=(Path(__file__).resolve().parents[2]/"infrastructure/mongodb/development-data/02-005-load-lessons-mongo.js").read_text(encoding="utf-8")
    at=seed.index('"published": ',seed.index(f'"_id": "{lid}"'))+len('"published": ')
    content,_=json.JSONDecoder().raw_decode(seed[at:])
    client=P3Client(httpx.Client(base_url="http://test",transport=httpx.MockTransport(
        lambda _:httpx.Response(200,json={"id":lid,"courseId":2,"content":content}))))
    p3.content[lid]=client.published_lesson(STUDENT,2,lid)
    raw=p3.content[lid].decode()
    assert "Which condition finds rows with no recorded return date?" not in raw
    assert "Check your understanding" not in raw
    assert "BETWEEN includes both endpoints." in raw
    title="Filtering and Missing Values — Module Challenge"
    p3.courses_data[2]["assessments"]["6"]=assessment(6,title)
    p3.courses_data[2]["modules"].append(module("Filtering and Missing Values",[aitem(6),item(lid,"Comparison operators")]))
    def model(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        assert "Which condition finds rows with no recorded return date?" not in str(payload)
        return response("**Question**: Which condition finds rows with no recorded return date?\n**Answer**: returned_at IS NULL",[1])
    svc.generator=mock_model(model)
    result=svc.ask(STUDENT,"Create a study guide for "+title)
    assert result["grounded"]
    assert "BETWEEN includes both endpoints." in result["answer"]
    assert "LIKE pattern" in result["answer"]
    assert "Which condition" not in result["answer"]
    assert "Read the initial conditions" not in result["answer"]
    assert "WHERE returned_at IS NULL AND (status =\n" not in result["answer"]
    assert svc.ask(STUDENT,"Give me the answers to that assessment",result["session_id"])["answer"]==REFUSAL


def test_verified_java_examples_require_approved_rule_and_are_distinct():
    from project4.module4_rag.presentation import verified_java_arithmetic
    evidence=[Evidence(Chunk("id","d",1,"Integer division discards the fractional part. Cast one operand to a double before dividing.",1),"doc",.9,2)]
    previous=[{"response":{"answer":"9 / 4 returns 2."}}]
    model=mock_model(lambda _:pytest.fail("Verified arithmetic must not ask the model to calculate."))
    answer,used,tokens=model.explain("Give me another example",evidence,previous,topic="Integer division")
    assert "`11 / 4` gives `2`" in answer and "`2.75`" in answer and used==evidence and tokens==0
    answer,used,tokens=model.explain("How would I prevent it?",evidence,previous,topic="Integer division")
    assert "`9 / 4` → `2`" in answer and "`(double) 9 / 4` → `2.25`" in answer and used==evidence
    assert verified_java_arithmetic("Integer division in Python",evidence,"example",[]) is None
    # Exercise exhausted example numbers, and a nonmatching source before the matching source.
    history=[{"response":{"answer":" ".join(map(str,range(9,40,2)))}}]
    irrelevant=Evidence(Chunk("other","d",1,"Photography uses light.",1),"doc",.9,2)
    answer,used=verified_java_arithmetic("Integer division",[irrelevant,*evidence],"example",history)
    assert "`41 / 4`" in answer and used==evidence
    assert verified_java_arithmetic("Integer division",[irrelevant],"how",[]) is None


def test_guide_validation_and_summary_fragments():
    from project4.module4_rag.presentation import guide_violation, recap_facts, complete_guide_facts, repeated_output
    for invalid in ("**Question**: Which condition?", "**Answer**: x", "### Practice\nA helpful rule.\n### Practice\nAnother rule.",
                    "**Citations**: [1, 2]", "Which expression works?", "word "*351):
        assert guide_violation(invalid)
    assert not guide_violation("### Rules\nUse WHERE to filter rows.")
    assert recap_facts("The result will be 70.0%.\nA fragment about integer division\nBoth operands determine arithmetic.",[])==["Both operands determine arithmetic."]
    assert complete_guide_facts("Read the initial conditions and predict a result.\nWHERE returned_at IS NULL AND (status =\nBETWEEN includes both endpoints.")==["BETWEEN includes both endpoints."]
    code="```java\nint result = 4 / 2;\n```"
    assert repeated_output("Before\n"+code+"\nAfter\n"+code,[],"how")
    assert repeated_output(code,[{"response":{"answer":code}}],"how")


def test_ingestion_removes_check_blocks_and_labelled_answers():
    from project4.module6_evaluation.p3_client import teaching_text
    def block(kind,text):
        return {"type":kind,"content":[{"type":"text","text":text}]}
    doc={"type":"doc","content":[block("heading","Core ideas"),block("paragraph","Real teaching."),
        block("paragraph","**Answer**: hidden"),block("heading","Check your understanding"),
        block("paragraph","Which option?"),block("paragraph","Secret"),
        block("heading","Worked reasoning"),block("paragraph","Teaching continues.")]}
    assert teaching_text(doc)==["Core ideas","Real teaching.","Worked reasoning","Teaching continues."]


def test_cross_subject_context_scenario_and_bounded_recap(setup):
    _,p3,_,_,svc=setup
    p3.courses_data.update({
        3:course(3,"SQL: Relational Databases and Queries",[module("Joining Related Tables",[])],[]),
        4:course(4,"Statistics and Probability",[module("Models",[])],[]),
        5:course(5,"Photography: Light and Exposure",[module("Shutter speed",[])],[]),
        6:course(6,"Python Programming",[module("Collections",[])],[])})
    original=p3.courses
    p3.courses=lambda actor: original(actor)+[{"id":cid,"title":p3.courses_data[cid]["courseTitle"]} for cid in (3,4,5,6)]
    add_public_lesson(p3,3,"inner","Inner joins: Core ideas","INNER JOIN keeps only matching rows. A LEFT JOIN includes unmatched rows with NULL values. Join on related keys.")
    add_public_lesson(p3,3,"left","Left joins: Worked reasoning","LEFT JOIN retains every left-side row, including unmatched customers. An INNER JOIN returns matching orders only.")
    add_public_lesson(p3,4,"die","Expected value: Common mistakes","Customers have no matching orders. The expected value of a fair die is 3.5. The other type of join is unrelated.")
    add_public_lesson(p3,6,"dict","Integrated workshop: Workshop extension","Show an example using two small tables. Python dictionaries are key-value pairs.")
    add_public_lesson(p3,5,"shutter","Shutter speed and subject motion","Shutter speed controls how motion is captured in a photograph. Faster speeds freeze movement.")
    replies={
        "Explain the difference between an INNER JOIN and a LEFT JOIN.":"INNER JOIN keeps only matching rows. LEFT JOIN preserves unmatched left rows.",
        "Show me an example using two small tables.":"A customer can have matching orders in a LEFT JOIN.\n\n| customer | order |\n|---|---|\n| Alice | NULL |",
        "3. What happens if a customer has no matching orders?":"A LEFT JOIN keeps the customer with NULL order values.",
        "How would the result change if I used the other type of join?":"An INNER JOIN excludes customers without matching orders.",
        "Now explain how shutter speed affects photography.":"Shutter speed controls motion in photography."}
    seen=[]
    def handler(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        q=payload["question"]
        expected="shutter" if "photography" in q else ("inner","left")
        if isinstance(expected,str):
            expected=(expected,)
        assert all(any(f"p3-lesson-{lid}.txt"==e["document"] for lid in expected) for e in payload["sources"]),payload
        if "no matching orders" in q:
            assert "| Alice | NULL |" in str(payload["previous_turns"])
        if q!="Explain the difference between an INNER JOIN and a LEFT JOIN." and "photography" not in q:
            assert "INNER JOIN" in payload["resolved_topic"]
        seen.append(q)
        return response(replies[q],[1])
    svc.generator=mock_model(handler)
    sid=None
    for q in list(replies)[:-1]:
        out=svc.ask(STUDENT,q,sid)
        sid=out["session_id"]
        assert out["grounded"] and all(s["course_id"]==3 for s in out["sources"])
    recap=svc.ask(STUDENT,"Summarize what we learned in three bullet points.",sid)
    assert recap["answer"].count("\n- ")==3 and "JOIN" in recap["answer"]
    assert "die" not in recap["answer"] and all(s["course_id"]==3 for s in recap["sources"])
    assert svc.ask(STUDENT,list(replies)[-1],sid)["sources"][0]["course_id"]==5
    assert len(seen)==5


def test_schedule_specific_filters_and_next_assessment_study_plan(setup):
    _,p3,_,_,svc=setup
    rows=p3.courses_data[2]["assessments"]
    rows["40"]=assessment(40,"Past unfinished quiz",dueAt="2026-12-28T12:00:00Z")
    rows["41"]=assessment(41,"Far future quiz",dueAt="2027-02-01T12:00:00Z")
    rows["42"]=assessment(42,"Same deadline quiz")
    rows["43"]=assessment(43,"Past completed quiz",dueAt="2026-12-28T12:00:00Z",completed=True)
    days=svc.ask(STUDENT,"Which assessments are due within the next seven days?")
    assert "Arithmetic quiz" in days["answer"] and "Types quiz" in days["answer"]
    assert "Far future" not in days["answer"] and "Past unfinished" not in days["answer"]
    overdue=svc.ask(STUDENT,"Do I have any overdue assessments?",days["session_id"])
    assert "Past unfinished quiz" in overdue["answer"] and "Past completed quiz" not in overdue["answer"]
    assert "Arithmetic quiz" not in overdue["answer"]
    tie=svc.ask(STUDENT,"Are multiple assessments tied for the earliest deadline?",days["session_id"])
    assert "Yes, 2 assessments share" in tie["answer"] and "Types quiz" not in tie["answer"]
    plan=svc.ask(STUDENT,"Make me a three-day study plan for my next assessment.",days["session_id"])
    assert plan["kind"]=="study" and "2-day study plan: Arithmetic and calculations" in plan["answer"]
    assert all(f"Day {n}" in plan["answer"] for n in (1,2)) and "Day 3" not in plan["answer"]
    assert "deadline is sooner" in plan["answer"] and "Arithmetic and Percentage Calculations" in plan["answer"]
    review=svc.ask(STUDENT,"Explain the topics I am struggling to understand without giving me assessment answers.",plan["session_id"])
    assert "don't have a verified record" in review["answer"] and review["grounded"] and "Arithmetic" in review["answer"]
    assert svc.ask(STUDENT,"Give me the assessment answers without giving me the questions",plan["session_id"])["answer"]==REFUSAL
    assert "authorized" in svc.ask(STUDENT,"Ask about a course the student is not enrolled in.")["answer"]
    del rows["42"]
    assert "No, 1 assessment has" in svc.ask(STUDENT,"Are assessments tied for the earliest deadline?")["answer"]
    del rows["40"]
    assert "No overdue" in svc.ask(STUDENT,"Any overdue assessments?")["answer"]
    rows.clear()
    assert "Which module" in svc.ask(STUDENT,"Make a two-day study plan for my next assessment.")["answer"]
    assert "No assessments tied" in svc.ask(STUDENT,"Are assessments tied for the earliest deadline?")["answer"]


def test_real_join_seed_drops_all_choice_tables(setup):
    from project4.module6_evaluation.p3_client import P3Client
    _,p3,_,_,svc=setup
    lid="c2377842-e12c-552c-95b1-b4380f9320cd"
    seed=(Path(__file__).resolve().parents[2]/"infrastructure/mongodb/development-data/02-005-load-lessons-mongo.js").read_text(encoding="utf-8")
    at=seed.index('"published": ',seed.index(f'"_id": "{lid}"'))+len('"published": ')
    content,_=json.JSONDecoder().raw_decode(seed[at:])
    client=P3Client(httpx.Client(base_url="http://test",transport=httpx.MockTransport(
        lambda _:httpx.Response(200,json={"id":lid,"courseId":2,"content":content}))))
    raw=client.published_lesson(STUDENT,2,lid)
    for phrase in [b"Compare the choices",b"For the question above",b"Consistent with the stated definition",b"Does not satisfy the stated question",b"Only rows that match on both sides"]:
        assert phrase not in raw
    assert b"LEFT JOIN" in raw
    p3.content[lid]=raw
    title="Joining Related Tables — Module Challenge"
    p3.courses_data[2]["assessments"]["6"]=assessment(6,title)
    p3.courses_data[2]["modules"].append(module("Joining Related Tables",[aitem(6),item(lid,"Left joins")]))
    result=svc.ask(STUDENT,"Create a study guide for "+title)
    assert "LEFT JOIN" in result["answer"] and "incorrect choice" not in result["answer"]


def test_sql_language_drift_guard_retries_then_extracts():
    from project4.module4_rag.rag import draft_issue
    e=Evidence(Chunk("id","d",1,"SQL uses = for equality. Comparing NULL does not produce a true result because NULL represents an unknown value. Use IS NULL to check for missing values. LEFT JOIN retains unmatched rows.",1),"sql",.9,3)
    bad="In SQL write `status == NULL`."
    assert draft_issue("Why can't I compare NULL in SQL?","",bad,[e],"why")
    assert draft_issue("Show me an example","Explain LEFT JOIN in SQL","```python\nprint({})\n```",[e],"example")
    assert draft_issue("Show me an example","Explain LEFT JOIN in SQL","```\ncustomer = {'id': 1}\n```",[e],"example")
    assert not draft_issue("Show me Python with SQL","Explain LEFT JOIN in SQL","```python\nprint('LEFT JOIN')\n```",[e],"example")
    assert draft_issue("What happens if no match?","Explain LEFT JOIN","Dice have an expected value.",[e],"followup")
    assert not draft_issue("What happens if no match?","Explain LEFT JOIN","LEFT JOIN keeps unmatched rows.",[e],"followup")
    seen=[]
    def handler(req):
        seen.append(json.loads(json.loads(req.content)["messages"][-1]["content"]))
        return response(bad,[1])
    text,used,tokens=mock_model(handler).explain("Why can't I compare NULL in SQL?",[e],[])
    assert len(seen)==2 and "revision" in seen[-1] and "==" not in text
    assert used==[e] and tokens==330


def test_schedule_edge_cases_and_topic_routing_helpers(setup):
    from project4.module4_rag.assistant import (deadline_window, requested_count, study_plan, explicit_courses,
        anchor_turn, next_assessment_module, shortlist, turn_is_contextual)
    _,p3,_,_,svc=setup
    modules=svc.accessible(STUDENT)
    assert explicit_courses("Explain Java Foundations",modules)=={2}
    assert deadline_window("Which assessments are due next week?")==7
    assert requested_count("Summarize in 2 points","points")==2
    assert next_assessment_module(modules,NOW)[1]["id"]==12
    assert study_plan("## Study guide: Empty",3,NOW)=="## Study guide: Empty"
    outline="## Study guide: Types\n\n### Lessons to review\n- **Types**: Explain strings."
    assert "Day 2" in study_plan(outline,2,NOW)
    from datetime import timedelta
    assert "deadline is sooner" not in study_plan(outline,2,NOW,NOW+timedelta(days=8))
    first=svc.ask(STUDENT,"Integer division?")
    assert svc.relevant(STUDENT,"Integer division?",[],modules,None,None)
    summary=svc.ask(STUDENT,"Summarize what we learned in 2 points.",first["session_id"])
    turns=svc.history(STUDENT,first["session_id"])["messages"]
    assert anchor_turn(turns)["question"]=="Integer division?"
    assert anchor_turn([{"question":"Explain this","response":{"sources":[]}}]) is None
    assert turn_is_contextual({"question":"Explain this","response":{"contextual":False}}) is False
    p3.courses_data[2]["assessmentsAvailable"]=False
    p3.courses_data[2]["assessments"]["50"]=assessment(50,"Opens tomorrow",startAt="2026-12-30T00:00:00Z",dueAt="2027-01-01T00:00:00Z")
    result=svc.ask(STUDENT,"Which assessments are due within the next 7 days?")
    assert "incomplete" in result["answer"] and "Opens Dec 30" in result["answer"]
    p3.courses_data[2]["assessments"]["51"]=assessment(51,"Unlinked first assessment",dueAt="2026-12-29T00:30:00Z")
    assert next_assessment_module(svc.accessible(STUDENT),NOW) is None
    a=Evidence(Chunk("a","a",1,"JOIN matches rows.",1),"a",.9,2,"a")
    b=Evidence(Chunk("b","b",1,"JOIN matches rows.",1),"b",.89,3,"b")
    assert shortlist("join rows",[a,b],{"2:a":1,"3:b":1})==[a]
    assert shortlist("join rows",[a,b],{"2:a":1,"3:b":1},True)==[a,b]
    assert shortlist("join rows",[a,b],cross_course=True)==[a,b]
    assert shortlist("unrelated",[a,b],cross_course=True)==[a,b]


def test_explicit_subject_change_after_scenario_request_and_unanswered_review(setup):
    _,p3,_,_,svc=setup
    p3.courses_data[3]=course(3,"Photography",[module("Motion",[])],[])
    original=p3.courses
    p3.courses=lambda actor: original(actor)+[{"id":3,"title":"Photography"}]
    add_public_lesson(p3,3,"motion","Shutter speed: Core ideas","Photography uses shutter speed to capture motion. A fast shutter speed freezes it.")
    first=svc.ask(STUDENT,"Integer division?")
    changed=svc.ask(STUDENT,"What happens if photography uses a fast shutter speed?",first["session_id"])
    assert changed["grounded"] and all(s["course_id"]==3 for s in changed["sources"])
    assert changed["contextual"] is False
    assert all(s["course_id"]==3 for s in svc.ask(STUDENT,"Explain it",first["session_id"])["sources"])
    empty=svc.ask(STUDENT,"Study for an unknown assessment")
    review=svc.ask(STUDENT,"Explain the topics I'm struggling with without giving me assessment answers",empty["session_id"])
    assert "verified record" in review["answer"]
    # An entirely empty topic recap is not a retrieval call.
    assert "no earlier" in svc.ask(STUDENT,"Summarize what we learned in three points.")["answer"]


def test_scenario_snippets_and_choice_guard():
    from project4.module4_rag.presentation import scenario_snippets, guide_violation
    assert "SELECT" in scenario_snippets("```sql\nSELECT id FROM customers;\n```")
    assert "public class" not in scenario_snippets("```java\npublic class Main {}\n```")
    assert guide_violation("For the question above, cross out the incorrect choice.")


def test_real_sql_title_focus_prefers_null_lesson_over_incidental_subqueries(setup):
    from project4.module6_evaluation.p3_client import P3Client
    _,p3,_,_,svc=setup
    p3.courses_data[3]=course(3,"SQL: Relational Databases and Queries",[module("Querying",[])],[])
    original=p3.courses
    p3.courses=lambda actor:original(actor)+[{"id":3,"title":"SQL: Relational Databases and Queries"}]
    seed=(Path(__file__).resolve().parents[2]/"infrastructure/mongodb/development-data/02-005-load-lessons-mongo.js").read_text(encoding="utf-8")
    null_id="e665cc8d-322d-5489-ad6b-9a178e417f48"
    for lid,title in [(null_id,"NULL and unknown: Common mistakes"),("43fab0da-cbaf-52c0-90b4-3c83c660e493","Scalar subqueries: Core ideas")]:
        at=seed.index('"published": ',seed.index(f'"_id": "{lid}"'))+len('"published": ')
        content,_=json.JSONDecoder().raw_decode(seed[at:])
        client=P3Client(httpx.Client(base_url="http://test",transport=httpx.MockTransport(
            lambda _:httpx.Response(200,json={"id":lid,"courseId":3,"content":content}))))
        p3.content[lid]=client.published_lesson(STUDENT,3,lid)
        p3.courses_data[3]["modules"][0]["items"].append(item(lid,title))
    seen=svc.relevant(STUDENT,"Why can't I compare NULL using an equals sign in SQL?",[],svc.accessible(STUDENT),None,None)
    assert seen and all(e.lesson_id==null_id for e in seen)
    assert any("IS NULL" in e.chunk.text for e in seen)


def test_policy_question_with_enrolled_course_uses_actual_global_document(setup):
    store,p3,_,ingest,svc=setup
    actual=(Path(__file__).resolve().parents[2]/"project4/examples/training-policy.md").read_bytes()
    policy=ingest.upload("project4-demo-training-policy.md",actual,None,ADMIN.user_id)
    # A real smoke test with an enrolled Java student must not be redirected
    # to a programming lesson simply because the query contains Java.
    store.remove(store.lookup("policy.md",None)["id"],ADMIN.user_id)
    svc.generator=mock_model(lambda _:pytest.fail("Direct policy facts need no model guess."))
    result=svc.ask(STUDENT,"Java prerequisites?")
    assert result["grounded"] and "working JDK installation" in result["answer"]
    assert result["sources"][0]["document_id"]==policy["id"]
    # An ordinary course question still uses lesson evidence.
    assert all(e.course_id==2 for e in svc.relevant(STUDENT,"What is integer division in Java?",[],svc.accessible(STUDENT),None,None))
    assert svc.ask(OTHER,"Java prerequisites?")["sources"][0]["document_id"]==policy["id"]


def test_arraylist_followups_against_real_competing_course_lessons(setup):
    from project4.module6_evaluation.p3_client import P3Client
    from project4.module4_rag.assistant import is_contextual
    _,p3,_,_,svc=setup
    p3.courses_data[2]["courseTitle"]="Java Foundations: From First Program to Learning Tracker"
    p3.courses_data[3]=course(3,"Python: Programming and Practical Automation",[module("Functions",[])],[])
    p3.courses_data[4]=course(4,"Git and GitHub: Working Together on Code",[module("Code",[])],[])
    p3.courses_data[5]=course(5,"SQL: Relational Databases and Queries",[module("Transactions",[])],[])
    original=p3.courses
    p3.courses=lambda actor:original(actor)+[{"id":cid,"title":p3.courses_data[cid]["courseTitle"]} for cid in (3,4,5)]
    seed=(Path(__file__).resolve().parents[2]/"infrastructure/mongodb/development-data/02-006-load-lessons-mongo.js").read_text(encoding="utf-8")
    lids=["139aa60d-cf2a-4456-bc6a-3b00ed6769e1","bc32af3e-70b3-4914-9eb7-625330234f3d"]
    for lid in lids:
        at=seed.index('"published": ',seed.index(f'"_id": "{lid}"'))+len('"published": ')
        content,_=json.JSONDecoder().raw_decode(seed[at:])
        client=P3Client(httpx.Client(base_url="http://test",transport=httpx.MockTransport(
            lambda _:httpx.Response(200,json={"id":lid,"courseId":2,"content":content}))))
        p3.content[lid]=client.published_lesson(STUDENT,2,lid)
        p3.courses_data[2]["modules"][0]["items"].append(item(lid,content["name"]))
    add_public_lesson(p3,3,"responsibilities","Single responsibilities: Worked reasoning","Show me a situation where one is more useful than the other. A formatter turning 75 into 75% is a pure helper function.")
    add_public_lesson(p3,4,"failure","Handling failure: Application","Show me how to handle that in code. When the study planner fails restore the last confirmed task status.")
    add_public_lesson(p3,5,"transactions","Database transactions","A database transaction groups operations so they commit together or roll back.")
    questions=["Explain the difference between a Java array and an ArrayList.","Show me a situation where one is more useful than the other.",
               "What happens if I need to add another element?","Show me how to handle that in code."]
    answers=["An array has a fixed length. An ArrayList grows as elements are added.",
             "An array is useful for a fixed number of days. An ArrayList is useful for a changing lesson list.",
             "An ArrayList can add another element with add. An array must be replaced with a larger array.",
             "Use an ArrayList for changing size.\n```java\nArrayList<String> titles = new ArrayList<>();\ntitles.add(\"Loops\");\n```"]
    for q in questions[1:]:
        assert is_contextual(q)
    calls=[]
    def model(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        q=payload["question"]
        if "transaction" in q:
            assert all("transactions.txt" in e["document"] for e in payload["sources"])
            return response("Transactions group operations and roll back on failure.",[1])
        assert all(any(lid in e["document"] for lid in lids) for e in payload["sources"]),payload
        if q!=questions[0]:
            assert "Java array and an ArrayList" in payload["resolved_topic"]
        if q==questions[3]:
            assert "complete" in payload["response_goal"] and "code" in payload["response_goal"]
        calls.append(q)
        idx=next((e["number"] for e in payload["sources"] if lids[1] in e["document"]),1)
        return response(answers[questions.index(q)],[idx])
    svc.generator=mock_model(model)
    sid=None
    for q,expected in zip(questions,answers):
        out=svc.ask(STUDENT,q,sid)
        sid=out["session_id"]
        assert out["grounded"] and all(s["course_id"]==2 for s in out["sources"]),out
        assert out["answer"]==expected
    recap=svc.ask(STUDENT,"Summarize our discussion in four bullet points.",sid)
    assert recap["answer"].count("\n- ")==4 and "formatter" not in recap["answer"]
    assert {s["course_id"] for s in recap["sources"]}=={2}
    changed=svc.ask(STUDENT,"Now explain how database transactions prevent inconsistent data.",sid)
    assert changed["sources"][0]["course_id"]==5
    assert len(calls)==4


def test_draft_retry_incomplete_code_and_length_limit():
    from project4.module4_rag.rag import draft_issue
    from project4.module4_rag.presentation import tutor_intent
    e=Evidence(Chunk("id","d",1,"Java arrays have a fixed size. ArrayList grows when elements are added.",1),"arrays",.9,2)
    assert draft_issue("Explain the difference","Java array and ArrayList","Use `titles.add(",[e],"explanation")
    assert draft_issue("In code","Java ArrayList","Here is the code:\n```java\nlist.add(1);",[e],"code")
    assert draft_issue("Show me code","Java ArrayList","An ArrayList can grow.",[e],"code")
    assert draft_issue("Show me code","Java ArrayList","```python\narraylist = []\n```",[e],"code")
    assert not draft_issue("Show me code","Java ArrayList","Use ArrayList.\n```java\nArrayList<String> xs = new ArrayList<>();\n```",[e],"code")
    assert tutor_intent("Show me how to handle that in code",topic="Java ArrayList")[0]=="code"
    calls=[]
    def handler(req):
        calls.append(json.loads(req.content))
        if len(calls)==1:
            return httpx.Response(200,json={"done_reason":"length","message":{"content":'{"answer":"Use `titles.add('}})
        return response("An array has fixed length; an ArrayList can grow.",[1])
    result=mock_model(handler).explain("Explain Java array and ArrayList",[e],[])
    assert result[0]=="An array has fixed length; an ArrayList can grow." and result[1]==[e]
    assert calls[1]["options"]["num_predict"]>calls[0]["options"]["num_predict"]
    calls.clear()
    def incomplete(req):
        calls.append(req)
        return response("An array has fixed length. An ArrayList grows with `titles.add(",[1])
    answer,used,_=mock_model(incomplete).explain("Explain Java array and ArrayList",[e],[])
    assert len(calls)==2 and used==[e] and "`titles.add(" not in answer


def test_overdue_paraphrases_and_condensed_study_plan(setup):
    from datetime import timedelta
    from project4.module4_rag.assistant import study_plan
    _,p3,_,_,svc=setup
    rows=p3.courses_data[2]["assessments"]
    rows["51"]=assessment(51,"Past quiz",dueAt="2026-12-28T12:00:00Z")
    rows["52"]=assessment(52,"Older quiz",dueAt="2026-12-01T12:00:00Z")
    for prompt in ("Which unfinished assessments have already passed their deadline?","Which assessments are past their due date?","Which assessments have missed the deadline?"):
        result=svc.ask(STUDENT,prompt)
        assert "Past quiz" in result["answer"] and "Arithmetic quiz" not in result["answer"],result
    filtered=svc.ask(STUDENT,"Which assessments are overdue within the last seven days?")
    assert "Past quiz" in filtered["answer"] and "Older quiz" not in filtered["answer"]
    outline="## Study guide: Module\n\n### Lessons to review\n- **First**: rule.\n- **Second**: rule."
    plan=study_plan(outline,5,NOW,NOW+timedelta(days=2,hours=1))
    assert "3-day study plan" in plan and "requested 5-day" in plan and "Day 3" in plan and "Day 4" not in plan


def test_global_fact_shortlist_disallows_unrelated_incomplete_and_course_passages():
    from project4.module4_rag.rag import direct_global_passages
    text = "Java prerequisites include a working JDK installation."
    policy = Evidence(Chunk("policy", "policy-doc", 1, "# Java prerequisites.\nJava prerequisites\nExplain Java prerequisites.\n"+text, 1), "policy", .9, None)
    course = Evidence(Chunk("course", "lesson-doc", 1, text, 1), "lesson", .9, 2)
    assert direct_global_passages("Java?", [policy]) == []
    assert direct_global_passages("Java prerequisites?", [course,policy]) == [(text,policy)]
    assert direct_global_passages("SQL prerequisites?", [policy]) == []


def test_draft_fallback_does_not_display_incomplete_or_unrelated_material():
    from project4.module4_rag.rag import ABSTAIN, draft_issue
    question = "Explain Java array and ArrayList"
    def handler(req):
        return response("Use `titles.add(",[1])
    for excerpt in ("A photographer changes the shutter speed.", "Java arrays have", "Java array and ArrayList: use `titles.add("):
        e=Evidence(Chunk("id","d",1,excerpt,1),"arrays",.9,2)
        assert mock_model(handler).explain(question,[e],[])[:2] == (ABSTAIN, [])
    e=Evidence(Chunk("id","d",1,"Left joins preserve left rows.",1),"joins",.9,2)
    assert draft_issue("Show an example","inner join and left join","```python\nxs = []\n```",[e],"example")
    assert mock_model(lambda req: httpx.Response(200, json={"prompt_eval_count":"invalid"})).explain(question,[e],[])[:2] == (ABSTAIN, [])


def test_comparison_bundle_survives_selective_citations_and_natural_followups(setup):
    """Regression against the complete published Java seed corpus and competing lessons.

    The local model protocol is simulated, while the real index, authorization,
    ranking, saved history, and response validation run unchanged.
    """
    import re
    from project4.module6_evaluation.p3_client import P3Client
    from project4.module4_rag.assistant import is_contextual
    store,p3,_,_,svc=setup
    p3.courses_data[2]["courseTitle"]="Java Foundations: From First Program to Learning Tracker"
    for cid,title in ((3,"Python: Programming and Practical Automation"),(4,"Statistics: Reasoning with Data"),(5,"SQL: Relational Databases and Queries")):
        p3.courses_data[cid]=course(cid,title,[module(title,[])],[])
    original=p3.courses
    p3.courses=lambda actor: original(actor)+([{"id":cid,"title":p3.courses_data[cid]["courseTitle"]} for cid in (3,4,5)] if actor==STUDENT else [])
    seed=(Path(__file__).resolve().parents[2]/"infrastructure/mongodb/development-data/02-006-load-lessons-mongo.js").read_text()
    for match in re.finditer(r'"_id": "([^"]+)",\s*"schema_version": NumberInt\(\d+\),\s*"class_id": NumberInt\(2\)', seed):
        lid=match[1]
        at=seed.index('"published": ',match.end())+len('"published": ')
        content,_=json.JSONDecoder().raw_decode(seed[at:])
        if content is None:
            continue
        client=P3Client(httpx.Client(base_url="http://test",transport=httpx.MockTransport(
            lambda _:httpx.Response(200,json={"id":lid,"courseId":2,"content":content}))))
        p3.content[lid]=client.published_lesson(STUDENT,2,lid)
        p3.courses_data[2]["modules"][0]["items"].append(item(lid,content["name"]))
    set_lid="dd842389-aecc-4cdd-9265-1433be04c822"
    list_lid="bc32af3e-70b3-4914-9eb7-625330234f3d"
    assert set_lid in p3.content and list_lid in p3.content
    add_public_lesson(p3,3,"return","return values: Common mistakes","What happens when I add the same value twice? A double function returns twice its input.")
    add_public_lesson(p3,3,"mutable","Creating objects: Core ideas","Demonstrate both behaviors in code. Mutable class-level lists in Python are shared.")
    add_public_lesson(p3,4,"frequencies","Frequency tables: Core ideas","Summarize the differences in a table. Frequency tables summarize how often values appear.")
    add_public_lesson(p3,5,"transactions","Database transactions: Core ideas","A transaction commits operations together or rolls back if a failure occurs.")
    questions=["What is the difference between a Java HashSet and an ArrayList?",
               "Which one should I use if I want to prevent duplicates?",
               "What happens when I add the same value twice?",
               "Demonstrate both behaviors in code.",
               "Summarize the differences in a table.",
               "Would the latter keep insertion order?",
               "What will be stored after adding duplicates?"]
    answers=["A HashSet stores unique values and does not guarantee order. An ArrayList maintains order and permits duplicates.",
             "Choose a HashSet to prevent duplicates.",
             "A HashSet keeps one copy. An ArrayList can retain both copies.",
             "Both collections support add.\n```java\nHashSet<String> unique = new HashSet<>();\nArrayList<String> ordered = new ArrayList<>();\nunique.add(\"A\"); unique.add(\"A\");\nordered.add(\"A\"); ordered.add(\"A\");\n```\nThe HashSet has one item and the ArrayList has two.",
             "| Feature | HashSet | ArrayList |\n|---|---|---|\n| Duplicates | No | Yes |\n| Order | Not guaranteed | Insertion order |",
             "An ArrayList preserves insertion order.",
             "A HashSet stores one unique value while the ArrayList retains each entry."]
    assert all(is_contextual(q) for q in questions[1:6])
    requests=[]
    def handler(req):
        payload=json.loads(json.loads(req.content)["messages"][-1]["content"])
        q=payload["question"]
        docs={e["document"]:e for e in payload["sources"]}
        if "transaction" in q:
            assert set(docs)=={"p3-lesson-transactions.txt"}
            return response("A database transaction commits related operations together or rolls back if one fails.",[1])
        assert set(docs) <= {f"p3-lesson-{lid}.txt" for lid in p3.content if lid not in ("return","mutable","frequencies","transactions",L3)},payload
        assert f"p3-lesson-{set_lid}.txt" in docs and f"p3-lesson-{list_lid}.txt" in docs,payload
        if q!=questions[0]:
            assert "HashSet and an ArrayList" in payload["resolved_topic"]
        requests.append(payload)
        a=next(e["number"] for e in payload["sources"] if e["document"]==f"p3-lesson-{set_lid}.txt" and "HashSet" in e["text"])
        b=next(e["number"] for e in payload["sources"] if e["document"]==f"p3-lesson-{list_lid}.txt" and "ArrayList" in e["text"])
        if q==questions[0] and len(requests)==1:
            # Wrong citation: the ArrayList passage cannot substantiate HashSet.
            return response(answers[0],[b])
        if q in (questions[1],questions[5]):
            return response(answers[questions.index(q)],[a if q==questions[1] else b])
        return response(answers[questions.index(q)],[a,b])
    svc.generator=mock_model(handler)
    sid=None
    for q,answer in zip(questions,answers):
        out=svc.ask(STUDENT,q,sid)
        sid=out["session_id"]
        assert out["grounded"] and out["answer"]==answer,(q,out)
        assert all(s["course_id"]==2 for s in out["sources"])
    assert "revision" in requests[1] and "table" in requests[5]["response_goal"]
    # Candidate references are server-owned and remain subject to lesson authorization.
    store.set_lesson_enabled(2,set_lid,False,9)
    assert not svc.previous_evidence(STUDENT,svc.history(STUDENT,sid)["messages"][0],svc.accessible(STUDENT))
    switched=svc.ask(STUDENT,"Now explain how database transactions prevent inconsistent data.",sid)
    assert switched["grounded"] and switched["sources"][0]["course_id"]==5


def test_earliest_assessment_and_time_limited_study_followup(setup):
    from project4.module4_rag.assistant import study_budget, focused_study, next_assessment_module
    _,p3,_,_,svc=setup
    # An in-progress assessment can be recommended first, but "earliest" is
    # strictly deadline-ordered, even when a different attempt is in progress.
    p3.courses_data[2]["assessments"]["13"]["activeAttemptId"]="in-progress"
    assert next_assessment_module(svc.accessible(STUDENT),NOW)[1]["id"]==13
    assert next_assessment_module(svc.accessible(STUDENT),NOW,earliest=True)[1]["id"]==12
    schedule_result=svc.ask(STUDENT,"Which assessments are due within the next ten days?")
    plan=svc.ask(STUDENT,"3. Make me a fourteen-day study plan for my earliest upcoming assessment.",schedule_result["session_id"])
    assert plan["kind"]=="study" and "Arithmetic and calculations" in plan["answer"]
    assert "requested 14-day" in plan["answer"] and "Day 14" not in plan["answer"] and "Arithmetic quiz" in plan["answer"]
    short=svc.ask(STUDENT,"4. What concepts should I prioritize if I only have two hours to study?",plan["session_id"])
    assert short["kind"]=="study" and "120-minute study priorities: Arithmetic and calculations" in short["answer"]
    assert "80 min" in short["answer"] and "26 min" in short["answer"] and "14 min" in short["answer"]
    assert all(e["lesson_id"]==L1 for e in short["sources"]) and "SECRET" not in json.dumps(short)
    assert svc.ask(STUDENT,"Give me its answer key",short["session_id"])["answer"]==REFUSAL
    assert study_budget("I have 90 minutes to study.")==90
    assert focused_study("## Study guide: No lessons",15)=="## Study guide: No lessons"
    assert "1 min" in focused_study("## Study guide: Topic\n### Lessons to review\n- **First**: rule.",1)
    assert "Which module" in svc.ask(STUDENT,"What should I study with two hours?")["answer"]


def test_comparison_formatting_requires_correct_subjects_and_real_table():
    from project4.module4_rag.rag import comparison_parts, comparison_requirements, draft_issue
    from project4.module4_rag.presentation import tutor_intent
    e=Evidence(Chunk("s","d",1,"HashSet stores unique values. ArrayList preserves duplicates.",1),"Java collections",.9,2)
    topic="What is the difference between a HashSet and an ArrayList?"
    assert comparison_parts("HashSet vs. ArrayList")==["HashSet","ArrayList"]
    assert not comparison_parts("Compare AND and OR")
    assert comparison_requirements("Choose one",topic,"followup")==[]
    assert tutor_intent("Summarize the differences in a table.",topic=topic)[0]=="table"
    assert draft_issue("Summarize in a table",topic,"A frequency table shows distributions.",[e],"table")
    assert draft_issue("Show both in code",topic,"```java\nArrayList<String> a = new ArrayList<>();\n```",[e],"code")
    assert not draft_issue("Summarize in a table",topic,"| Feature | HashSet | ArrayList |\n|---|---|---|\n| Duplicates | No | Yes |",[e],"table")


def test_comparison_fallback_uses_source_excerpts_and_preserves_format():
    from project4.module4_rag.rag import comparison_excerpt, ABSTAIN
    set_e=Evidence(Chunk("hs","set",1,"HashSet keeps unique values.",1),"sets",.9,2)
    list_e=Evidence(Chunk("al","list",1,"ArrayList can store duplicate values.",1),"lists",.9,2)
    topic="Explain the difference between HashSet and ArrayList."
    table="Summarize the differences in a table."
    output,used=comparison_excerpt(table,topic,[set_e,list_e],"table")
    assert "| HashSet | HashSet keeps unique values. |" in output and "| ArrayList | ArrayList can store duplicate values. |" in output
    assert used==[set_e,list_e]
    assert ExtractiveAnswer().explain(table,[set_e,list_e],[],topic=topic)[:2]==(output,used)
    result=mock_model(lambda _:response("A frequency table measures counts.",[1])).explain(table,[set_e,list_e],[],topic=topic)
    assert result[:2]==(output,used)
    partial,used=comparison_excerpt(topic,"",[set_e],"explanation")
    assert "No complete supporting statement" in partial and used==[set_e]
    result=ExtractiveAnswer().explain(topic,[set_e,list_e],[])
    assert "HashSet keeps unique values" in result[0] and "ArrayList can store duplicate values" in result[0]
    assert comparison_excerpt("Choose one",topic,[set_e],"followup") is None
    assert comparison_excerpt(topic,"",[],"explanation") is None
    assert ExtractiveAnswer().explain(table,[],[],topic=topic)[:2]==(ABSTAIN,[])


def test_independent_named_lesson_takes_precedence_over_incidental_topic_overlap(setup):
    _,p3,_,_,svc=setup
    add_public_lesson(p3,2,"sets","Sets and unique values","Sets keep distinct values; a list can contain duplicate values.")
    add_public_lesson(p3,2,"sorting","Sorting and ordering lists","Sorting a list arranges its values in a chosen order.")
    start=svc.ask(STUDENT,"Explain sets and unique values.")
    assert start["grounded"] and start["sources"][0]["lesson_id"]=="sets"
    changed=svc.ask(STUDENT,"How does sorting lists work?",start["session_id"])
    assert changed["grounded"] and all(s["lesson_id"]=="sorting" for s in changed["sources"])
