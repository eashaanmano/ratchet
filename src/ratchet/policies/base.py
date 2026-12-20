"""Policy rule protocol and shared helpers."""

from __future__ import annotations

import re
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from ratchet.adapters import TurnResponse
from ratchet.cases import Case


class Violation(BaseModel):
    policy_id: str
    message: str
    evidence: str = ""


class Rule(Protocol):
    id: str

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]: ...


class RuleOptions(BaseModel):
    """Base for each rule type's options; unknown options are errors."""

    model_config = ConfigDict(extra="forbid")


def normalise_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def applies(case: Case, when_tag: str | None) -> bool:
    return when_tag is None or when_tag in case.tags


def tools_called(turns: list[TurnResponse]) -> set[str]:
    return {call.name for turn in turns for call in turn.tool_calls}
