# 0005 Fixed graph, one rewrite, citations checked in code

Context: the agent must be predictable and explainable.

Decision: a fixed LangGraph graph; at most one query rewrite; a plain function checks that every
`[n]` points to a passage that was sent, otherwise the answer is retracted.

Consequence: bounded cost and testable paths. The check proves that a citation exists, not that
the passage supports the sentence.
