"""Worker loop: claim a job, parse, chunk, embed through `ai`, store."""

import json
import logging
import time
from pathlib import Path

import httpx
import psycopg

from worker_service import jobs
from worker_service.chunking import chunk_blocks
from worker_service.config import Settings
from worker_service.parsing import UserError, parse

log = logging.getLogger("worker")
BATCH = 16
HEARTBEAT_FILE = Path("/tmp/worker-alive")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        return json.dumps(entry, ensure_ascii=False)


def embed(settings: Settings, texts: list[str], on_batch) -> tuple[str, list[list[float]]]:
    model, vectors = settings.embedding_model, []
    for start in range(0, len(texts), BATCH):
        response = httpx.post(
            f"{settings.ai_url}/internal/embed",
            headers={"Authorization": f"Bearer {settings.internal_token}"},
            json={"texts": texts[start : start + BATCH]},
            timeout=300,
        )
        response.raise_for_status()
        model = response.json()["model"]
        vectors += response.json()["embeddings"]
        on_batch()
    return model, vectors


def process(conn, settings: Settings, job: jobs.Job, count, parser=parse, embedder=embed) -> None:
    try:
        path = Path(settings.storage_dir) / job.storage_key
        blocks = parser(path, job.mime_type, job.title, settings.parse_timeout_seconds)
        jobs.heartbeat(conn, job)
        chunks = chunk_blocks(blocks, count)
        texts = [f"{c.heading_path}\n{c.content}" for c in chunks]
        model, vectors = embedder(settings, texts, lambda: jobs.heartbeat(conn, job))
        jobs.complete(conn, job, chunks, vectors, model)
        log.info(f"job {job.id} done: {len(chunks)} chunks")
    except Exception as error:
        message = str(error) if isinstance(error, UserError) else jobs.FAILURE_MESSAGE
        log.warning(f"job {job.id} attempt {job.attempts} failed: {type(error).__name__}")
        jobs.fail(conn, job, type(error).__name__, message, settings.max_attempts)


def token_counter(model_name: str):
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_pretrained(model_name)
    return lambda text: len(tokenizer.encode(text).ids)


def main() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("docling").setLevel(logging.WARNING)
    settings = Settings()
    count = token_counter(settings.embedding_model)
    while True:
        try:
            with psycopg.connect(settings.database_url, autocommit=True) as conn:
                while True:
                    HEARTBEAT_FILE.touch()
                    jobs.recover_expired(conn, settings.max_attempts)
                    job = jobs.claim(conn)
                    if job:
                        process(conn, settings, job, count)
                    else:
                        time.sleep(settings.poll_seconds)
        except psycopg.OperationalError:
            log.warning("database unavailable, retrying")
            time.sleep(5)


if __name__ == "__main__":
    main()
