from fastapi.testclient import TestClient

from ai_service.config import Settings
from ai_service.main import app
from ai_service.search import Retriever


class CountingEmbedder:
    model_name = "test"
    calls = 0

    def embed(self, texts):
        self.calls += 1
        return [[0.0] * 1024 for _ in texts]


def client(embedder):
    # No lifespan: neither the model nor a database is loaded.
    app.state.settings = Settings(internal_token="t")
    app.state.embedder = embedder
    app.state.retriever = Retriever(pool=None, embedder=embedder)
    return TestClient(app)


def test_internal_endpoints_need_the_service_token():
    response = client(CountingEmbedder()).post("/internal/embed", json={"texts": ["a"]})
    assert response.status_code == 401


def test_no_allowed_space_returns_nothing():
    embedder = CountingEmbedder()
    response = client(embedder).post(
        "/internal/search",
        headers={"Authorization": "Bearer t"},
        json={"query": "pompe", "allowed_space_ids": []},
    )
    assert response.json() == {"passages": []}
    assert embedder.calls == 0
