"""Live smoke test through Vite and the real Project 3 gateway (not a unit test)."""
import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "project4/examples/training-policy.md"
NAME = "project4-demo-training-policy.md"
ORIGIN = "http://localhost:5173"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check(response, expected=200):
    require(response.status_code == expected,
            f"{response.request.method} {response.request.url.path}: HTTP {response.status_code}, expected {expected}")
    return response


def login(client, role):
    password = os.environ.get(f"LMS_{role.upper()}_PASSWORD", os.environ.get("LMS_DEMO_PASSWORD", "SecureBank123!"))
    check(client.post("/api/auth/login", json={"email": f"{role}@example.com", "password": password}))
    profile = check(client.get("/api/auth/me")).json()
    require(profile["role"].upper() == role.upper() and profile["email"] == f"{role}@example.com",
            f"Unexpected {role} identity.")
    print(f"PASS: {role} signed in through the real frontend proxy.")


def verify(admin, student):
    check(student.get("/api/v1/knowledge/health"), 401)
    session_id = None
    try:
        login(admin, "admin")
        health = check(admin.get("/api/v1/knowledge/health")).json()
        require(health["status"] == "UP", "Knowledge Assistant is not healthy.")
        # This bundled synthetic sample is explicitly approved. Reuploading identical
        # content/model is deduplicated; switching models refreshes only this sample.
        document = check(admin.post("/api/v1/documents", files={"file": (NAME, SAMPLE.read_bytes(), "text/markdown")},
                                    data={"approved": "true"}), 201).json()
        require(document["chunk_count"] > 0 and document["model"] == health["embedding_model"],
                "Sample document was not indexed with the active model.")
        print(f"PASS: Sample document is indexed ({health['embedding_model']}).")

        login(student, "student")
        answer = check(student.post("/api/v1/ask", json={"question": "Java prerequisites?", "automatic": True})).json()
        session_id = answer["session_id"]
        require(answer["mode"] == health["answer_mode"], "Chatbot returned the wrong answer mode.")
        require(answer["grounded"], "Chatbot abstained on a question with sample evidence. Check the model/logs and try again.")
        require("program" in answer["answer"].lower(),
                "Chatbot did not give the expected Java prerequisites.")
        citation = next((source for source in answer["sources"] if source["document_id"] == document["id"]), None)
        require(citation is not None, "Chatbot did not cite the indexed sample.")
        source = check(student.get(f"/api/v1/documents/{document['id']}/source/{citation['chunk_id']}")).json()
        require("Java prerequisites include programming fundamentals" in source["text"],
                "Source citation did not open the expected teaching content.")
        print(f"PASS: Student received a grounded {answer['mode']} answer and opened its source.")
        check(student.post("/api/v1/documents", files={"file": ("student.txt", b"not approved", "text/plain")},
                           data={"approved": "true"}), 403)
        print("PASS: Student cannot index global documents.")
    finally:
        # Remove only the synthetic smoke conversation, not the user's chats.
        if session_id:
            try:
                student.delete(f"/api/v1/knowledge/conversations/{session_id}")
            except httpx.HTTPError:
                pass
        # Revoke the sessions we created; do not touch any existing browser sessions.
        for client in (student, admin):
            if client.cookies.get("access_token"):
                try:
                    client.post("/api/auth/logout", json={})
                except httpx.HTTPError:
                    pass


def main():
    # Use the real Vite proxy so this covers browser routing and cookie auth.
    options = dict(base_url="http://127.0.0.1:5173", headers={"Origin": ORIGIN},
                   timeout=300, trust_env=False)
    try:
        with httpx.Client(**options) as admin, httpx.Client(**options) as student:
            verify(admin, student)
    except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
