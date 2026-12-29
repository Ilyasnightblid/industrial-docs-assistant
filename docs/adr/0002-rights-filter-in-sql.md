# 0002 Access rights are part of the search query

Context: a user must never receive passages of a space they cannot read.

Decision: hand-written SQL, `space_id = ANY(allowed)` in both searches; `api` computes the list
from the database on every request. Each chunk carries its `space_id`. No LangChain vector store.

Consequence: the filter is visible and tested. pgvector filters after the index scan, so
`hnsw.iterative_scan = strict_order` keeps results complete.
