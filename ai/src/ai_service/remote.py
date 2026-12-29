import os

import httpx


def remote_search(
    settings, query: str, space_ids: list[str], limit: int, mode: str | None = None
) -> list[dict]:
    response = httpx.post(
        f"{os.environ.get('AI_URL', 'http://localhost:8000')}/internal/search",
        headers={"Authorization": f"Bearer {settings.internal_token}"},
        json={"query": query, "limit": limit, "allowed_space_ids": space_ids, "mode": mode},
        timeout=600,
    )
    response.raise_for_status()
    return response.json()["passages"]
