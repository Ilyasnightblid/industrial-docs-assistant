"""Hand-written retrieval SQL: the rights filter stays explicit and visible."""

from dataclasses import asdict, dataclass
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

VECTOR_SQL = """
SELECT c.id, c.document_id, d.title, d.filename, c.heading_path,
       c.page_start, c.page_end, c.content,
       1 - (c.embedding <=> %(embedding)s::vector) AS similarity
FROM rag.chunk c
JOIN app.document d ON d.id = c.document_id
WHERE c.space_id = ANY(%(spaces)s)
ORDER BY c.embedding <=> %(embedding)s::vector
LIMIT %(limit)s
"""


@dataclass(frozen=True)
class Passage:
    chunk_id: UUID
    document_id: UUID
    title: str
    filename: str
    heading_path: str
    page_start: int | None
    page_end: int | None
    content: str
    similarity: float

    def as_dict(self) -> dict:
        data = asdict(self)
        data["chunk_id"] = str(self.chunk_id)
        data["document_id"] = str(self.document_id)
        return data


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{x:.7f}" for x in vector) + "]"


class Retriever:
    def __init__(self, pool: ConnectionPool, embedder):
        self._pool = pool
        self._embedder = embedder

    def search(self, query: str, allowed_space_ids: list[UUID], limit: int = 5) -> list[Passage]:
        # An empty list of spaces means "nothing", never "everything".
        if not allowed_space_ids:
            return []
        params = {
            "embedding": vector_literal(self._embedder.embed([query])[0]),
            "spaces": list(allowed_space_ids),
            "limit": limit,
        }
        with self._pool.connection() as conn, conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")
            # pgvector filters after the index scan; this keeps scanning until enough rows.
            conn.execute("SET LOCAL hnsw.iterative_scan = strict_order")
            with conn.cursor(row_factory=dict_row) as cursor:
                rows = cursor.execute(VECTOR_SQL, params).fetchall()
        return [
            Passage(chunk_id=row.pop("id"), similarity=float(row.pop("similarity")), **row)
            for row in rows
        ]
