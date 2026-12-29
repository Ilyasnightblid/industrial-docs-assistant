"""Runs the agent graph and turns its events into server-sent events."""

import logging
from collections.abc import AsyncIterator
from uuid import UUID

from pydantic import BaseModel, Field

from ai_service import sse
from ai_service.llm import Usage

log = logging.getLogger("chat")


class Turn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    history: list[Turn] = Field(default_factory=list, max_length=6)
    allowed_space_ids: list[UUID]
    request_id: str


async def chat_events(body: ChatRequest, graph) -> AsyncIterator[str]:
    extra = {"request_id": body.request_id}
    usage = Usage()
    state = {
        "question": body.question,
        "history": [t.model_dump() for t in body.history],
        "spaces": body.allowed_space_ids,
        "usage": usage,
    }
    try:
        # A client that disconnects cancels this generator, and with it the LLM call.
        async for name, data in graph.astream(state, stream_mode="custom"):
            yield sse.event(name, data)
        yield sse.event("done", {"tokens_in": usage.tokens_in, "tokens_out": usage.tokens_out})
        log.info("answered", extra=extra)
    except Exception as error:
        # Never log the question or document text.
        log.error(f"chat failed: {type(error).__name__}", extra=extra)
        yield sse.event(
            "error", {"code": "generation_failed", "message": "La génération a échoué."}
        )
