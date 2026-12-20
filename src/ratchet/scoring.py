"""Turning an assistant's turns into a pass/fail result for one case."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from ratchet.adapters import TurnResponse
from ratchet.cases import Case
from ratchet.policies import Rule, Violation
from ratchet.policies.base import normalise_space, tools_called


class CaseResult(BaseModel):
    case_id: str
    status: Literal["pass", "fail", "error", "skipped"]
    failures: list[str] = []
    violations: list[Violation] = []
    turns: list[TurnResponse] = []
    error: str | None = None
    cached: bool = False


def score_case(case: Case, turns: list[TurnResponse], rules: list[Rule]) -> CaseResult:
    """Check the case's expectations and every policy rule against the turns."""
    replies = normalise_space(" ".join(t.reply for t in turns)).lower()
    called = tools_called(turns)
    failures = [
        f"missing fact: {fact!r}"
        for fact in case.expect.facts
        if normalise_space(fact).lower() not in replies
    ]
    failures += [f"tool not called: {tool!r}" for tool in case.expect.tools if tool not in called]
    failures += [
        f"forbidden tool called: {tool!r}" for tool in case.expect.forbidden_tools if tool in called
    ]
    violations = [v for rule in rules for v in rule.check(case, turns)]
    status: Literal["pass", "fail"] = "pass" if not failures and not violations else "fail"
    return CaseResult(
        case_id=case.id, status=status, failures=failures, violations=violations, turns=turns
    )
