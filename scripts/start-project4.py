"""Run at repository root using your Project 4 virtual-environment Python."""
import argparse
import os
import sys
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description="Start local Project 4 on 127.0.0.1:8087.")
    parser.add_argument("--offline", action="store_true", help="No AI model download; hashed retrieval + extractive answers.")
    parser.add_argument("--llm-model", default=os.getenv("P4_LLM_MODEL", "qwen2.5:7b"))
    parser.add_argument("--embedding-model", default="nomic-embed-text")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.environ["P4_ANSWER_MODE"] = "extractive" if args.offline else "ollama"
    os.environ["P4_EMBEDDINGS"] = "hash" if args.offline else "ollama"
    os.environ["P4_LLM_MODEL"] = args.llm_model
    os.environ["P4_EMBEDDING_MODEL"] = args.embedding_model
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    import uvicorn
    uvicorn.run("project4.module5_api.app:local_app", factory=True, host="127.0.0.1", port=8087, access_log=False)

if __name__ == "__main__":
    main()
