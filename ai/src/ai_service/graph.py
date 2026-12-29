"""The agent: analyse, search and/or call tools, check the evidence, generate, verify.

    analyse -> documents (search -> grade -> rewrite once -> search) \\
            -> equipment (read-only tools)                            -> generate -> verify
            -> refuse
"""

import asyncio
import json
import logging
from datetime import date
from typing import Any, Protocol, TypedDict
from uuid import UUID

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ValidationError

from ai_service.llm import Usage
from ai_service.prompts import (
    ANALYSE,
    REFUSAL,
    REWRITE,
    SYSTEM,
    citations_valid,
    passage_block,
    user_message,
)

log = logging.getLogger("graph")

# Maintenance data belongs to this space (V3__seed_spaces.sql).
MAINTENANCE_SPACE = UUID("00000000-0000-0000-0000-000000000001")


class Analysis(BaseModel):
    standalone_question: str
    needs_documents: bool = True
    needs_equipment: bool = False
    equipment_code: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    out_of_scope: bool = False


class EquipmentTools(Protocol):
    async def lookup(
        self, code: str, date_from: date | None, date_to: date | None
    ) -> dict[str, Any]: ...


class State(TypedDict, total=False):
    question: str
    history: list[dict]
    spaces: list[UUID]
    usage: Usage
    analysis: Analysis
    query: str
    rewrites: int
    passages: list
    equipment: dict | None
    answer: str
    sent: int


def parse_analysis(raw: str, question: str) -> Analysis:
    """Invalid output must not block the user: fall back to a plain document search."""
    try:
        start, end = raw.index("{"), raw.rindex("}") + 1
        return Analysis.model_validate(json.loads(raw[start:end]))
    except (ValueError, ValidationError):
        return Analysis(standalone_question=question)


def equipment_excerpt(result: dict) -> str:
    return json.dumps(result, ensure_ascii=False)


def build_graph(retriever, llm, tools: EquipmentTools | None, settings):
    async def analyse(state: State) -> State:
        history = "\n".join(f"{t['role']}: {t['content']}" for t in state.get("history", []))
        prompt = f"Historique :\n{history}\n\nQuestion : {state['question']}"
        raw = await llm.complete(ANALYSE, prompt, state["usage"])
        analysis = parse_analysis(raw, state["question"])
        return {"analysis": analysis, "query": analysis.standalone_question, "rewrites": 0}

    def route(state: State) -> list[str] | str:
        analysis = state["analysis"]
        if analysis.out_of_scope:
            return "refuse"
        branches = []
        if analysis.needs_documents:
            branches.append("documents")
        may_read = MAINTENANCE_SPACE in [UUID(str(s)) for s in state["spaces"]]
        wanted = analysis.needs_equipment and analysis.equipment_code
        if wanted and tools is not None and may_read:
            branches.append("equipment")
        return branches or "refuse"

    # --- documents branch: its own small graph, so the rewrite loop joins cleanly ---
    async def search(state: State) -> State:
        get_stream_writer()(("status", {"step": "search"}))
        passages = await asyncio.to_thread(
            retriever.search, state["query"], state["spaces"], settings.top_k
        )
        return {"passages": passages}

    def grade(state: State) -> str:
        best = max((p.evidence for p in state["passages"]), default=None)
        if best is not None and best >= settings.evidence_threshold:
            return "enough"
        # Nothing to search again when the user can read no space.
        if state["rewrites"] == 0 and state["spaces"]:
            return "rewrite"
        return "give_up"

    async def rewrite(state: State) -> State:
        query = await llm.complete(REWRITE, f"Question : {state['query']}", state["usage"])
        return {"query": query.strip() or state["query"], "rewrites": 1}

    async def give_up(state: State) -> State:
        return {"passages": []}

    documents = StateGraph(State)
    documents.add_node("search", search)
    documents.add_node("rewrite", rewrite)
    documents.add_node("give_up", give_up)
    documents.add_edge(START, "search")
    documents.add_conditional_edges(
        "search", grade, {"enough": END, "rewrite": "rewrite", "give_up": "give_up"}
    )
    documents.add_edge("rewrite", "search")
    documents.add_edge("give_up", END)
    documents_graph = documents.compile()

    async def run_documents(state: State) -> State:
        writer = get_stream_writer()
        result: State = state
        async for mode, chunk in documents_graph.astream(state, stream_mode=["custom", "values"]):
            if mode == "custom":
                writer(chunk)
            else:
                result = chunk
        return {"passages": result.get("passages", [])}

    async def equipment(state: State) -> State:
        get_stream_writer()(("status", {"step": "tools"}))
        analysis = state["analysis"]
        try:
            result = await tools.lookup(
                analysis.equipment_code, analysis.date_from, analysis.date_to
            )
        except Exception as error:
            log.warning(f"equipment tool failed: {type(error).__name__}")
            return {"equipment": None}
        return {"equipment": result}

    async def generate(state: State) -> State:
        passages = state.get("passages") or []
        result = state.get("equipment")
        if not passages and result is None:
            return {"answer": "", "sent": 0}
        writer = get_stream_writer()
        writer(("status", {"step": "writing"}))
        blocks = [
            passage_block(n, p.title, p.page_start, p.content) for n, p in enumerate(passages, 1)
        ]
        if result is not None:
            number = len(blocks) + 1
            blocks.append(
                f'<passage n="{number}" titre="Données de maintenance">\n'
                f"{equipment_excerpt(result)}\n</passage>"
            )
        analysis = state["analysis"]
        if analysis.needs_documents and not passages:
            blocks.append("Aucun document pertinent n'a été trouvé : précise-le dans ta réponse.")
        if analysis.needs_equipment and result is None:
            blocks.append(
                "Les données de maintenance sont indisponibles : précise-le dans ta réponse."
            )
        answer = ""
        message = user_message(analysis.standalone_question, blocks)
        async for token in llm.stream(SYSTEM, message, state["usage"]):
            answer += token
            writer(("token", {"text": token}))
        return {"answer": answer, "sent": len(passages) + (result is not None)}

    async def verify(state: State) -> State:
        writer = get_stream_writer()
        if not citations_valid(state["answer"], state["sent"]):
            writer(("retract", {"text": REFUSAL}))
            return {}
        sources = [
            {
                "n": n,
                "kind": "DOCUMENT",
                "document_id": str(p.document_id),
                "title": p.title,
                "page": p.page_start,
                "excerpt": p.content[:400],
            }
            for n, p in enumerate(state.get("passages") or [], 1)
        ]
        if state.get("equipment") is not None:
            sources.append(
                {
                    "n": len(sources) + 1,
                    "kind": "EQUIPMENT",
                    "document_id": None,
                    "title": f"Données de maintenance {state['analysis'].equipment_code}",
                    "page": None,
                    "excerpt": equipment_excerpt(state["equipment"])[:2000],
                }
            )
        writer(("sources", sources))
        return {}

    async def refuse(state: State) -> State:
        get_stream_writer()(("retract", {"text": REFUSAL}))
        return {}

    graph = StateGraph(State)
    graph.add_node("analyse", analyse)
    graph.add_node("documents", run_documents)
    graph.add_node("equipment", equipment)
    graph.add_node("generate", generate)
    graph.add_node("verify", verify)
    graph.add_node("refuse", refuse)
    graph.add_edge(START, "analyse")
    graph.add_conditional_edges("analyse", route, ["documents", "equipment", "refuse"])
    # Both branches run in the same step, so generate runs once after whichever were chosen.
    graph.add_edge("documents", "generate")
    graph.add_edge("equipment", "generate")
    graph.add_edge("generate", "verify")
    graph.add_edge("verify", END)
    graph.add_edge("refuse", END)
    return graph.compile()
