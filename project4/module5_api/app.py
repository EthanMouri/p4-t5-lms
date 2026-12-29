"""FastAPI transport; owns route contracts and uses P3's authentication/access policy."""
import os
import hashlib
from pathlib import Path
import time
from threading import RLock
from urllib.parse import urlsplit
import uuid
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, Depends, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPBearer, APIKeyCookie
from project4.module5_api.rate_limit import RateLimiter
from pydantic import BaseModel, Field, ConfigDict
from project4.contracts import Problem
from project4.module1_ingestion.ingestion import Ingestion, MAX_BYTES
from project4.module2_embeddings.embedding import HashEmbedder, OllamaEmbedder
from project4.module3_retrieval.store import Store
from project4.module4_rag.assistant import ContextAssistant, assessment_intent, CHEAT, REFUSAL
from project4.module4_rag.rag import ExtractiveAnswer, OllamaAnswer, RAG, Sessions
from project4.module6_evaluation.p3_client import P3Client
from project4.module6_evaluation.metrics import Metrics

ORIGINS = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, 5174, 8080)}

class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=1500)
    course_id: int | None = Field(default=None, gt=0)
    session_id: str | None = Field(default=None, max_length=64)
    automatic: bool = False
    context_course_id: int | None = Field(default=None, gt=0)
    context_lesson_id: str | None = Field(default=None, max_length=64)

class ImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    course_id: int = Field(gt=0)
    lesson_id: str = Field(min_length=36, max_length=36)
    approved: bool

class ReindexRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_ids: list[str] = Field(min_length=1, max_length=10)

class HealthResponse(BaseModel):
    status: str
    embedding_model: str
    answer_mode: str

class CourseChoice(BaseModel):
    id: int
    title: str

class LessonChoice(BaseModel):
    id: str
    title: str
    enabled: bool

class IndexingPreference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool

class CitationResponse(BaseModel):
    document: str
    document_id: str
    version: int
    page: int
    chunk_id: str
    course_id: int | None
    lesson_id: str | None = None

class SourceResponse(CitationResponse):
    text: str

class AnswerResponse(BaseModel):
    answer: str
    sources: list[CitationResponse]
    grounded: bool
    session_id: str
    mode: str
    request_id: str
    kind: str | None = None

class DocumentResponse(BaseModel):
    id: str
    name: str
    version: int
    course_id: int | None
    state: str
    model: str
    chunk_count: int
    lesson_id: str | None
    duplicate: bool | None = None

def token_from(request):
    cookie = request.cookies.get("access_token")
    header = request.headers.get("authorization")
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    if request.method not in ("GET", "HEAD", "OPTIONS") and (cookie or origin is not None or referer is not None):
        if origin is None and referer:
            try:
                parsed = urlsplit(referer)
                origin = f"{parsed.scheme}://{parsed.netloc}"
            except ValueError:
                origin = ""
        if origin not in ORIGINS:
            raise Problem(403, "Untrusted browser origin.")
    if header:
        scheme, _, value = header.partition(" ")
        if scheme.lower() != "bearer" or not value.strip():
            raise Problem(401, "Invalid authorization header.")
        return value.strip()
    if not cookie:
        raise Problem(401, "Sign in to the LMS.")
    return cookie

def create_app(store, p3, embedder, generator, metrics=None, clients=()):
    metrics = metrics or Metrics()
    limiter = RateLimiter()
    bearer = HTTPBearer(auto_error=False)
    cookie_scheme = APIKeyCookie(name="access_token", auto_error=False)
    ingestion = Ingestion(store, embedder)
    rag = RAG(store, embedder, generator, Sessions(store), metrics)
    sync_lock = RLock()

    @asynccontextmanager
    async def lifespan(_app):
        yield
        for client in clients:
            client.close()

    app = FastAPI(title="LMS Knowledge Assistant", version="1.0", lifespan=lifespan)

    @app.exception_handler(Problem)
    async def controlled_error(_request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status,
                            headers={"Retry-After": "60"} if exc.status == 429 else None)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, _exc):
        return JSONResponse({"detail": "Invalid request fields."}, status_code=400)

    @app.middleware("http")
    async def instrument(request, call_next):
        start = time.monotonic()
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse({"detail": "Unexpected assistant error.", "request_id": request_id},
                                    status_code=500)
        response.headers["X-Request-ID"] = request_id
        metrics.requests.labels(request.method, str(response.status_code)).inc()
        metrics.latency.observe(time.monotonic()-start)
        return response

    def principal(request: Request, _bearer=Depends(bearer), _cookie=Depends(cookie_scheme)):
        return p3.authenticate(token_from(request))

    @app.get("/health", response_model=HealthResponse)
    def health():
        return {"status": "UP", "embedding_model": embedder.model, "answer_mode": generator.mode}

    @app.get("/api/v1/knowledge/health", response_model=HealthResponse)
    def gateway_health(_actor=Depends(principal)):
        return health()

    @app.get("/metrics")
    def prometheus():
        return Response(metrics.render(), media_type="text/plain; version=0.0.4")

    @app.get("/api/v1/knowledge/courses", response_model=list[CourseChoice])
    def courses(actor=Depends(principal)):
        return p3.courses(actor)

    def current_import(doc, actor):
        if doc["lesson_id"] is None:
            return True
        if not store.lesson_enabled(doc["course_id"], doc["lesson_id"]):
            return False
        try:
            current = p3.published_lesson(actor, doc["course_id"], doc["lesson_id"])
            return hashlib.sha256(current).hexdigest() == doc["checksum"]
        except Problem as exc:
            if exc.status == 403:
                return False
            raise

    @app.get("/api/v1/knowledge/courses/{course_id}/lessons", response_model=list[LessonChoice])
    def lessons(course_id: int, actor=Depends(principal)):
        return [{**lesson, "enabled": store.lesson_enabled(course_id, lesson["id"])}
                for lesson in p3.published_lessons(actor, course_id)]

    @app.get("/api/v1/knowledge/courses/{course_id}/lessons/{lesson_id}/indexing", response_model=IndexingPreference)
    def lesson_preference(course_id: int, lesson_id: str, actor=Depends(principal)):
        p3.require_lesson_manager(actor, course_id, lesson_id)
        return {"enabled": store.lesson_enabled(course_id, lesson_id)}

    @app.put("/api/v1/knowledge/courses/{course_id}/lessons/{lesson_id}/indexing", response_model=IndexingPreference)
    def set_lesson_preference(course_id: int, lesson_id: str, body: IndexingPreference, actor=Depends(principal)):
        p3.require_lesson_manager(actor, course_id, lesson_id)
        store.set_lesson_enabled(course_id, lesson_id, body.enabled, actor.user_id)
        return {"enabled": body.enabled}

    def sync_lesson(actor, course_id, lesson_id):
        # Serialize embedding updates; opt-out independently deletes indexed content and
        # Store.save prevents an in-flight embedding from restoring disabled lessons.
        with sync_lock:
            if not store.lesson_enabled(course_id, lesson_id):
                return None
            try:
                raw = p3.published_lesson(actor, course_id, lesson_id)
                return ingestion.upload(f"p3-lesson-{lesson_id}.txt", raw, course_id, actor.user_id,
                                        lesson_id=lesson_id)
            except Problem as exc:
                if exc.status == 403 or (exc.status in (404, 409) and not store.lesson_enabled(course_id, lesson_id)):
                    return None
                raise

    @app.post("/api/v1/knowledge/courses/{course_id}/lessons/{lesson_id}/sync", response_model=DocumentResponse | None)
    def sync_one(course_id: int, lesson_id: str, actor=Depends(principal)):
        p3.require_course(actor, course_id, manage=True)
        return sync_lesson(actor, course_id, lesson_id)

    def sync_course(actor, course_id):
        return [doc for lesson in p3.published_lessons(actor, course_id, manage=False)
                if (doc := sync_lesson(actor, course_id, lesson["id"])) is not None]


    @app.post("/api/v1/knowledge/import-lesson", status_code=201, response_model=DocumentResponse)
    def import_lesson(body: ImportRequest, actor=Depends(principal)):
        p3.require_course(actor, body.course_id, manage=True)
        limiter.check(actor.user_id, "document", 15)
        if not body.approved:
            raise Problem(400, "Confirm approved training content.")
        result = sync_lesson(actor, body.course_id, body.lesson_id)
        if result is None:
            raise Problem(409, "Lesson is disabled or not published.")
        metrics.documents.labels("import").inc()
        return result

    assistant = ContextAssistant(store, p3, embedder, generator, metrics, sync_lesson, current_import)

    @app.get("/api/v1/knowledge/conversations")
    def conversations(actor=Depends(principal)):
        return assistant.conversations.list(actor)

    @app.get("/api/v1/knowledge/conversations/{session_id}")
    def conversation(session_id: str, actor=Depends(principal)):
        result = assistant.history(actor, session_id)
        # Authorization bookkeeping remains on the server.
        return {**result, "messages": [{"question": turn["question"], "response": {key: value for key, value in turn["response"].items() if key != "context_sources"}}
                                      for turn in result["messages"]]}

    @app.delete("/api/v1/knowledge/conversations/{session_id}", status_code=204)
    def delete_conversation(session_id: str, actor=Depends(principal)):
        assistant.conversations.delete(actor, session_id)
        return Response(status_code=204)

    @app.post("/api/v1/ask", response_model=AnswerResponse)
    def ask(body: AskRequest, request: Request, actor=Depends(principal)):
        limiter.check(actor.user_id, "ask", 30)
        if body.automatic:
            return {**assistant.ask(actor, body.question, body.session_id, body.context_course_id, body.context_lesson_id),
                    "request_id": request.state.request_id}
        p3.require_course(actor, body.course_id)
        if assessment_intent(body.question) and CHEAT.search(body.question):
            sid, history = rag.sessions.load(body.session_id, actor.user_id, body.course_id)
            rag.sessions.append(sid, actor.user_id, body.course_id, body.question, history)
            return {"answer": REFUSAL, "sources": [], "grounded": False, "kind": "restricted",
                    "session_id": sid, "mode": generator.mode, "request_id": request.state.request_id}
        allowed = [f'{doc["id"]}:{doc["version"]}' for doc in sync_course(actor, body.course_id)] if body.course_id is not None else []
        return {**rag.ask(actor, body.question, body.course_id, body.session_id, allowed),
                "request_id": request.state.request_id}

    @app.post("/api/v1/documents", status_code=201, response_model=DocumentResponse)
    def upload(file: UploadFile = File(...), course_id: int | None = Form(default=None, gt=0),
               approved: bool = Form(default=False), actor=Depends(principal)):
        p3.require_course(actor, course_id, manage=True)
        limiter.check(actor.user_id, "document", 15)
        if not approved:
            raise Problem(400, "Confirm the document is approved training material without private learner data.")
        raw = file.file.read(MAX_BYTES+1)
        result = ingestion.upload(file.filename or "", raw, course_id, actor.user_id)
        metrics.documents.labels("duplicate" if result["duplicate"] else "upload").inc()
        return result

    @app.get("/api/v1/documents", response_model=list[DocumentResponse])
    def list_documents(course_id: int | None = None, actor=Depends(principal)):
        if course_id is not None and course_id <= 0:
            raise Problem(400, "Course ID must be positive.")
        p3.require_course(actor, course_id)
        return [doc for doc in store.list_documents(course_id)
                if actor.role != "STUDENT" or current_import(doc, actor)]

    def permitted(doc_id, actor, manage=False):
        doc = store.metadata(doc_id)
        try:
            p3.require_course(actor, doc["course_id"], manage=manage)
        except Problem as exc:
            if exc.status == 403:
                raise Problem(404, "Document not found.") from exc
            raise
        return doc

    @app.get("/api/v1/documents/{doc_id}", response_model=DocumentResponse)
    def status(doc_id: str, actor=Depends(principal)):
        doc = permitted(doc_id, actor)
        if actor.role == "STUDENT" and not current_import(doc, actor):
            raise Problem(404, "Document no longer current.")
        return doc

    @app.get("/api/v1/documents/{doc_id}/source/{chunk_id}", response_model=SourceResponse)
    def source(doc_id: str, chunk_id: str, actor=Depends(principal)):
        doc = permitted(doc_id, actor)
        if not current_import(doc, actor):
            raise Problem(404, "Source no longer current. Ask the course manager to reindex it.")
        evidence = store.source(doc_id, chunk_id, doc["course_id"])
        return {**evidence.source(), "text": evidence.chunk.text}

    @app.delete("/api/v1/documents/{doc_id}", status_code=204)
    def delete(doc_id: str, actor=Depends(principal)):
        doc = permitted(doc_id, actor, manage=True)
        if doc["lesson_id"] is not None:
            store.set_lesson_enabled(doc["course_id"], doc["lesson_id"], False, actor.user_id)
        else:
            store.remove(doc_id, actor.user_id)
        metrics.documents.labels("delete").inc()
        return Response(status_code=204)

    @app.post("/api/v1/reindex", response_model=list[DocumentResponse])
    def reindex(body: ReindexRequest, actor=Depends(principal)):
        docs = [permitted(doc_id, actor, manage=True) for doc_id in body.document_ids]
        limiter.check(actor.user_id, "document", 15)
        result = [ingestion.reindex(doc["id"], actor.user_id,
                    p3.published_lesson(actor, doc["course_id"], doc["lesson_id"]) if doc["lesson_id"] else None)
                  for doc in docs]
        metrics.documents.labels("reindex").inc(len(result))
        return result

    return app

def local_app():
    # Bound local-only by the CLI; no paid providers and no outbound tracing.
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    os.environ["LANGSMITH_TRACING"] = "false"
    root = Path(__file__).resolve().parents[2]
    db = Path(os.getenv("P4_DATABASE", str(root / ".local-development" / "project4" / "rag.sqlite3")))
    mode = os.getenv("P4_ANSWER_MODE", "extractive")
    embeddings = os.getenv("P4_EMBEDDINGS", "hash")
    if mode not in ("extractive", "ollama") or embeddings not in ("hash", "ollama"):
        raise ValueError("P4_ANSWER_MODE must be extractive or ollama; P4_EMBEDDINGS must be hash or ollama.")
    p3_http = httpx.Client(base_url="http://127.0.0.1:8080", timeout=15, trust_env=False)
    model_http = httpx.Client(base_url="http://127.0.0.1:11434", timeout=240, trust_env=False)
    embedder = (OllamaEmbedder(model_http, os.getenv("P4_EMBEDDING_MODEL", "nomic-embed-text"))
                if embeddings == "ollama" else HashEmbedder())
    generator = (OllamaAnswer(model_http, os.getenv("P4_LLM_MODEL", "qwen2.5:7b"))
                 if mode == "ollama" else ExtractiveAnswer())
    return create_app(Store(db), P3Client(p3_http), embedder, generator, clients=(p3_http, model_http))
