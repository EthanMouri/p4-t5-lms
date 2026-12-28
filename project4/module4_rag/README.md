# RAG orchestration

Replace rag.py. Keep RAG.ask(principal, question, course_id, session_id, allowed_imports=()), Sessions and generator select(question, evidence, history). Validate exact source excerpts and IDs; an unsupported question must abstain. History is not evidence.

See [Project 4 README](../README.md) for the team contracts. Shared tests are under project4/tests. Run the P4-only coverage gate after replacement.
