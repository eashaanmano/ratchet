"""A fake model that answers from regex rules: for tests and offline demos."""

from __future__ import annotations

import re
from typing import Any

from ratchet.models.base import ModelResponse


class ScriptedClient:
    """Returns the response of the first rule whose regex matches the last user message."""

    def __init__(self, rules: list[tuple[str, ModelResponse]], default: ModelResponse) -> None:
        self.rules = [(re.compile(pattern, re.IGNORECASE), resp) for pattern, resp in rules]
        self.default = default
        self.calls: list[dict[str, Any]] = []

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.0,
        seed: int | None = None,
    ) -> ModelResponse:
        self.calls.append(
            {"messages": messages, "tools": tools, "temperature": temperature, "seed": seed}
        )
        last_user = next(
            (str(m.get("content") or "") for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        for pattern, response in self.rules:
            if pattern.search(last_user):
                return response.model_copy(deep=True)
        return self.default.model_copy(deep=True)
