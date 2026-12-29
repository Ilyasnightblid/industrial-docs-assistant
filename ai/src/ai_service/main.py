"""Internal HTTP API. Only other services of the stack can reach it."""

import json
import logging
import secrets
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ai_service.chat import ChatRequest, chat_events
from ai_service.config import Settings
from ai_service.db import open_pool
from ai_service.llm import build_llm
from ai_service.search import Retriever


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        if request_id := getattr(record, "request_id", None):
            entry["request_id"] = request_id
        return json.dumps(entry, ensure_ascii=False)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from ai_service.embeddings import BgeEmbedder

    configure_logging()
    settings = Settings()
    pool = open_pool(settings.database_url)
    app.state.settings = settings
    app.state.embedder = BgeEmbedder(settings.embedding_model)
    app.state.retriever = Retriever(pool, app.state.embedder)
    app.state.llm = build_llm(settings)
    yield
    pool.close()


def require_token(request: Request, authorization: str = Header(default="")) -> None:
    expected = f"Bearer {request.app.state.settings.internal_token}"
    if not secrets.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="invalid service token")


class EmbedRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=64)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    limit: int = Field(default=5, ge=1, le=10)
    allowed_space_ids: list[UUID]


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/internal/embed", dependencies=[Depends(require_token)])
def embed(body: EmbedRequest, request: Request) -> dict:
    embedder = request.app.state.embedder
    return {"model": embedder.model_name, "embeddings": embedder.embed(body.texts)}


@app.post("/internal/search", dependencies=[Depends(require_token)])
def search(body: SearchRequest, request: Request) -> dict:
    passages = request.app.state.retriever.search(body.query, body.allowed_space_ids, body.limit)
    return {"passages": [p.as_dict() for p in passages]}


@app.post("/internal/chat", dependencies=[Depends(require_token)])
def chat(body: ChatRequest, request: Request) -> StreamingResponse:
    state = request.app.state
    return StreamingResponse(
        chat_events(body, state.retriever, state.llm, state.settings),
        media_type="text/event-stream",
    )
