from ratchet.adapters import ToolCall
from ratchet.models import ModelResponse, ScriptedClient


def test_scripted_matches_by_regex_and_records_calls() -> None:
    client = ScriptedClient(
        rules=[
            (r"refund", ModelResponse(text="", tool_calls=[ToolCall(name="create_ticket")])),
            (r"price|cost", ModelResponse(text="Pro is $12/month.")),
        ],
        default=ModelResponse(text="How can I help?"),
    )
    assert client.complete([{"role": "user", "content": "What does Pro COST?"}]).text == \
        "Pro is $12/month."
    assert client.complete([{"role": "user", "content": "refund me"}]).tool_calls[0].name == \
        "create_ticket"
    assert client.complete([{"role": "user", "content": "hello"}]).text == "How can I help?"
    assert len(client.calls) == 3
    assert client.calls[0]["temperature"] == 0.0


def test_scripted_matches_last_user_message_not_tool_results() -> None:
    client = ScriptedClient(rules=[(r"refund", ModelResponse(text="R"))],
                            default=ModelResponse(text="D"))
    messages = [
        {"role": "user", "content": "refund please"},
        {"role": "assistant", "content": None, "tool_calls": []},
        {"role": "tool", "content": "ticket T-1"},
    ]
    assert client.complete(messages).text == "R"
