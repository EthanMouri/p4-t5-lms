# Vector retrieval

Replace store.py. Keep the Store methods used by ingestion, RAG, sessions and API. Filter course, model, current version and approved imported lesson/version before exposing searchable text; write document and chunk updates atomically. Do not access P3 databases. The search method accepts optional stemmed keywords for lexical rescue and ranks matching authorized chunks before dense-only matches.

See [Project 4 README](../README.md) for the team contracts. Shared tests are under project4/tests. Run the P4-only coverage gate after replacement.
