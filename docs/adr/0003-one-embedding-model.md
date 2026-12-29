# 0003 One copy of the embedding model

Context: BGE-M3 takes about 2.3 GB of RAM per copy.

Decision: only `ai` loads it; `worker` and `mcp` call `ai` over HTTP. PyTorch is the CPU build.

Consequence: less memory and one model to download. Ingestion depends on `ai` being up, and
embedding competes with chat for the same CPU.
