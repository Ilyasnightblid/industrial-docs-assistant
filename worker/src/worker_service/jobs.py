"""Job queue in PostgreSQL: claim with SKIP LOCKED, retry with backoff, recover old locks."""

from dataclasses import dataclass
from uuid import UUID

import psycopg

from worker_service.chunking import Chunk
from worker_service.text import with_code_tokens

LOCK_TIMEOUT = "10 minutes"
FAILURE_MESSAGE = "Le traitement du document a échoué. Réessayez ou contactez un administrateur."


@dataclass(frozen=True)
class Job:
    id: UUID
    document_id: UUID
    attempts: int
    space_id: UUID
    title: str
    storage_key: str
    mime_type: str


def recover_expired(conn: psycopg.Connection, max_attempts: int) -> None:
    """A RUNNING job with an old lock belonged to a worker that died."""
    with conn.transaction():
        failed = conn.execute(
            "UPDATE app.ingestion_job SET status = 'FAILED', locked_at = NULL "
            "WHERE status = 'RUNNING' AND locked_at < now() - %s::interval AND attempts >= %s "
            "RETURNING document_id",
            (LOCK_TIMEOUT, max_attempts),
        ).fetchall()
        for (document_id,) in failed:
            conn.execute(
                "UPDATE app.document SET status = 'FAILED', error_message = %s WHERE id = %s",
                (FAILURE_MESSAGE, document_id),
            )
        conn.execute(
            "UPDATE app.ingestion_job SET status = 'PENDING', locked_at = NULL "
            "WHERE status = 'RUNNING' AND locked_at < now() - %s::interval",
            (LOCK_TIMEOUT,),
        )


def claim(conn: psycopg.Connection) -> Job | None:
    """Claim one job and commit before processing it."""
    with conn.transaction():
        row = conn.execute(
            "SELECT j.id, j.document_id, j.attempts + 1, d.space_id, d.title, d.storage_key, "
            "d.mime_type FROM app.ingestion_job j JOIN app.document d ON d.id = j.document_id "
            "WHERE j.status = 'PENDING' AND j.run_after <= now() "
            "ORDER BY j.created_at FOR UPDATE OF j SKIP LOCKED LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        job = Job(*row)
        conn.execute(
            "UPDATE app.ingestion_job SET status = 'RUNNING', attempts = %s, locked_at = now() "
            "WHERE id = %s",
            (job.attempts, job.id),
        )
        conn.execute(
            "UPDATE app.document SET status = 'PROCESSING', error_message = NULL WHERE id = %s",
            (job.document_id,),
        )
    return job


def heartbeat(conn: psycopg.Connection, job: Job) -> None:
    with conn.transaction():
        conn.execute("UPDATE app.ingestion_job SET locked_at = now() WHERE id = %s", (job.id,))


def complete(
    conn: psycopg.Connection,
    job: Job,
    chunks: list[Chunk],
    embeddings: list[list[float]],
    model: str,
) -> None:
    """Replace the chunks and mark everything done, in one transaction (idempotent)."""
    with conn.transaction():
        conn.execute("DELETE FROM rag.chunk WHERE document_id = %s", (job.document_id,))
        for ordinal, (chunk, vector) in enumerate(zip(chunks, embeddings, strict=True)):
            text = f"{chunk.heading_path}\n{chunk.content}"
            conn.execute(
                "INSERT INTO rag.chunk (document_id, space_id, ordinal, heading_path, "
                "page_start, page_end, content, search_text, token_count, embedding, "
                "embedding_model) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector,%s)",
                (
                    job.document_id,
                    job.space_id,
                    ordinal,
                    chunk.heading_path,
                    chunk.page_start,
                    chunk.page_end,
                    chunk.content,
                    with_code_tokens(text),
                    chunk.token_count,
                    "[" + ",".join(f"{x:.7f}" for x in vector) + "]",
                    model,
                ),
            )
        conn.execute("UPDATE app.document SET status = 'READY' WHERE id = %s", (job.document_id,))
        conn.execute(
            "UPDATE app.ingestion_job SET status = 'DONE', locked_at = NULL, last_error = NULL "
            "WHERE id = %s",
            (job.id,),
        )


def fail(conn: psycopg.Connection, job: Job, error: str, message: str, max_attempts: int) -> None:
    final = job.attempts >= max_attempts
    with conn.transaction():
        conn.execute(
            "UPDATE app.ingestion_job SET status = %s, last_error = %s, locked_at = NULL, "
            "run_after = now() + make_interval(secs => %s) WHERE id = %s",
            ("FAILED" if final else "PENDING", error[:500], 10 * 3 ** (job.attempts - 1), job.id),
        )
        conn.execute(
            "UPDATE app.document SET status = %s, error_message = %s WHERE id = %s",
            ("FAILED" if final else "PENDING", message if final else None, job.document_id),
        )
