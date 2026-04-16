from __future__ import annotations
import sqlite3
import struct
from fastembed import TextEmbedding

class Embedder:
    def __init__(self, model: str = "BAAI/bge-small-en-v1.5"):
        self._model = TextEmbedding(model_name=model)
        # probe dimension
        first = next(iter(self._model.embed(["probe"])))
        self.dim = len(first)

    def embed(self, text: str) -> list[float]:
        vec = next(iter(self._model.embed([text])))
        return list(map(float, vec))

def _pack(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)

def store_embedding(conn: sqlite3.Connection, fact_id: int, vec: list[float]) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO embeddings (fact_id, embedding) VALUES (?, ?)",
        (fact_id, _pack(vec)),
    )

def vector_search(conn: sqlite3.Connection, query_vec: list[float], k: int = 10) -> list[dict]:
    rows = conn.execute(
        """SELECT fact_id, distance FROM embeddings
           WHERE embedding MATCH ? AND k = ?
           ORDER BY distance""",
        (_pack(query_vec), k),
    ).fetchall()
    return [{"fact_id": r[0], "distance": r[1]} for r in rows]
