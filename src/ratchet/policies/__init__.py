"""Policy rules: deterministic checks over an assistant's replies and tool calls."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ratchet.config import ConfigError, PolicyConfig
from ratchet.policies.base import Rule, RuleOptions, Violation
from ratchet.policies.custom import PythonOptions, PythonRule
from ratchet.policies.facts import FactMatch, FactOptions
from ratchet.policies.pii import PiiLeak, PiiOptions
from ratchet.policies.text_rules import (
    ForbiddenPhrases,
    ForbiddenToolCall,
    MustAnswer,
    NoOptions,
    PhraseOptions,
    RequiredPhrases,
    RequiredToolCall,
    ToolOptions,
)

RuleFactory = Callable[[str, Any, Path], Rule]

# type name -> (options model, factory(policy_id, options, root))
REGISTRY: dict[str, tuple[type[RuleOptions], RuleFactory]] = {
    "forbidden_phrases": (PhraseOptions, lambda i, o, r: ForbiddenPhrases(i, o)),
    "required_phrases": (PhraseOptions, lambda i, o, r: RequiredPhrases(i, o)),
    "required_tool_call": (ToolOptions, lambda i, o, r: RequiredToolCall(i, o)),
    "forbidden_tool_call": (ToolOptions, lambda i, o, r: ForbiddenToolCall(i, o)),
    "must_answer": (NoOptions, lambda i, o, r: MustAnswer(i, o)),
    "pii_leak": (PiiOptions, lambda i, o, r: PiiLeak(i, o)),
    "fact_match": (FactOptions, lambda i, o, r: FactMatch(i, o, r)),
    "python": (PythonOptions, lambda i, o, r: PythonRule(i, o, r)),
}


def build_rules(policies: list[PolicyConfig], root: Path) -> list[Rule]:
    """Instantiate the rules ``ratchet.yaml`` declares, validating each rule's options."""
    rules: list[Rule] = []
    for policy in policies:
        entry = REGISTRY.get(policy.type)
        if entry is None:
            known = ", ".join(sorted(REGISTRY))
            raise ConfigError(
                f"policies.{policy.id}.type: unknown rule type {policy.type!r} (known: {known})"
            )
        options_model, factory = entry
        try:
            options = options_model.model_validate(policy.model_extra or {})
        except ValidationError as exc:
            problems = "; ".join(
                f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                for err in exc.errors(include_url=False)
            )
            raise ConfigError(f"policies.{policy.id}: {problems}") from exc
        rules.append(factory(policy.id, options, root))
    return rules


__all__ = ["REGISTRY", "Rule", "Violation", "build_rules"]
