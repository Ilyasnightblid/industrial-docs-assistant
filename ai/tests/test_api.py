from uuid import uuid4

from fastapi.testclient import TestClient

from ai_service.config import Settings
from ai_service.llm import FakeLLM
from ai_service.main import app
from ai_service.search import Passage, Retriever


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


class FixedRetriever:
    def __init__(self, passages):
        self.passages = passages

    def search(self, query, allowed_space_ids, limit):
        return self.passages if allowed_space_ids else []


def events(passages, llm, spaces):
    app.state.settings = Settings(internal_token="t")
    app.state.retriever = FixedRetriever(passages)
    app.state.llm = llm
    response = TestClient(app).post(
        "/internal/chat",
        headers={"Authorization": "Bearer t"},
        json={"question": "Couple ?", "allowed_space_ids": spaces, "request_id": "r"},
    )
    return [line[7:] for line in response.text.splitlines() if line.startswith("event: ")]


def passage():
    return Passage(uuid4(), uuid4(), "Manuel", "m.pdf", "Manuel > Couples", 2, 2, "40 Nm.", 0.9)


class UncitedLLM:
    async def stream(self, system, user, usage):
        yield "Sans citation."


def test_cited_answer_is_followed_by_its_sources():
    names = events([passage()], FakeLLM(), [str(uuid4())])
    assert names[-2:] == ["sources", "done"] and "token" in names


def test_answer_without_citation_is_retracted():
    names = events([passage()], UncitedLLM(), [str(uuid4())])
    assert names[-2:] == ["retract", "done"] and "sources" not in names


def test_chat_without_allowed_space_refuses():
    assert events([passage()], FakeLLM(), []) == ["status", "retract", "done"]
