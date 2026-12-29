"""Index existing student-visible lessons through the authenticated LMS API."""
import sys

import httpx
from verify_chatbot import ORIGIN, check, login


def index_all(client):
    login(client, "admin")

    def request(method, path):
        response = client.request(method, path)
        if response.status_code == 401:
            login(client, "admin")
            response = client.request(method, path)
        return check(response).json()

    courses = request("GET", "/api/classes/management")
    for course in courses:
        if course["courseStatus"] != "PUBLISHED":
            continue
        path = f"/api/v1/knowledge/courses/{course['id']}/lessons"
        lessons = request("GET", path)
        enabled = [lesson for lesson in lessons if lesson["enabled"]]
        print(f"Checking {course['title']}: {len(enabled)} enabled published lessons...", flush=True)
        for lesson in enabled:
            result = request("POST", f"{path}/{lesson['id']}/sync")
            if result and not result["duplicate"]:
                print(f"  Indexed: {lesson['title']}", flush=True)
    print("PASS: Existing published lessons are up to date; disabled lessons were skipped.")


def main():
    try:
        with httpx.Client(base_url="http://127.0.0.1:5173", headers={"Origin": ORIGIN},
                          timeout=300, trust_env=False) as client:
            try:
                index_all(client)
            finally:
                if client.cookies.get("access_token"):
                    client.post("/api/auth/logout", json={})
    except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as exc:
        print(f"FAIL: Lesson indexing: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
