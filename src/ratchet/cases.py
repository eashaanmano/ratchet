"""Test cases and suite loading."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class CaseError(Exception):
    """A problem with a test case file, formatted as ``<file>: <field>: <problem>``."""


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str


class Expect(BaseModel):
    model_config = ConfigDict(extra="forbid")

    must_answer: bool = False
    facts: list[str] = []
    tools: list[str] = []
    forbidden_tools: list[str] = []


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tags: list[str] = []
    session: dict[str, Any] = {}
    messages: list[Message] = Field(min_length=1)
    expect: Expect = Expect()
    source: Path = Field(default=Path("."), exclude=True)

    @field_validator("messages")
    @classmethod
    def _first_message_is_user(cls, messages: list[Message]) -> list[Message]:
        if messages and messages[0].role != "user":
            raise ValueError("first message must have role 'user'")
        return messages


def _dotted(loc: tuple[int | str, ...]) -> str:
    return ".".join(str(part) for part in loc)


def _parse_file(path: Path) -> list[Case]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise CaseError(f"{path}: invalid YAML: {exc}") from exc
    items = raw if isinstance(raw, list) else [raw]
    cases: list[Case] = []
    for index, item in enumerate(items):
        prefix = f"{path}: " if len(items) == 1 else f"{path}: [{index}]."
        if not isinstance(item, dict):
            raise CaseError(f"{prefix}expected a mapping describing one case")
        try:
            case = Case.model_validate(item)
        except ValidationError as exc:
            problems = "; ".join(
                f"{_dotted(err['loc'])}: {err['msg']}" for err in exc.errors(include_url=False)
            )
            raise CaseError(f"{prefix}{problems}") from exc
        case.source = path
        cases.append(case)
    return cases


def load_suite(path: Path) -> list[Case]:
    """Load every ``*.yaml``/``*.yml`` case under ``path``, in path order."""
    if not path.is_dir():
        raise CaseError(f"{path}: suite directory not found")
    files = sorted(p for p in path.rglob("*") if p.suffix in {".yaml", ".yml"} and p.is_file())
    cases: list[Case] = []
    seen: dict[str, Path] = {}
    for file in files:
        for case in _parse_file(file):
            if case.id in seen:
                raise CaseError(
                    f"{file}: id: duplicate case id '{case.id}' (also in {seen[case.id]})"
                )
            seen[case.id] = file
            cases.append(case)
    if not cases:
        raise CaseError(f"{path}: no cases found (expected *.yaml or *.yml files)")
    return sorted(cases, key=lambda c: c.id)


def _normalise(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace("\r\n", "\n").replace("\r", "\n")
    if isinstance(value, list):
        return [_normalise(v) for v in value]
    if isinstance(value, dict):
        return {k: _normalise(v) for k, v in value.items()}
    return value


def case_fingerprint(case: Case) -> str:
    """Stable hash of a case's content, independent of file location and line endings."""
    canonical = json.dumps(
        _normalise(case.model_dump(mode="json")), sort_keys=True, ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
