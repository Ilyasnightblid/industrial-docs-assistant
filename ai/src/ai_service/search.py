"""Hand-written retrieval SQL: the rights filter stays explicit and visible.

Three modes: "vector" (variant A), "hybrid" (variant B) and "rerank" (variant C).
"""

from dataclasses import asdict, dataclass, replace
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from ai_service.text import with_code_tokens

CANDIDATES = 20
RRF_K = 60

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


# plainto_tsquery joins words with AND, which matches nothing for most natural questions,
# so an OR query is built from the lexemes. The French configuration drops stop words.
TEXT_SQL = """
WITH q AS (
    SELECT to_tsquery('simple', string_agg(quote_literal(lexeme), ' | ')) AS query
    FROM unnest(tsvector_to_array(to_tsvector('french', %(text)s))) AS lexeme
)
SELECT c.id, c.document_id, d.title, d.filename, c.heading_path,
       c.page_start, c.page_end, c.content,
       1 - (c.embedding <=> %(embedding)s::vector) AS similarity
FROM q
JOIN rag.chunk c ON c.tsv @@ q.query
JOIN app.document d ON d.id = c.document_id
WHERE c.space_id = ANY(%(spaces)s)
ORDER BY ts_rank_cd(c.tsv, q.query) DESC, c.id
LIMIT %(limit)s
"""


def reciprocal_rank_fusion(rankings: list[list], k: int = RRF_K) -> list:
    """Order keys by sum(1 / (k + rank)). The score gives an order, not a relevance."""
    scores: dict = {}
    for ranking in rankings:
        for rank, key in enumerate(ranking, 1):
            scores[key] = scores.get(key, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda key: -scores[key])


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
    rerank_score: float | None = None

    @property
    def evidence(self) -> float:
        """What the evidence threshold is compared with."""
        return self.similarity if self.rerank_score is None else self.rerank_score

    def as_dict(self) -> dict:
        data = asdict(self)
        data["chunk_id"] = str(self.chunk_id)
        data["document_id"] = str(self.document_id)
        return data


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{x:.7f}" for x in vector) + "]"


class Retriever:
    def __init__(self, pool: ConnectionPool, embedder, mode: str = "hybrid", reranker=None):
        self._pool = pool
        self._embedder = embedder
        self._mode = mode
        self._reranker = reranker

    def search(
        self, query: str, allowed_space_ids: list[UUID], limit: int = 5, mode: str | None = None
    ) -> list[Passage]:
        # An empty list of spaces means "nothing", never "everything".
        if not allowed_space_ids:
            return []
        mode = mode or self._mode
        if mode == "rerank" and self._reranker is None:
            raise ValueError("the reranker is not enabled")
        params = {
            "embedding": vector_literal(self._embedder.embed([query])[0]),
            "text": with_code_tokens(query),
            "spaces": list(allowed_space_ids),
            "limit": limit if mode == "vector" else CANDIDATES,
        }
        with self._pool.connection() as conn, conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")
            # pgvector filters after the index scan; this keeps scanning until enough rows.
            conn.execute("SET LOCAL hnsw.iterative_scan = strict_order")
            vector = self._fetch(conn, VECTOR_SQL, params)
            text = [] if mode == "vector" else self._fetch(conn, TEXT_SQL, params)
        if mode == "vector":
            return vector
        by_id = {p.chunk_id: p for p in [*text, *vector]}
        order = reciprocal_rank_fusion([[p.chunk_id for p in vector], [p.chunk_id for p in text]])
        fused = [by_id[key] for key in order]
        if mode == "hybrid":
            return fused[:limit]
        scores = self._reranker.scores(query, [p.content for p in fused[:CANDIDATES]])
        ranked = sorted(zip(fused, scores, strict=False), key=lambda pair: -pair[1])
        return [replace(p, rerank_score=score) for p, score in ranked[:limit]]

    @staticmethod
    def _fetch(conn, sql: str, params: dict) -> list[Passage]:
        with conn.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(sql, params).fetchall()
        return [
            Passage(chunk_id=row.pop("id"), similarity=float(row.pop("similarity")), **row)
            for row in rows
        ]
