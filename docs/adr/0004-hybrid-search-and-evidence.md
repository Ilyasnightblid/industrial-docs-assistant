# 0004 Hybrid search and evidence check

Context: vector search misses exact references such as equipment codes.

Decision: vector and full-text results merged by Reciprocal Rank Fusion. The refusal threshold is
applied to the cosine similarity, never to the RRF score. The reranker stays off by default.

Consequence: an RRF score gives an order only; the threshold comes from the calibration questions,
kept apart from the gold set.
