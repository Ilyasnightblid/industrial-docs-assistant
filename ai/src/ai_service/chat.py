"""Question to answer: search, generate, verify the citations."""

import asyncio
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from pydantic import BaseModel, Field

from ai_service import sse
from ai_service.llm import Usage
from ai_service.prompts import REFUSAL, SYSTEM, citations_valid, passage_block, user_message

log = logging.getLogger("chat")


class Turn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    history: list[Turn] = Field(default_factory=list, max_length=6)
    allowed_space_ids: list[UUID]
    request_id: str


async def chat_events(body: ChatRequest, retriever, llm, settings) -> AsyncIterator[str]:
    extra = {"request_id": body.request_id}
    usage = Usage()
    try:
        yield sse.event("status", {"step": "search"})
        passages = await asyncio.to_thread(
            retriever.search, body.question, body.allowed_space_ids, settings.top_k
        )
        if not passages:
            yield sse.event("retract", {"text": REFUSAL})
        else:
            yield sse.event("status", {"step": "writing"})
            blocks = [
                passage_block(n, p.title, p.page_start, p.content)
                for n, p in enumerate(passages, 1)
            ]
            answer = ""
            async for token in llm.stream(SYSTEM, user_message(body.question, blocks), usage):
                answer += token
                yield sse.event("token", {"text": token})
            if citations_valid(answer, len(passages)):
                yield sse.event(
                    "sources",
                    [
                        {
                            "n": n,
                            "kind": "DOCUMENT",
                            "document_id": str(p.document_id),
                            "title": p.title,
                            "page": p.page_start,
                            "excerpt": p.content[:400],
                        }
                        for n, p in enumerate(passages, 1)
                    ],
                )
            else:
                yield sse.event("retract", {"text": REFUSAL})
        yield sse.event("done", {"tokens_in": usage.tokens_in, "tokens_out": usage.tokens_out})
        log.info("answered", extra=extra)
    except Exception as error:
        # Never log the question or document text.
        log.error(f"chat failed: {type(error).__name__}", extra=extra)
        yield sse.event(
            "error", {"code": "generation_failed", "message": "La génération a échoué."}
        )
