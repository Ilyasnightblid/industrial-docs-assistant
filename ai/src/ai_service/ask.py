"""Ask one question from the command line.

python -m ai_service.ask "Quelle est la procédure ... ?" --space Maintenance
"""

import argparse
import asyncio

from ai_service.config import Settings
from ai_service.llm import Usage, build_llm
from ai_service.prompts import REFUSAL, SYSTEM, citations_valid, passage_block, user_message
from ai_service.remote import remote_search
from ai_service.spaces import SPACE_IDS


async def collect(llm, message: str) -> str:
    return "".join([t async for t in llm.stream(SYSTEM, message, Usage())])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--space", action="append", choices=list(SPACE_IDS), required=True)
    args = parser.parse_args()
    settings = Settings()
    # Ask the running service, so the model is not loaded a second time.
    passages = remote_search(
        settings, args.question, [SPACE_IDS[s] for s in args.space], settings.top_k
    )
    if not passages:
        print(REFUSAL)
        return
    blocks = [
        passage_block(n, p["title"], p["page_start"], p["content"])
        for n, p in enumerate(passages, 1)
    ]
    llm = build_llm(settings)
    answer = asyncio.run(collect(llm, user_message(args.question, blocks)))
    print(answer if citations_valid(answer, len(passages)) else REFUSAL)
    print()
    for n, p in enumerate(passages, 1):
        page = f", page {p['page_start']}" if p["page_start"] else ""
        print(f"[{n}] {p['title']}{page} - {p['heading_path']} ({p['similarity']:.3f})")


if __name__ == "__main__":
    main()
