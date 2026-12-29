"""Test the live verification utility without requiring a real Docker stack."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

spec = importlib.util.spec_from_file_location("verify_chatbot", Path(__file__).resolve().parents[2] / "scripts/project 4/verify_chatbot.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def clients(failure=None):
    events = []

    def send(request):
        path = request.url.path
        role = request.headers.get("cookie", "").split("=")[-1]
        events.append((request.method, path, role))
        if path == "/api/auth/login":
            role = json.loads(request.content)["email"].split("@")[0]
            if failure == "login":
                return httpx.Response(401)
            return httpx.Response(200, text=f"{role}@example.com", headers={"set-cookie": f"access_token={role}; Path=/"})
        if path == "/api/auth/logout":
            if failure == "logout":
                raise httpx.ConnectError("offline")
            return httpx.Response(200)
        if path == "/api/auth/me":
            return httpx.Response(200, json={"role": "WRONG" if failure == "profile" else role.upper(), "email": f"{role}@example.com"})
        if path == "/api/v1/knowledge/health":
            if not role:
                return httpx.Response(401)
            return httpx.Response(200, json={"status": "DOWN" if failure == "health" else "UP", "embedding_model": "hash", "answer_mode": "extractive"})
        if path == "/api/v1/documents":
            if role == "student":
                return httpx.Response(201 if failure == "upload_permission" else 403)
            assert smoke.NAME.encode() in request.content and b"approved" in request.content
            return httpx.Response(201, json={"id": "sample", "chunk_count": 0 if failure == "index" else 1, "model": "hash"})
        if path == "/api/v1/ask":
            assert json.loads(request.content)["automatic"] is True
            return httpx.Response(200, json={
                "session_id":"smoke", "mode": "wrong" if failure == "mode" else "extractive",
                "grounded": failure != "abstain",
                "answer": "wrong" if failure == "answer" else "Java prerequisites include programming fundamentals",
                "sources": [{"document_id": "wrong" if failure == "citation" else "sample", "chunk_id": "part"}],
            })
        if path == "/api/v1/knowledge/conversations/smoke":
            return httpx.Response(204)
        if path == "/api/v1/documents/sample/source/part":
            return httpx.Response(200, json={"text": "wrong" if failure == "source" else "Java prerequisites include programming fundamentals"})
        raise AssertionError(path)

    transport = httpx.MockTransport(send)
    return (httpx.Client(base_url="http://test", transport=transport),
            httpx.Client(base_url="http://test", transport=transport), events)


@pytest.mark.parametrize("failure", [None, "logout"])
def test_happy_path(failure):
    admin, student, events = clients(failure)
    with admin, student:
        smoke.verify(admin, student)
    assert ("POST", "/api/auth/logout", "student") in events
    assert ("POST", "/api/auth/logout", "admin") in events


@pytest.mark.parametrize("failure, message", [
    ("login", "HTTP 401"), ("profile", "identity"), ("health", "not healthy"),
    ("index", "not indexed"), ("mode", "wrong answer mode"), ("abstain", "abstained"),
    ("answer", "expected Java"), ("citation", "did not cite"), ("source", "did not open"),
    ("upload_permission", "expected 403"),
])
def test_rejects_invalid_live_response(failure, message):
    admin, student, events = clients(failure)
    with admin, student, pytest.raises(RuntimeError, match=message):
        smoke.verify(admin, student)
    if failure != "login":
        assert ("POST", "/api/auth/logout", "admin") in events


@pytest.mark.parametrize("ok", [True, False])
def test_main_exit_status(monkeypatch, ok):
    admin, student, _ = clients(None if ok else "health")
    iterator = iter([admin, student])
    monkeypatch.setattr(smoke, "httpx", SimpleNamespace(Client=lambda **_: next(iterator), HTTPError=httpx.HTTPError))
    assert smoke.main() == (0 if ok else 1)


@pytest.mark.parametrize("enrolled", [False, True])
def test_actual_offline_assistant_smoke(tmp_path, enrolled):
    """Use the real P4 routes, SQLite, indexing, retrieval and cookie verification."""
    from datetime import datetime, timedelta, timezone

    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from fastapi import FastAPI, Request, Response
    from fastapi.testclient import TestClient
    from project4.module2_embeddings.embedding import HashEmbedder
    from project4.module3_retrieval.store import Store
    from project4.module4_rag.rag import ExtractiveAnswer
    from project4.module5_api.app import create_app
    from project4.module6_evaluation.p3_client import P3Client

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk["kid"] = "local"
    lesson_id = "bc32af3e-70b3-4914-9eb7-625330234f3d"
    course_title = "Java Foundations: From First Program to Learning Tracker"
    def gateway(request):
        path = request.url.path
        if path.endswith("jwks.json"):
            return httpx.Response(200, json={"keys": [jwk]})
        if enrolled and path == "/api/classes/enrolled":
            return httpx.Response(200, json=[{"id": 2, "title": course_title, "courseStatus": "PUBLISHED"}])
        if enrolled and path == "/api/v1/courses/2/modules":
            return httpx.Response(200, json={"courseId":2, "courseTitle":course_title, "assessments":{},
                "modules":[{"name":"Collections","items":[{"kind":"lesson","title":"ArrayList and Growing Lesson Lists","lessonId":lesson_id}]}]})
        if enrolled and path == f"/api/v1/courses/2/content/lessons/{lesson_id}":
            return httpx.Response(200, json={"id":lesson_id,"courseId":2,"content":{"name":"ArrayList and Growing Lesson Lists","learningObjectives":["Explain Java collections."],"description":{"type":"text","text":"Java programming uses arrays and ArrayLists."}}})
        return httpx.Response(200,json=[])
    p3 = P3Client(httpx.Client(base_url="http://test", transport=httpx.MockTransport(gateway)))
    store = Store(tmp_path / "smoke.sqlite3")
    proxy = FastAPI()

    @proxy.post("/api/auth/login")
    def login(body: dict, response: Response):
        email = body["email"]
        role = email.split("@")[0].upper()
        now = datetime.now(timezone.utc)
        token = jwt.encode(dict(sub="1" if role == "ADMIN" else "2", email=email, roles=[role],
                                iat=now, exp=now+timedelta(minutes=5),
                                iss="http://127.0.0.1:8081", aud=["lms-api"]), key,
                           algorithm="RS256", headers={"kid": "local"})
        response.set_cookie("access_token", token)
        return email

    @proxy.get("/api/auth/me")
    def me(request: Request):
        actor = p3.authenticate(request.cookies["access_token"])
        return {"role": actor.role, "email": f"{actor.role.lower()}@example.com"}

    @proxy.post("/api/auth/logout")
    def logout(response: Response):
        response.delete_cookie("access_token")
        return "ok"

    proxy.mount("/", create_app(store, p3, HashEmbedder(), ExtractiveAnswer()))
    with TestClient(proxy, headers={"Origin": smoke.ORIGIN}) as admin, TestClient(proxy, headers={"Origin": smoke.ORIGIN}) as student:
        smoke.verify(admin, student)
        smoke.verify(admin, student)
    documents = store.list_documents(None)
    assert len(documents) == 1 and documents[0]["version"] == 1
    if enrolled:
        assert store.lookup(f"p3-lesson-{lesson_id}.txt",2) is not None


def test_cli_entrypoint(monkeypatch):
    import runpy

    admin, student, _ = clients()
    iterator = iter([admin, student])
    monkeypatch.setattr(httpx, "Client", lambda **_: next(iterator))
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(Path(smoke.__file__)), run_name="__main__")
    assert exc.value.code == 0
