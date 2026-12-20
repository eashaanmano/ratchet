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

# "$1,299.00" -> 1299.00. Commas are thousands separators; the decimal point is ".".
MONEY = re.compile(r"[$€£]\s?(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


class FactOptions(RuleOptions):
    source: str


def _leaves(data: Any, path: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], str]]:
    if isinstance(data, dict):
        return [leaf for k, v in data.items() for leaf in _leaves(v, (*path, str(k)))]
    if isinstance(data, list):
        return [leaf for v in data for leaf in _leaves(v, path)]
    return [(path, str(data))] if path else []


def _named_facts(data: Any) -> dict[str, str]:
    """Name each fact by its key, or by its parent's key when the key is shared.

    ``{Pro: {price: "$12"}, Team: {price: "$30"}}`` gives ``{"Pro": ..., "Team": ...}``.
    """
    leaves = _leaves(data)
    counts: dict[str, int] = {}
    for path, _ in leaves:
        counts[path[-1]] = counts.get(path[-1], 0) + 1
    named: dict[str, str] = {}
    for path, value in leaves:
        name = path[-1] if counts[path[-1]] == 1 or len(path) == 1 else path[-2]
        named[name] = value
    return named


def _amounts(text: str) -> set[Decimal]:
    return {Decimal(m.group(1).replace(",", "")) for m in MONEY.finditer(text)}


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
        flat = _named_facts(yaml.safe_load(path.read_text(encoding="utf-8")))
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
