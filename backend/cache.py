"""
Two-level cache that maps a question -> generated SQL.

1. Exact: normalized text match (lowercase, punctuation stripped).
2. Semantic: cosine similarity between local sentence embeddings, then a
   guard that requires the same intent and the same entities. Embeddings
   alone score "highest" vs "lowest" and "section A" vs "section B" as
   near-identical, so similarity by itself gives wrong cache hits.

We cache the SQL, not the rows, so results are always fresh when the data
changes, and re-running a SELECT on SQLite costs nothing.
"""
import re
import sqlite3
import threading
import time

import numpy as np
from sentence_transformers import SentenceTransformer

INTENTS = {
    "max": {"highest", "top", "best", "maximum", "max", "greatest"},
    "min": {"lowest", "bottom", "worst", "minimum", "min", "least"},
    "avg": {"average", "mean", "avg"},
    "sum": {"total", "sum"},
    "count": {"count", "many", "number"},
}


def normalize(text: str) -> str:
    text = re.sub(r"[^\w\s]", "", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def signature(text: str):
    """(intents, entities) that must match for two questions to share SQL."""
    tokens = re.findall(r"[A-Za-z0-9]+", text)
    words = {t.lower() for t in tokens}
    intents = {name for name, vocab in INTENTS.items() if words & vocab}
    if "sum" in intents and intents & {"avg", "count"}:
        intents.discard("sum")  # "total mean" / "total number" are not sums
    # numbers and capitalized words that are not the first word (names, values)
    entities = {
        t.lower() for i, t in enumerate(tokens)
        if i > 0 and (t[0].isupper() or t.isdigit())
    }
    entities |= set(re.findall(r"\b(?:section|class|grade)\s+(\w+)", text.lower()))
    return frozenset(intents), frozenset(entities)


class SemanticCache:
    def __init__(self, path="cache.db", threshold=0.78, model_name="all-MiniLM-L6-v2"):
        self.threshold = threshold
        self.model = SentenceTransformer(model_name)
        self.dim = self.model.get_sentence_embedding_dimension()
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS cache(
                id INTEGER PRIMARY KEY,
                question TEXT, norm TEXT UNIQUE, sql TEXT,
                embedding BLOB, hits INTEGER DEFAULT 0, created REAL)"""
        )
        self.conn.commit()
        self._load()

    def _load(self):
        rows = self.conn.execute("SELECT id, embedding FROM cache").fetchall()
        self.ids = [r[0] for r in rows]
        self.matrix = (
            np.vstack([np.frombuffer(r[1], dtype=np.float32) for r in rows])
            if rows else np.empty((0, self.dim), dtype=np.float32)
        )

    def _embed(self, text: str) -> np.ndarray:
        return self.model.encode(text, normalize_embeddings=True).astype(np.float32)

    def get(self, question: str):
        """Return (sql, 'exact' | 'semantic', score) or None."""
        norm = normalize(question)
        with self.lock:
            row = self.conn.execute(
                "SELECT id, sql FROM cache WHERE norm = ?", (norm,)
            ).fetchone()
            if row:
                self._hit(row[0])
                return row[1], "exact", 1.0

            if len(self.ids) == 0:
                return None
            scores = self.matrix @ self._embed(question)  # vectors are normalized
            want = signature(question)
            for idx in np.argsort(-scores)[:5]:
                if scores[idx] < self.threshold:
                    break
                cache_id = self.ids[idx]
                cached_q, sql = self.conn.execute(
                    "SELECT question, sql FROM cache WHERE id = ?", (cache_id,)
                ).fetchone()
                if signature(cached_q) == want:  # same intent and entities
                    self._hit(cache_id)
                    return sql, "semantic", float(scores[idx])
        return None

    def put(self, question: str, sql: str):
        norm = normalize(question)
        emb = self._embed(question)
        with self.lock:
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO cache(question, norm, sql, embedding, created) "
                "VALUES (?,?,?,?,?)",
                (question, norm, sql, emb.tobytes(), time.time()),
            )
            self.conn.commit()
            if cur.rowcount:
                self.ids.append(cur.lastrowid)
                self.matrix = np.vstack([self.matrix, emb])

    def _hit(self, cache_id: int):
        self.conn.execute("UPDATE cache SET hits = hits + 1 WHERE id = ?", (cache_id,))
        self.conn.commit()

    def stats(self):
        n, hits = self.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(hits), 0) FROM cache"
        ).fetchone()
        return {"entries": n, "hits": hits}