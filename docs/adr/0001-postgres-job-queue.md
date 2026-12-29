# 0001 Ingestion queue in PostgreSQL

Context: uploads are processed in the background; volume is low.

Decision: table `app.ingestion_job`, claimed with `FOR UPDATE SKIP LOCKED`. No message broker.

Consequence: document and job are written in one transaction, and there is one service less to
run. A lock older than 10 minutes is released. A broker would be needed for much higher volume.
