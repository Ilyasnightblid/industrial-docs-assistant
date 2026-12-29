from ai_service.answers import judge, read_events
from ai_service.prompts import REFUSAL


def test_refusal_and_tool_result_are_read_from_the_stream():
    events = read_events(
        'event: sources\ndata: [{"kind": "EQUIPMENT", "excerpt": "{\\"breakdown_count\\": 3}"}]'
        "\n\nevent: done\ndata: {}\n\n"
    )
    question = {"id": "g", "type": "equipment", "check": {"breakdown_count": 3}}
    assert judge(question, events) == {
        "id": "g",
        "type": "equipment",
        "refused": False,
        "tool_ok": True,
    }
    refusal = {"retract": {"text": REFUSAL}}
    assert judge({"id": "o", "type": "out_of_scope"}, refusal)["refused"]
    assert not judge(question, refusal)["tool_ok"]
