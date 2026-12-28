# Document ingestion

Replace ingestion.py. Keep extract(name, raw), Ingestion(store, embedder), upload(name, raw, course_id, actor, force=False, expected=None, lesson_id=None) and reindex(doc_id, actor, fresh=None). Return the shared document metadata expected by M5. Validation and activation must happen before an index can be searched.

See [Project 4 README](../README.md) for the team contracts. Shared tests are under project4/tests. Run the P4-only coverage gate after replacement.
