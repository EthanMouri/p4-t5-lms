"""Forty-one reproducible evaluation cases with known evidence and abstentions."""
import json
from pathlib import Path
import pytest
from project4.contracts import Principal
from project4.module1_ingestion.ingestion import Ingestion
from project4.module2_embeddings.embedding import HashEmbedder
from project4.module3_retrieval.store import Store
from project4.module4_rag.rag import ABSTAIN, RAG, Sessions, ExtractiveAnswer
from project4.module6_evaluation.metrics import Metrics

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT/"module6_evaluation"/"questions.json").read_text(encoding="utf-8"))

@pytest.fixture(scope="module")
def evaluation(tmp_path_factory):
    store=Store(tmp_path_factory.mktemp("evaluation")/"test.sqlite")
    embed=HashEmbedder()
    ingest=Ingestion(store,embed)
    for file,course_id in [("training-policy.md",None),("java-course.txt",7)]:
        ingest.upload(file,(ROOT/"examples"/file).read_bytes(),course_id,1)
    return RAG(store,embed,ExtractiveAnswer(),Sessions(store),Metrics()),store

@pytest.mark.parametrize("case",CASES,ids=[c["question"] for c in CASES])
def test_evaluate(case,evaluation):
    rag,store=evaluation
    result=rag.ask(Principal(2,"STUDENT","test"),case["question"],case["course_id"],None)
    if case["document"] is None:
        assert result["answer"]==ABSTAIN and not result["sources"] and not result["grounded"]
    else:
        assert result["grounded"]
        assert any(s["document"]==case["document"] for s in result["sources"])
        assert case["phrase"].lower() in result["answer"].lower()
        for s in result["sources"]:
            evidence=store.source(s["document_id"],s["chunk_id"],case["course_id"])
            assert evidence.chunk.version==s["version"]
