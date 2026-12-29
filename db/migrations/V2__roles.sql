-- One role per service, with only the privileges that service needs.
-- Passwords come from Flyway placeholders, never from this file.
CREATE ROLE api_user LOGIN PASSWORD '${api_password}';
CREATE ROLE ai_user LOGIN PASSWORD '${ai_password}';
CREATE ROLE worker_user LOGIN PASSWORD '${worker_password}';
CREATE ROLE mcp_user LOGIN PASSWORD '${mcp_password}';

GRANT USAGE ON SCHEMA app TO api_user, ai_user, worker_user;
GRANT USAGE ON SCHEMA rag TO ai_user, worker_user;
GRANT USAGE ON SCHEMA maint TO mcp_user;

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO api_user;

GRANT SELECT ON app.document TO ai_user;
GRANT SELECT ON rag.chunk TO ai_user;

GRANT SELECT, UPDATE ON app.document, app.ingestion_job TO worker_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON rag.chunk TO worker_user;

GRANT SELECT ON ALL TABLES IN SCHEMA maint TO mcp_user;
