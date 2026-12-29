"""LLM clients: any OpenAI-compatible endpoint, or a deterministic fake."""

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass


@dataclass
class Usage:
    tokens_in: int = 0
    tokens_out: int = 0


class FakeLLM:
    """Quotes the start of the first passage and cites it. No network, no key."""

    name = "fake"

    async def stream(self, system: str, user: str, usage: Usage) -> AsyncIterator[str]:
        match = re.search(r'<passage n="(\d+)"[^>]*>\n(.*?)\n</passage>', user, re.S)
        if match:
            sentence = match.group(2).strip().split("\n")[0][:300]
            answer = f"(réponse simulée) {sentence} [{match.group(1)}]"
        else:
            answer = "(réponse simulée) Aucun passage fourni."
        usage.tokens_in += len((system + user).split())
        usage.tokens_out += len(answer.split())
        for token in re.findall(r"\S+\s*", answer):
            yield token


class OpenAILLM:
    def __init__(self, base_url: str | None, api_key: str, model: str, max_output_tokens: int):
        from openai import AsyncOpenAI

        self.name = model
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=60, max_retries=1)
        self._max_output_tokens = max_output_tokens

    async def stream(self, system: str, user: str, usage: Usage) -> AsyncIterator[str]:
        response = await self._client.chat.completions.create(
            model=self.name,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=self._max_output_tokens,
            temperature=0,
            stream=True,
            stream_options={"include_usage": True},
        )
        # Cancelling the request closes the HTTP response, which cancels the call.
        async with response:
            async for chunk in response:
                if chunk.usage:
                    usage.tokens_in += chunk.usage.prompt_tokens
                    usage.tokens_out += chunk.usage.completion_tokens
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content


def build_llm(settings):
    if settings.llm_fake:
        return FakeLLM()
    if not settings.llm_api_key or not settings.llm_model:
        raise RuntimeError("LLM_API_KEY and LLM_MODEL are required when LLM_FAKE=false")
    return OpenAILLM(
        settings.llm_base_url,
        settings.llm_api_key,
        settings.llm_model,
        settings.llm_max_output_tokens,
    )
