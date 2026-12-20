"""``fact_match``: prices and terms in replies must match the team's facts file."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

from ratchet.adapters import TurnResponse
from ratchet.cases import Case
from ratchet.config import ConfigError
from ratchet.policies.base import RuleOptions, Violation

MONEY = re.compile(r"[$€£]\s?(\d+(?:[.,]\d{1,2})?)")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


class FactOptions(RuleOptions):
    source: str


def _flatten(data: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, dict | list):
                out.update(_flatten(value))
            else:
                out[str(key)] = str(value)
    return out


def _amounts(text: str) -> set[Decimal]:
    return {Decimal(m.group(1).replace(",", ".")) for m in MONEY.finditer(text)}


@dataclass
class FactMatch:
    id: str
    options: FactOptions
    root: Path
    _facts: dict[str, Decimal] = field(init=False)

    def __post_init__(self) -> None:
        path = self.root / self.options.source
        if not path.is_file():
            raise ConfigError(f"policies.{self.id}.source: {self.options.source} not found")
        flat = _flatten(yaml.safe_load(path.read_text(encoding="utf-8")))
        self._facts = {}
        for name, value in flat.items():
            amounts = _amounts(value)
            if amounts:
                self._facts[name] = min(amounts)

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]:
        violations: list[Violation] = []
        for turn in turns:
            for sentence in SENTENCE.split(turn.reply):
                amounts = _amounts(sentence)
                if not amounts:
                    continue
                for name, expected in self._facts.items():
                    named = re.search(rf"\b{re.escape(name)}\b", sentence, re.IGNORECASE)
                    if named and expected not in amounts:
                        violations.append(Violation(
                            policy_id=self.id,
                            message=f"wrong amount for {name}: expected {expected}",
                            evidence=sentence.strip()[:200],
                        ))
        return violations
