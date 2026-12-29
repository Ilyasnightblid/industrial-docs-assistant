CREATE EXTENSION IF NOT EXISTS vector;

CREATE SCHEMA app;
CREATE SCHEMA rag;
CREATE SCHEMA maint;

CREATE TABLE app.app_user (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email         text NOT NULL UNIQUE,
    password_hash text NOT NULL,
    role          text NOT NULL CHECK (role IN ('USER', 'ADMIN')),
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.space (
    id   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE
);

CREATE TABLE app.space_member (
    user_id  uuid NOT NULL REFERENCES app.app_user (id) ON DELETE CASCADE,
    space_id uuid NOT NULL REFERENCES app.space (id) ON DELETE CASCADE,
    role     text NOT NULL CHECK (role IN ('READER', 'EDITOR')),
    PRIMARY KEY (user_id, space_id)
);

CREATE TABLE app.document (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    space_id      uuid NOT NULL REFERENCES app.space (id),
    title         text NOT NULL,
    filename      text NOT NULL,
    storage_key   text NOT NULL,
    mime_type     text NOT NULL,
    sha256        text NOT NULL,
    status        text NOT NULL DEFAULT 'PENDING'
                  CHECK (status IN ('PENDING', 'PROCESSING', 'READY', 'FAILED')),
    error_message text,
    uploaded_by   uuid REFERENCES app.app_user (id) ON DELETE SET NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (space_id, sha256)
);

CREATE TABLE app.ingestion_job (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES app.document (id) ON DELETE CASCADE,
    status      text NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING', 'RUNNING', 'DONE', 'FAILED')),
    attempts    int NOT NULL DEFAULT 0,
    last_error  text,
    locked_at   timestamptz,
    -- Earliest time the job may run again; used for retry backoff.
    run_after   timestamptz NOT NULL DEFAULT now(),
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ingestion_job_pending ON app.ingestion_job (status, run_after);

CREATE TABLE app.conversation (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    uuid NOT NULL REFERENCES app.app_user (id) ON DELETE CASCADE,
    title      text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX conversation_user ON app.conversation (user_id, created_at DESC);

CREATE TABLE app.message (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES app.conversation (id) ON DELETE CASCADE,
    role            text NOT NULL CHECK (role IN ('USER', 'ASSISTANT')),
    content         text NOT NULL,
    request_id      text,
    latency_ms      int,
    tokens_in       int,
    tokens_out      int,
    feedback        text CHECK (feedback IN ('UP', 'DOWN')),
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX message_conversation ON app.message (conversation_id, created_at);

CREATE TABLE app.message_source (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id  uuid NOT NULL REFERENCES app.message (id) ON DELETE CASCADE,
    position    int NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('DOCUMENT', 'EQUIPMENT')),
    document_id uuid REFERENCES app.document (id) ON DELETE SET NULL,
    title       text NOT NULL,
    page        int,
    excerpt     text NOT NULL
);
CREATE INDEX message_source_message ON app.message_source (message_id, position);

CREATE TABLE rag.chunk (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id     uuid NOT NULL REFERENCES app.document (id) ON DELETE CASCADE,
    space_id        uuid NOT NULL REFERENCES app.space (id),
    ordinal         int NOT NULL,
    heading_path    text NOT NULL,
    page_start      int,
    page_end        int,
    content         text NOT NULL,
    search_text     text NOT NULL,
    token_count     int NOT NULL,
    embedding       vector(1024) NOT NULL,
    embedding_model text NOT NULL,
    tsv             tsvector GENERATED ALWAYS AS (
        to_tsvector('french'::regconfig, search_text)
        || to_tsvector('simple'::regconfig, search_text)
    ) STORED,
    UNIQUE (document_id, ordinal)
);
CREATE INDEX chunk_embedding ON rag.chunk USING hnsw (embedding vector_cosine_ops);
CREATE INDEX chunk_tsv ON rag.chunk USING gin (tsv);
CREATE INDEX chunk_space ON rag.chunk (space_id);
CREATE INDEX chunk_document ON rag.chunk (document_id);

CREATE TABLE maint.equipment (
    code text PRIMARY KEY,
    name text NOT NULL,
    site text NOT NULL
);

CREATE TABLE maint.intervention (
    id             serial PRIMARY KEY,
    equipment_code text NOT NULL REFERENCES maint.equipment (code),
    date           date NOT NULL,
    type           text NOT NULL CHECK (type IN ('PANNE', 'PREVENTIF', 'CONTROLE')),
    description    text NOT NULL,
    duration_min   int NOT NULL
);
CREATE INDEX intervention_equipment ON maint.intervention (equipment_code, date);
