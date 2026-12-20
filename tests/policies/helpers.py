from typing import Any

from ratchet.adapters import ToolCall, TurnResponse
from ratchet.cases import Case


def case(tags: list[str] | None = None, **kw: Any) -> Case:
    return Case.model_validate(
        {"id": "c", "tags": tags or [], "messages": [{"role": "user", "content": "hi"}], **kw}
    )


def turn(reply: str, *tools: str) -> TurnResponse:
    return TurnResponse(reply=reply, tool_calls=[ToolCall(name=t) for t in tools])
