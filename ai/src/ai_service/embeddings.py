"""The only loaded copy of the embedding model lives in this service."""

import threading
from typing import Protocol


class Embedder(Protocol):
    model_name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class BgeEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._model = SentenceTransformer(model_name, device="cpu")
        self._lock = threading.Lock()  # one encode at a time keeps memory bounded

    def embed(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            vectors = self._model.encode(
                texts, batch_size=8, normalize_embeddings=True, show_progress_bar=False
            )
        return vectors.tolist()
