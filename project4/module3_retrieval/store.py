"""SQLite document/vector persistence. ACL predicates run in SQL before any text is returned."""
import json
import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from project4.contracts import Chunk, Evidence, Problem
from project4.module2_embeddings.embedding import terms

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, course_id INTEGER, owner_id INTEGER NOT NULL,
  version INTEGER NOT NULL, checksum TEXT NOT NULL, media TEXT NOT NULL, original BLOB NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('INDEXED')), model TEXT NOT NULL, lesson_id TEXT,
  UNIQUE(name, course_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS global_source_name ON documents(name) WHERE course_id IS NULL;
CREATE TABLE IF NOT EXISTS chunks (
  id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  version INTEGER NOT NULL, page INTEGER NOT NULL, text TEXT NOT NULL, vector TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chunk_documents ON chunks(document_id);
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, course_id INTEGER, expires REAL NOT NULL, history TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lesson_indexing (
  course_id INTEGER NOT NULL, lesson_id TEXT NOT NULL, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
  PRIMARY KEY(course_id, lesson_id)
);
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, title TEXT NOT NULL, updated REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS conversation_turns (
  id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  question TEXT NOT NULL, response TEXT NOT NULL, course_ids TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS conversations_owner ON conversations(user_id, updated);
CREATE TABLE IF NOT EXISTS audit (
  actor INTEGER NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL, occurred TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connection() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def lookup(self, name, course_id):
        with self.connection() as db:
            return db.execute("SELECT id,version,checksum,model FROM documents WHERE name=? AND course_id IS ?",
                              (name, course_id)).fetchone()

    def lesson_enabled(self, course_id, lesson_id):
        with self.connection() as db:
            return self._lesson_enabled(db, course_id, lesson_id)

    @staticmethod
    def _lesson_enabled(db, course_id, lesson_id):
        row = db.execute("SELECT enabled FROM lesson_indexing WHERE course_id=? AND lesson_id=?",
                         (course_id, lesson_id)).fetchone()
        return row is None or bool(row["enabled"])

    def set_lesson_enabled(self, course_id, lesson_id, enabled, actor):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO lesson_indexing VALUES(?,?,?) ON CONFLICT(course_id,lesson_id) "
                       "DO UPDATE SET enabled=excluded.enabled", (course_id, lesson_id, int(enabled)))
            if not enabled:
                db.execute("DELETE FROM documents WHERE course_id=? AND lesson_id=?", (course_id, lesson_id))
            db.execute("INSERT INTO audit(actor,action,resource) VALUES(?,?,?)",
                       (actor, "lesson-enable" if enabled else "lesson-disable", lesson_id))

    def save(self, doc, chunks, previous_version, actor, action):
        """Transactionally replace an index only after all extraction/embedding succeeds."""
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if doc["lesson_id"] is not None and not self._lesson_enabled(db, doc["course_id"], doc["lesson_id"]):
                raise Problem(409, "Lesson indexing is disabled.")
            old = db.execute("SELECT version FROM documents WHERE id=?", (doc["id"],)).fetchone()
            if (old["version"] if old else None) != previous_version:
                raise Problem(409, "Document changed while processing; retry.")
            try:
                db.execute("""INSERT INTO documents(id,name,course_id,owner_id,version,checksum,media,original,state,model,lesson_id)
                              VALUES(:id,:name,:course_id,:owner_id,:version,:checksum,:media,:original,'INDEXED',:model,:lesson_id)
                              ON CONFLICT(id) DO UPDATE SET version=excluded.version,checksum=excluded.checksum,
                              media=excluded.media,original=excluded.original,model=excluded.model""", doc)
            except sqlite3.IntegrityError as exc:
                raise Problem(409, "Document already exists; retry.") from exc
            db.execute("DELETE FROM chunks WHERE document_id=?", (doc["id"],))
            db.executemany("INSERT INTO chunks VALUES(?,?,?,?,?,?)",
                           [(c.id, c.document_id, c.version, c.page, c.text, json.dumps(v)) for c, v in chunks])
            db.execute("INSERT INTO audit(actor,action,resource) VALUES(?,?,?)", (actor, action, doc["id"]))

    def metadata(self, doc_id):
        with self.connection() as db:
            row = db.execute("""SELECT id,name,course_id,version,state,model,lesson_id,checksum,
                 (SELECT count(*) FROM chunks WHERE document_id=documents.id) AS chunk_count
                 FROM documents WHERE id=?""", (doc_id,)).fetchone()
            if row is None:
                raise Problem(404, "Document not found.")
            return dict(row)

    def original(self, doc_id):
        with self.connection() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            if row is None:
                raise Problem(404, "Document not found.")
            return dict(row)

    def list_documents(self, course_id):
        with self.connection() as db:
            return [dict(r) for r in db.execute("""SELECT id,name,course_id,version,state,model,lesson_id,checksum,
                 (SELECT count(*) FROM chunks WHERE document_id=documents.id) AS chunk_count
                 FROM documents WHERE course_id IS NULL OR course_id=? ORDER BY name""", (course_id,))]

    def remove(self, doc_id, actor):
        with self.connection() as db:
            result = db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            if not result.rowcount:
                raise Problem(404, "Document not found.")
            db.execute("INSERT INTO audit(actor,action,resource) VALUES(?,?,?)", (actor, "delete", doc_id))

    def search(self, vector, model, course_id, top_k=5, threshold=0.12, allowed_imports=(), keywords=()):
        with self.connection() as db:
            rows = db.execute("""SELECT c.*,d.name,d.course_id,d.lesson_id FROM chunks c JOIN documents d ON d.id=c.document_id
                WHERE (d.course_id IS NULL OR d.course_id=?) AND d.model=? AND d.version=c.version
                AND (d.lesson_id IS NULL OR (d.id || ':' || d.version) IN (SELECT value FROM json_each(?)))""",
                              (course_id, model, json.dumps(list(allowed_imports)))).fetchall()
        # Dense similarity alone can miss a short exact fact in a large chunk.
        # Optional lexical rescue/ranking runs only over already authorized rows.
        keywords = set(keywords)
        ranked = []
        for row in rows:
            candidate = json.loads(row["vector"])
            if len(candidate) != len(vector):
                continue
            score = sum(a*b for a, b in zip(vector, candidate))
            overlap = len(keywords.intersection(terms(row["text"]))) if keywords else 0
            if math.isfinite(score) and (score >= threshold or overlap):
                ranked.append((overlap, self._evidence(row, score)))
        ranked.sort(key=lambda item: (-item[0], -item[1].score, item[1].chunk.id))
        return [evidence for _, evidence in ranked[:top_k]]

    def search_accessible(self, vector, model, course_ids, lesson_keys, keywords=(), preferred=None, top_k=18, title_affinity=None):
        """Apply authorized course and published lesson filters in SQL, before reading text."""
        with self.connection() as db:
            rows = db.execute("""SELECT c.*,d.name,d.course_id,d.lesson_id FROM chunks c JOIN documents d ON d.id=c.document_id
                WHERE (d.course_id IS NULL OR d.course_id IN (SELECT value FROM json_each(?)))
                AND d.model=? AND d.version=c.version
                AND (d.lesson_id IS NULL OR
                  (d.course_id || ':' || d.lesson_id) IN (SELECT value FROM json_each(?)))
                AND NOT EXISTS (SELECT 1 FROM lesson_indexing l WHERE l.course_id=d.course_id
                  AND l.lesson_id=d.lesson_id AND l.enabled=0)""",
                (json.dumps(list(course_ids)), model, json.dumps(list(lesson_keys)))).fetchall()
        ranked = []
        words = set(keywords)
        title_affinity = title_affinity or {}
        for row in rows:
            candidate = json.loads(row["vector"])
            if len(candidate) != len(vector):
                continue
            score = sum(a*b for a,b in zip(vector,candidate))
            if not math.isfinite(score):
                continue
            overlap = len(words.intersection(terms(row["text"])))
            # Blend semantic and lexical relevance; never require exact wording.
            rank = score + .14 * min(overlap, 6) + (.13 if row["course_id"] == preferred else 0)
            rank += .45 * title_affinity.get(f"{row['course_id']}:{row['lesson_id']}", 0)
            if score >= .12 or overlap:
                ranked.append((rank, self._evidence(row, score)))
        ranked.sort(key=lambda item: (-item[0], item[1].chunk.id))
        return [e for _, e in ranked[:top_k]]

    def lesson_evidence(self, course_id, lesson_id, model):
        with self.connection() as db:
            rows = db.execute("""SELECT c.*,d.name,d.course_id,d.lesson_id FROM chunks c JOIN documents d ON d.id=c.document_id
                WHERE d.course_id=? AND d.lesson_id=? AND d.model=? AND c.version=d.version
                AND NOT EXISTS (SELECT 1 FROM lesson_indexing l WHERE l.course_id=d.course_id
                  AND l.lesson_id=d.lesson_id AND l.enabled=0)
                ORDER BY c.page, LENGTH(c.id), c.id""", (course_id, lesson_id, model)).fetchall()
        return [self._evidence(row, 1.0) for row in rows]

    @staticmethod
    def _evidence(row, score):
        return Evidence(Chunk(row["id"], row["document_id"], row["version"], row["text"], row["page"]),
                        row["name"], score, row["course_id"], row["lesson_id"])

    def source(self, doc_id, chunk_id, course_id):
        with self.connection() as db:
            row = db.execute("""SELECT c.*,d.name,d.course_id,d.lesson_id FROM chunks c JOIN documents d ON d.id=c.document_id
                WHERE d.id=? AND c.id=? AND d.version=c.version AND (d.course_id IS NULL OR d.course_id=?)""",
                             (doc_id, chunk_id, course_id)).fetchone()
            if row is None:
                raise Problem(404, "Source not found or no longer current.")
            return self._evidence(row, 1.0)
