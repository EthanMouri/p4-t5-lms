"""Approved uploads: validate, extract pages, de-duplicate, version and atomically index."""
import hashlib
import io
from html.parser import HTMLParser
from pathlib import PurePath
import uuid
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from project4.contracts import Page, Problem
from project4.module2_embeddings.embedding import chunk_pages

MAX_BYTES = 5 * 1024 * 1024
MAX_WORDS = 50_000
FORMATS = {".pdf": "application/pdf", ".md": "text/markdown", ".txt": "text/plain",
           ".html": "text/html", ".htm": "text/html"}

class VisibleHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "head"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "head") and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def extract(name: str, raw: bytes):
    # No filesystem paths, executable content or external fetches.
    if not name or len(name) > 180 or "/" in name or "\\" in name or name in (".", ".."):
        raise Problem(400, "Use a simple document filename.")
    suffix = PurePath(name).suffix.lower()
    if suffix not in FORMATS:
        raise Problem(415, "Supported formats: PDF, Markdown, TXT and HTML.")
    if len(raw) > MAX_BYTES:
        raise Problem(413, "Document exceeds 5 MB.")
    if not raw:
        raise Problem(400, "Document is empty.")
    try:
        if suffix == ".pdf":
            if not raw.startswith(b"%PDF-"):
                raise ValueError("Not a PDF")
            reader = PdfReader(io.BytesIO(raw), strict=True)
            if reader.is_encrypted or len(reader.pages) > 150:
                raise ValueError("Unsupported PDF")
            pages = [Page(p.extract_text() or "", i) for i, p in enumerate(reader.pages, 1)]
        else:
            value = raw.decode("utf-8-sig")
            if "\x00" in value:
                raise ValueError("Binary file")
            if suffix in (".html", ".htm"):
                parser = VisibleHTML()
                parser.feed(value)
                value = " ".join(parser.parts)
            pages = [Page(value, 1)]
    except (ValueError, UnicodeError, PyPdfError, RecursionError, OSError) as exc:
        raise Problem(415, "Invalid, encrypted or unreadable document.") from exc
    count = sum(len(p.text.split()) for p in pages)
    if count == 0 or count > MAX_WORDS:
        raise Problem(400, "Provide a searchable document with 1–50,000 words.")
    return pages, FORMATS[suffix]

class Ingestion:
    def __init__(self, store, embedder):
        self.store, self.embedder = store, embedder

    def upload(self, name, raw, course_id, actor, force=False, expected=None, lesson_id=None):
        if name.startswith("p3-lesson-") and lesson_id is None:
            raise Problem(400, "This filename is reserved for imported LMS lessons.")
        pages, media = extract(name, raw)
        checksum = hashlib.sha256(raw).hexdigest()
        previous = self.store.lookup(name, course_id)
        if expected is not None and (not previous or previous["version"] != expected):
            raise Problem(409, "Document changed while processing; retry.")
        if previous and not force and previous["checksum"] == checksum and previous["model"] == self.embedder.model:
            return {**self.store.metadata(previous["id"]), "duplicate": True}
        doc_id = previous["id"] if previous else str(uuid.uuid4())
        version = previous["version"] + 1 if previous else 1
        chunks = chunk_pages(doc_id, version, pages)
        vectors = [(c, self.embedder.embed(c.text)) for c in chunks]
        doc = dict(id=doc_id, name=name, course_id=course_id, owner_id=actor, version=version,
                   checksum=checksum, media=media, original=raw, model=self.embedder.model, lesson_id=lesson_id)
        self.store.save(doc, vectors, previous["version"] if previous else None, actor, "reindex" if force else "upload")
        return {**self.store.metadata(doc_id), "duplicate": False}

    def reindex(self, doc_id, actor, fresh=None):
        doc = self.store.original(doc_id)
        return self.upload(doc["name"], doc["original"] if fresh is None else fresh, doc["course_id"], actor,
                           force=True, expected=doc["version"], lesson_id=doc["lesson_id"])
