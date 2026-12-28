"""Shared interfaces. Replace a module behind these contracts, not the other modules."""
from dataclasses import dataclass
from typing import Protocol

class Problem(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status

@dataclass(frozen=True)
class Principal:
    user_id: int
    role: str
    token: str

@dataclass(frozen=True)
class Page:
    text: str
    page: int

@dataclass(frozen=True)
class Chunk:
    id: str
    document_id: str
    version: int
    text: str
    page: int

@dataclass(frozen=True)
class Evidence:
    chunk: Chunk
    document: str
    score: float
    course_id: int | None
    lesson_id: str | None = None

    def source(self):
        return {"document": self.document, "document_id": self.chunk.document_id,
                "version": self.chunk.version, "page": self.chunk.page, "chunk_id": self.chunk.id,
                "course_id": self.course_id, "lesson_id": self.lesson_id}

class Embedder(Protocol):
    model: str
    def embed(self, text: str) -> list[float]: ...
