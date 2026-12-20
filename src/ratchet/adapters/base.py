"""The adapter protocol: how Ratchet talks to a team's assistant (design §8)."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, ValidationError

from ratchet.cases import Message


class AdapterError(Exception):
    """The assistant could not be called, or answered in the wrong shape."""


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any] = {}
    id: str | None = None


class ToolResult(BaseModel):
    name: str
    result: Any = None


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class TurnRequest(BaseModel):
    case_id: str
    messages: list[Message]
    session: dict[str, Any] = {}
    ratchet: dict[str, Any] = {}


class TurnResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reply: str
    tool_calls: list[ToolCall] = []
    tool_results: list[ToolResult] = []
    usage: Usage = Usage()


def parse_response(data: Any) -> TurnResponse:
    """Validate an assistant's answer, raising :class:`AdapterError` naming bad fields."""
    if not isinstance(data, dict):
        raise AdapterError(f"response must be a JSON object, got {type(data).__name__}")
    try:
        return TurnResponse.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
            for err in exc.errors(include_url=False)
        )
        raise AdapterError(f"invalid response: {problems}") from exc


class Adapter(Protocol):
    def start(self) -> None: ...

    def turn(self, req: TurnRequest) -> TurnResponse: ...

    def close(self) -> None: ...
