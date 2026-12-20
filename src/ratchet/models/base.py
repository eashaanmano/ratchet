"""The model-client interface used by the example assistant and, later, the improver."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel

from ratchet.adapters import ToolCall, Usage


class ModelResponse(BaseModel):
    text: str = ""
    tool_calls: list[ToolCall] = []
    usage: Usage = Usage()


class ModelClient(Protocol):
    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.0,
        seed: int | None = None,
    ) -> ModelResponse: ...
