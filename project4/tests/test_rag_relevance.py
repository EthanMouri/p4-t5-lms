"""Regression tests for real LMS arithmetic content and off-topic model selections."""
import json
from pathlib import Path

import httpx
import pytest

from project4.contracts import Chunk, Evidence, Principal, Problem
from project4.module1_ingestion.ingestion import Ingestion
from project4.module2_embeddings.embedding import HashEmbedder
from project4.module3_retrieval.store import Store
from project4.module4_rag.rag import (
    ABSTAIN, ExtractiveAnswer, OllamaAnswer, RAG, Sessions,
    question_parts, ranked_passages,
)
from project4.module6_evaluation.metrics import Metrics
from project4.module6_evaluation.p3_client import P3Client

ROOT = Path(__file__).resolve().parents[2]
LESSON = "83d3e262-fd55-43f3-a1df-32118d4ec7ef"
QUESTION = "What do parenthesis do in a Java program? And what happens to decimals in integer division"
STUDENT = Principal(31, "STUDENT", "test")


class SimilarEmbedder:
    """Adversarial dense retrieval: every chunk looks equally related."""
    model = "simulated-ollama"

    def embed(self, _text):
        return [1.0]


@pytest.fixture
def arithmetic(tmp_path):
    # Read the original published lesson from the real Project 3 Mongo seed,
    # rather than create a synthetic passage tailored to the regression.
    seed = (ROOT / "infrastructure/mongodb/development-data/02-005-load-lessons-mongo.js").read_text(encoding="utf-8")
    start = seed.index(f'"_id": "{LESSON}"')
    published = seed.index('"published": ', start) + len('"published": ')
    content, _ = json.JSONDecoder().raw_decode(seed[published:])
    client = P3Client(httpx.Client(base_url="http://test", transport=httpx.MockTransport(
        lambda _: httpx.Response(200, json={"id": LESSON, "courseId": 2, "content": content}))))
    raw = client.published_lesson(STUDENT, 2, LESSON)
    store = Store(tmp_path / "rag.sqlite")
    embed = SimilarEmbedder()
    ingest = Ingestion(store, embed)
    policy = ingest.upload("policy.md", (ROOT / "project4/examples/training-policy.md").read_bytes(), None, 1)
    lesson = ingest.upload(f"p3-lesson-{LESSON}.txt", raw, 2, 1, lesson_id=LESSON)
    return store, embed, lesson, policy


def test_question_split_and_limits():
    assert question_parts(QUESTION) == [
        "What do parenthesis do in a Java program", "what happens to decimals in integer division"]
    assert question_parts("What is Java and how do classes work?; And who uses them?") == [
        "What is Java", "how do classes work", "who uses them"]
    assert question_parts("??") == ["??"]
    with pytest.raises(Problem, match="five"):
        question_parts("A? B? C? D? E? F?")
    assert ranked_passages("???", []) == []
    assert ranked_passages("Java", [Evidence(Chunk("id", "doc", 1, "  \n", 1), "doc", 1, None)]) == []


@pytest.mark.parametrize("neural", [True, False])
def test_real_arithmetic_multi_part_no_unrelated_policy(arithmetic, neural):
    store, embed, lesson, policy = arithmetic
    allowed = [f"{lesson['id']}:{lesson['version']}"]
    calls = []

    def model(request):
        body = json.loads(request.content)
        message = body["messages"][-1]["content"]
        excerpts = json.loads(message.split("Candidate excerpts: ")[1])
        calls.append(message)
        assert all("Password resets" not in item["text"] for item in excerpts)
        assert all("A percentage is a fraction multiplied by 100." not in item["text"] for item in excerpts)
        if "parenthesis" in message.split("Prior questions")[0]:
            # Select a second relevant excerpt, not necessarily the highest ranked one.
            quote = next(item for item in excerpts if "Parentheses make a formula easier to read." in item["text"])
            answer = {"chunk_id": quote["chunk_id"], "quote": quote["text"]}
        else:
            # Model tries to return the user's actual erroneous reply. Even if
            # these quotes exist in the full indexed corpus, the gate rejects them.
            full = store.search([1], embed.model, 2, allowed_imports=allowed)
            policy_chunk = next(e for e in full if e.chunk.document_id == policy["id"])
            arithmetic_chunk = next(e for e in full if "A percentage is a fraction multiplied by 100." in e.chunk.text)
            answer = {"chunk_id": arithmetic_chunk.chunk.id, "quote": "A percentage is a fraction multiplied by 100."}
            wrong = {"chunk_id": policy_chunk.chunk.id, "quote": "Password resets are handled by the LMS administrator."}
            return httpx.Response(200, json={"message": {"content": json.dumps({"quotes": [answer, wrong]})}})
        return httpx.Response(200, json={"message": {"content": json.dumps({"quotes": [answer]})}})

    generator = OllamaAnswer(httpx.Client(base_url="http://test", transport=httpx.MockTransport(model)), "local") if neural else ExtractiveAnswer()
    rag = RAG(store, embed, generator, Sessions(store), Metrics())
    output = rag.ask(STUDENT, QUESTION, 2, None, allowed)
    assert output["grounded"]
    assert "parentheses change the grouping" in output["answer"].lower(), output
    assert "discards the fractional part" in output["answer"].lower() or "loses the fractional part" in output["answer"].lower(), output
    assert "1. What do parenthesis" in output["answer"]
    assert "2. what happens to decimals" in output["answer"]
    assert "Password resets" not in output["answer"] and "A percentage is a fraction" not in output["answer"]
    assert all(s["lesson_id"] == LESSON for s in output["sources"])
    for source in output["sources"]:
        assert store.source(source["document_id"], source["chunk_id"], 2).chunk.text
    if neural:
        assert len(calls) == 2
        # Follow-up should retrieve using only the new question, even though the
        # previous compound question is stored in the conversation.
        follow = rag.ask(STUDENT, "And what happens to decimals in integer division?", 2, output["session_id"], allowed)
        assert "fractional part" in follow["answer"]
        assert "Password resets" not in follow["answer"]


def test_partial_and_unsupported_arithmetic_questions(arithmetic):
    store, embed, lesson, _ = arithmetic
    allowed = [f"{lesson['id']}:{lesson['version']}"]
    rag = RAG(store, embed, ExtractiveAnswer(), Sessions(store), Metrics())
    part = rag.ask(STUDENT, "What is integer division? And who discovered quantum entanglement?", 2, None, allowed)
    assert part["grounded"] and "integer division" in part["answer"].lower()
    assert ABSTAIN in part["answer"] and "2. who discovered quantum entanglement" in part["answer"]
    assert rag.ask(STUDENT, "Quantum entanglement? Weather forecast?", 2, None, allowed)["answer"] == ABSTAIN
    assert rag.ask(STUDENT, "Integer division?", 2, None)["answer"] == ABSTAIN
    assert rag.ask(STUDENT, "Integer division?", 9, None, allowed)["answer"] == ABSTAIN
    # Global documents remain useful when they actually address a course user's question.
    policy = rag.ask(STUDENT, "How do password resets work?", 2, None, allowed)
    assert "Password resets are handled" in policy["answer"] and policy["sources"][0]["course_id"] is None


def test_hybrid_lexical_rescue_and_duplicate_passages(tmp_path):
    store = Store(tmp_path / "rag.sqlite")
    embed = SimilarEmbedder()
    ingest = Ingestion(store, embed)
    doc = ingest.upload("fact.txt", b"Integer division loses the fractional part. Integer division loses the fractional part.", 2, 1)
    for n in range(25):
        ingest.upload(f"noise-{n}.txt", b"Password resets are handled by an administrator.", 2, 1)
    # Force the exact fact below the dense threshold. Keyword overlap still
    # rescues it ahead of 25 semantically high-scoring irrelevant chunks.
    with store.connection() as db:
        db.execute("UPDATE chunks SET vector='[-1.0]' WHERE document_id=?", (doc["id"],))
    evidence = store.search([1], embed.model, 2, top_k=1, keywords={"integ", "divis"})
    assert evidence[0].chunk.document_id == doc["id"]
    result = ranked_passages("Integer division?", evidence)
    assert len(result) == 1 and "fractional part" in result[0][0]


def test_specific_course_fact_beats_broad_global_match(tmp_path):
    store = Store(tmp_path / "rag.sqlite")
    embed = SimilarEmbedder()
    ingest = Ingestion(store, embed)
    ingest.upload("policy.md", b"Integer division is mentioned in general course policy.", None, 1)
    ingest.upload("lesson.txt", b"Explain integer division. Integer division loses the fractional part before assignment.", 2, 1)
    rag = RAG(store, embed, ExtractiveAnswer(), Sessions(store), Metrics())
    result = rag.ask(STUDENT, "Integer division?", 2, None)
    assert "loses the fractional part" in result["answer"]
    assert "general course policy" not in result["answer"] and "Explain integer division" not in result["answer"]
    assert all(s["course_id"] == 2 for s in result["sources"])


def test_learning_objective_is_not_an_answer():
    evidence = [Evidence(Chunk("id", "doc", 1, "Explain integer division.", 1), "doc", 1, 2)]
    assert ranked_passages("Integer division?", evidence) == []
    # An actual instructional sentence with additional details can still be used.
    evidence = [Evidence(Chunk("id", "doc", 1, "Use integer division to obtain the whole-number quotient.", 1), "doc", 1, 2)]
    assert ranked_passages("Integer division?", evidence)
