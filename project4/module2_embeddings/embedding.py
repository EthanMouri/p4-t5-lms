"""Deterministic offline embeddings and optional local Ollama semantic embeddings."""
import hashlib
import math
import re
import httpx
import snowballstemmer
from project4.contracts import Chunk, Page, Problem

STOP = frozenset("a an the and or of to in is are was were be for on at with what when how why who which can i you it do does did this that by from as me my your tell about please".split())

def terms(text: str) -> list[str]:
    return snowballstemmer.stemmer("english").stemWords([word for word in re.findall(r"[^\W_]+", text.lower()) if word not in STOP])

def chunk_pages(document_id: str, version: int, pages: list[Page], size=180, overlap=30):
    if size < 2 or not 0 <= overlap < size:
        raise ValueError("Invalid chunk size or overlap")
    chunks = []
    for page in pages:
        words = list(re.finditer(r"\S+", page.text))
        for offset in range(0, len(words), size - overlap):
            end = min(offset + size, len(words))
            start = words[offset].start()
            line_start = page.text.rfind("\n", 0, start) + 1
            if not page.text[line_start:start].strip():
                start = line_start
            chunks.append(Chunk(f"{document_id}-v{version}-p{page.page}-c{offset}", document_id,
                                version, page.text[start:words[end-1].end()], page.page))
            if end == len(words):
                break
    return chunks

class HashEmbedder:
    """Free and offline; a lexical baseline, not a neural semantic model."""
    model = "hash-stem-v2-512"
    def embed(self, text: str) -> list[float]:
        vector = [0.0] * 512
        for token in terms(text):
            key = int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "big")
            vector[key % len(vector)] += 1.0
        norm = math.sqrt(sum(v * v for v in vector))
        return [v / norm for v in vector] if norm else vector

class OllamaEmbedder:
    def __init__(self, client: httpx.Client, model: str):
        self.client = client
        self.name = model
        self.model = f"ollama:{model}"

    def embed(self, text: str) -> list[float]:
        try:
            response = self.client.post("/api/embed", json={"model": self.name, "input": text})
            response.raise_for_status()
            vector = response.json()["embeddings"][0]
            if not vector or any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in vector):
                raise ValueError("Invalid embedding")
            norm = math.sqrt(sum(v * v for v in vector))
            if not norm:
                raise ValueError("Empty embedding")
            return [v / norm for v in vector]
        except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError) as exc:
            raise Problem(503, "Local embedding model unavailable or invalid. Check Ollama.") from exc
