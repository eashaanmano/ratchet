"""``python``: a team-written checker ``check(case, turns) -> list[Violation | dict]``."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ratchet.adapters import TurnResponse
from ratchet.cases import Case
from ratchet.config import ConfigError
from ratchet.policies.base import RuleOptions, Violation


class PythonOptions(RuleOptions):
    entry: str


@dataclass
class PythonRule:
    id: str
    options: PythonOptions
    root: Path
    _fn: Callable[..., Any] = field(init=False)

    def __post_init__(self) -> None:
        module_name, sep, func = self.options.entry.partition(":")
        if not sep:
            raise ConfigError(f"policies.{self.id}.entry: expected 'module:function'")
        root = str(self.root.resolve())
        if root not in sys.path:
            sys.path.insert(0, root)
        try:
            fn = getattr(importlib.import_module(module_name), func)
        except (ImportError, AttributeError) as exc:
            raise ConfigError(
                f"policies.{self.id}.entry: cannot load {self.options.entry}: {exc}"
            ) from exc
        self._fn = fn

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]:
        try:
            results = self._fn(case, turns) or []
            out: list[Violation] = []
            for item in results:
                if isinstance(item, Violation):
                    out.append(item.model_copy(update={"policy_id": self.id}))
                else:
                    out.append(Violation(policy_id=self.id, **dict(item)))
            return out
        except Exception as exc:  # a broken checker must not silently pass
            message = f"checker crashed: {type(exc).__name__}: {exc}"
            return [Violation(policy_id=self.id, message=message)]
