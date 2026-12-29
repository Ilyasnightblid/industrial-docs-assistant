"""Queue the fictional corpus for ingestion. Safe to run again: duplicates are skipped."""

import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path

import psycopg

from worker_service.config import Settings

MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".md": "text/markdown",
}


def seed(conn: psycopg.Connection, corpus: Path, storage: Path) -> int:
    added = 0
    for entry in json.loads((corpus / "manifest.json").read_text(encoding="utf-8")):
        source = corpus / entry["file"]
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        key = str(uuid.uuid4())
        with conn.transaction():
            row = conn.execute(
                "INSERT INTO app.document (space_id, title, filename, storage_key, mime_type, "
                "sha256) SELECT id, %s, %s, %s, %s, %s FROM app.space WHERE name = %s "
                "ON CONFLICT (space_id, sha256) DO NOTHING RETURNING id",
                (entry["title"], entry["file"], key, MIME[source.suffix], digest, entry["space"]),
            ).fetchone()
            if row:
                shutil.copyfile(source, storage / key)
                conn.execute("INSERT INTO app.ingestion_job (document_id) VALUES (%s)", row)
                added += 1
    return added


def main() -> None:
    if os.environ.get("SEED_DEMO", "false").lower() != "true":
        print("SEED_DEMO is not true: nothing to do")
        return
    settings = Settings()
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        added = seed(conn, Path("/corpus"), Path(settings.storage_dir))
    print(f"{added} fictional documents queued")


if __name__ == "__main__":
    main()
