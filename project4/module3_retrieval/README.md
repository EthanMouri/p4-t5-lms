# Vector retrieval

Replace store.py. Keep the Store methods used by ingestion, RAG, conversations and API. Filter course, model, current version, published lesson IDs and opt-outs in SQL before retrieving text; write document and chunk updates atomically. Do not access P3 databases. Keep `search_accessible(vector, model, course_ids, lesson_keys, keywords, preferred, top_k)` for automatic semantic/lexical retrieval with optional lesson-title affinity; a named course bounds each independent question's search, `lesson_evidence(course_id, lesson_id, model)` for module summaries, and the original scoped `search` contract. Conversation tables are user-owned and added to the existing SQLite file without dropping data.

See [Project 4 README](../README.md) for the team contracts. Shared tests are under project4/tests. Run the P4-only coverage gate after replacement.
