"""Every path of the agent graph, with a fake retriever, fake tools and scripted LLMs."""

import json
from uuid import uuid4

from fastapi.testclient import TestClient

from ai_service.config import Settings
from ai_service.graph import MAINTENANCE_SPACE, build_graph, parse_analysis
from ai_service.llm import FakeLLM
from ai_service.main import app
from ai_service.prompts import REFUSAL
from ai_service.search import Passage

SPACES = [str(MAINTENANCE_SPACE)]


def passage(similarity=0.9):
    return Passage(
        uuid4(), uuid4(), "Manuel", "m.pdf", "Manuel > Couples", 2, 2, "40 Nm.", similarity
    )


class Retriever:
    """Returns the next scripted result at each search."""

    def __init__(self, *results):
        self.results = list(results)
        self.queries = []

    def search(self, query, allowed_space_ids, limit):
        self.queries.append(query)
        if not allowed_space_ids:
            return []
        return self.results.pop(0) if self.results else []


class Tools:
    def __init__(self, result=None, error=False):
        self.result, self.error, self.calls = result, error, []

    async def lookup(self, code, date_from, date_to):
        self.calls.append((code, str(date_from), str(date_to)))
        if self.error:
            raise ConnectionError
        return self.result or {"found": True, "code": code, "breakdown_count": 3}


class ScriptedLLM(FakeLLM):
    def __init__(self, analysis=None, answer=None):
        self.analysis, self.answer, self.prompts = analysis, answer, []

    async def complete(self, system, user, usage):
        if "standalone_question" in system and self.analysis is not None:
            return self.analysis
        return await super().complete(system, user, usage)

    async def stream(self, system, user, usage):
        self.prompts.append(user)
        if self.answer is not None:
            yield self.answer
            return
        async for token in super().stream(system, user, usage):
            yield token


def run(question, retriever, llm=None, tools=None, spaces=SPACES, threshold=0.5):
    settings = Settings(internal_token="t", evidence_threshold=threshold)
    app.state.settings = settings
    app.state.graph = build_graph(retriever, llm or ScriptedLLM(), tools, settings)
    response = TestClient(app).post(
        "/internal/chat",
        headers={"Authorization": "Bearer t"},
        json={"question": question, "allowed_space_ids": spaces, "request_id": "r"},
    )
    events = []
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n", 1)
        events.append((name[7:], json.loads(data[6:])))
    return events


def names(events):
    return [n for n, _ in events if n != "token"]


def analysis(**fields):
    return json.dumps({"standalone_question": "q", **fields})


def test_document_path():
    events = run("Couple de serrage ?", Retriever([passage()]))
    assert names(events) == ["status", "status", "sources", "done"]
    assert dict(events)["sources"][0]["page"] == 2


def test_weak_evidence_is_rewritten_once_then_accepted():
    retriever = Retriever([passage(0.1)], [passage(0.9)])
    events = run("Couple ?", retriever)
    assert len(retriever.queries) == 2
    assert names(events)[-2:] == ["sources", "done"]


def test_weak_evidence_twice_refuses_and_never_loops_again():
    retriever = Retriever([passage(0.1)], [passage(0.1)], [passage(0.9)])
    events = run("Salaire ?", retriever)
    assert len(retriever.queries) == 2
    assert dict(events)["retract"] == {"text": REFUSAL}
    assert "token" not in dict(events)


def test_out_of_scope_refuses_without_search():
    retriever = Retriever([passage()])
    events = run("Météo ?", retriever, ScriptedLLM(analysis(out_of_scope=True)))
    assert names(events) == ["retract", "done"] and retriever.queries == []


def test_equipment_path_does_not_search_documents():
    retriever, tools = Retriever(), Tools()
    events = run("Combien de pannes sur P-204 en 2026 ?", retriever, tools=tools)
    assert retriever.queries == []
    assert tools.calls == [("P-204", "2026-01-01", "2026-12-31")]
    assert dict(events)["sources"][0]["kind"] == "EQUIPMENT"


def test_both_branches_are_combined():
    retriever, tools = Retriever([passage()]), Tools()
    events = run(
        "P-204 vibre : qu'est-ce qui a déjà été fait, et que dit le manuel ?",
        retriever,
        tools=tools,
    )
    assert [s["kind"] for s in dict(events)["sources"]] == ["DOCUMENT", "EQUIPMENT"]
    assert len(tools.calls) == 1 and len(retriever.queries) == 1


def test_one_empty_branch_still_answers_and_says_what_is_missing():
    llm = ScriptedLLM()
    events = run("P-204 : historique et manuel ?", Retriever(), llm, Tools())
    assert [s["kind"] for s in dict(events)["sources"]] == ["EQUIPMENT"]
    assert "Aucun document pertinent" in llm.prompts[0]


def test_failed_tool_and_no_document_refuses():
    events = run("P-204 : historique et manuel ?", Retriever(), tools=Tools(error=True))
    assert dict(events)["retract"] == {"text": REFUSAL}


def test_unknown_machine_is_a_valid_result():
    tools = Tools(result={"found": False, "code": "Z-999"})
    events = run("Historique de Z-999 ?", Retriever(), tools=tools)
    assert '"found": false' in dict(events)["sources"][0]["excerpt"]


def test_invalid_citation_is_retracted():
    for bad in ("Sans citation.", "Faux numéro [7]."):
        events = run("Couple ?", Retriever([passage()]), ScriptedLLM(answer=bad))
        assert names(events)[-2:] == ["retract", "done"]
        assert "sources" not in dict(events)


def test_no_allowed_space_refuses_without_rewrite():
    retriever = Retriever([passage()])
    events = run("Couple ?", retriever, spaces=[])
    assert dict(events)["retract"] == {"text": REFUSAL} and len(retriever.queries) == 1


def test_invalid_analysis_falls_back_to_document_search():
    for raw in ("pas du JSON", '{"needs_documents": 3}', "{"):
        result = parse_analysis(raw, "brut")
        assert result.standalone_question == "brut" and result.needs_documents


def test_equipment_tools_are_closed_to_other_spaces():
    tools = Tools()
    question = "Combien de pannes sur P-204 en 2026 ?"
    events = run(question, Retriever(), tools=tools, spaces=[str(uuid4())])
    assert tools.calls == []
    assert dict(events)["retract"] == {"text": REFUSAL}
