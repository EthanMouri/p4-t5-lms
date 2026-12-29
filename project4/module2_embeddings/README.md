# Chunking and embeddings

Replace embedding.py. Keep chunk_pages(document_id, version, pages, size, overlap), terms(text), HashEmbedder and OllamaEmbedder. Implement the Embedder contract (model and embed(text)). Retain original whitespace, line breaks and code indentation when chunking. Stable IDs, normalized vectors and model identity are important for M3.

See [Project 4 README](../README.md) for the team contracts. Shared tests are under project4/tests. Run the P4-only coverage gate after replacement.
