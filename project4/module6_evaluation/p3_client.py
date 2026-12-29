"""Only use Project 3's public authenticated HTTP contracts; never read its databases."""
import re
import httpx
import uuid
import jwt
from project4.contracts import Principal, Problem

class P3Client:
    def __init__(self, client: httpx.Client):
        self.client = client

    def _get(self, path, token=None):
        try:
            response = self.client.get(path, headers={"Authorization": f"Bearer {token}"} if token else {})
            if response.status_code == 401:
                raise Problem(401, "Sign in again.")
            if response.status_code in (403, 404):
                raise Problem(403, "Course access denied.")
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise Problem(503, "Project 3 is unavailable. Check the API Gateway and services.") from exc

    def authenticate(self, token: str):
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256":
                raise ValueError("Algorithm")
            keys = self._get("/.well-known/jwks.json")["keys"]
            matches = [key for key in keys if key.get("kty") == "RSA" and
                       (header.get("kid") is None or key.get("kid") == header["kid"])]
            if len(matches) != 1:
                raise ValueError("Signing key")
            claims = jwt.decode(token, jwt.PyJWK.from_dict(matches[0]).key, algorithms=["RS256"],
                                issuer="http://127.0.0.1:8081", audience="lms-api",
                                options={"require": ["exp", "iat", "sub", "iss", "aud", "roles", "email"]})
            user_id = int(claims["sub"])
            roles = claims["roles"]
            if user_id <= 0 or claims.get("status", "ACTIVE") != "ACTIVE":
                raise ValueError("Inactive user")
            if not isinstance(roles, list) or len(roles) != 1 or roles[0] not in ("STUDENT", "TEACHER", "ADMIN"):
                raise ValueError("Role")
            return Principal(user_id, roles[0], token)
        except (jwt.PyJWTError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise Problem(401, "Invalid or expired access token.") from exc

    def courses(self, principal):
        path = "/api/classes/enrolled" if principal.role == "STUDENT" else "/api/classes/management"
        rows = self._get(path, principal.token)
        try:
            return [{"id": int(row["id"]), "title": row["title"]} for row in rows
                    if principal.role != "STUDENT" or row["courseStatus"] == "PUBLISHED"]
        except (KeyError, TypeError, ValueError) as exc:
            raise Problem(503, "Project 3 course response is invalid.") from exc

    def require_course(self, principal, course_id, manage=False):
        # The same published-content endpoint used by the P3 React application enforces
        # student enrollment, teacher ownership, administrator access and course status.
        if course_id is None:
            if manage and principal.role != "ADMIN":
                raise Problem(403, "Only administrators can manage global documents.")
            return None
        data = self._get(f"/api/v1/courses/{course_id}/modules", principal.token)
        if not isinstance(data, dict) or data.get("courseId") != course_id:
            raise Problem(503, "Project 3 course response is invalid.")
        if manage and (principal.role == "STUDENT" or data.get("canManage") is not True):
            raise Problem(403, "Course management permission required.")

        return data

    def published_lessons(self, principal, course_id, manage=True):
        data = self.require_course(principal, course_id, manage=manage)
        try:
            return [{"id": item["lessonId"], "title": item["title"]} for module in data["modules"]
                    for item in module["items"] if item["kind"] == "lesson"]
        except (KeyError, TypeError) as exc:
            raise Problem(503, "Project 3 lesson list is invalid.") from exc

    def require_lesson_manager(self, principal, course_id, lesson_id):
        self.require_course(principal, course_id, manage=True)
        self._validate_lesson_id(lesson_id)
        data = self._get(f"/api/v1/module3/courses/{course_id}/lessons/{lesson_id}/editor", principal.token)
        if not isinstance(data, dict) or data.get("id") != lesson_id or data.get("courseId") != course_id:
            raise Problem(503, "Project 3 lesson editor response is invalid.")

    @staticmethod
    def _validate_lesson_id(lesson_id):
        try:
            if str(uuid.UUID(lesson_id)) != lesson_id.lower():
                raise ValueError("UUID")
        except (ValueError, AttributeError) as exc:
            raise Problem(400, "Provide a valid P3 lesson ID.") from exc
    def published_lesson(self, principal, course_id, lesson_id):
        self._validate_lesson_id(lesson_id)
        data = self._get(f"/api/v1/courses/{course_id}/content/lessons/{lesson_id}", principal.token)
        try:
            if data["id"] != lesson_id or data["courseId"] != course_id:
                raise ValueError("Lesson identity")
            content = data["content"]
            parts = ["# " + content["name"], "## Learning objectives", *content["learningObjectives"], "## Lesson content"]
            for field in ("description", "realWorldExample", "implementation"):
                parts.extend(teaching_text(content.get(field)))
            return "\n\n".join(parts).encode("utf-8")
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise Problem(503, "Project 3 published lesson is invalid.") from exc

def tiptap_text(node):
    """Only copy published teaching text, never completion, practice solutions, URLs or answers."""
    if isinstance(node, dict):
        if node.get("type") == "text" and isinstance(node.get("text"), str):
            return [node["text"]]
        if node.get("type") == "codeBlock":
            code = "".join(tiptap_text(node.get("content")))
            language = (node.get("attrs") or {}).get("language") or ""
            # Preserve literal line breaks/indentation. The client renders text, never HTML.
            return [f"```{language}\n{code}\n```"]
        if node.get("type") == "hardBreak":
            return ["\n"]
        if node.get("type") in ("paragraph", "heading"):
            return ["".join(tiptap_text(node.get("content")))]
        return tiptap_text(node.get("content"))
    if isinstance(node, list):
        return [text for child in node for text in tiptap_text(child)]
    return []


SELF_CHECK = re.compile(r"^(?:check your understanding|(?:knowledge|self)[ -]check|quiz|practice (?:activity|questions)|compare the choices|assessment)\b", re.I)
QA_LABEL = re.compile(r"^(?:question|answer|correct answer|solution|q|a)\s*:", re.I)


def teaching_text(node):
    """Exclude exercise blocks before indexing, not after retrieval."""
    if not isinstance(node, dict) or node.get("type") != "doc":
        return tiptap_text(node)
    parts, omit = [], False
    for child in node.get("content", []):
        block = tiptap_text(child)
        label = " ".join(block).strip().replace("**", "").replace("__", "")
        if child.get("type") == "heading":
            omit = bool(SELF_CHECK.match(label))
        if not omit and not QA_LABEL.match(label) and not re.match(r"^(?:for the question above|cross out (?:this|the) incorrect choice)", label, re.I):
            parts.extend(block)
    return parts
