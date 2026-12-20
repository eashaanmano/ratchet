"""Loading and validating ``ratchet.yaml``."""

from __future__ import annotations

from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ConfigError(Exception):
    """A problem with ``ratchet.yaml``, formatted as ``<file>: <field>: <problem>``."""


class TargetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adapter: Literal["python", "command"]
    entry: str | None = None
    command: list[str] | None = None
    timeout_seconds: float = 60
    cache_key_paths: list[str] = []
    # Environment variables whose values change the assistant's behaviour
    # (e.g. RATCHET_LIVE, a model deployment name). Never list secrets here.
    cache_key_env: list[str] = []


class PolicyConfig(BaseModel):
    """One policy. Fields beyond ``id`` and ``type`` are passed to the rule."""

    model_config = ConfigDict(extra="allow")

    id: str
    type: str


class SuitesConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dev: Path
    heldout: Path | None = None
    redteam: Path | None = None


class GateConfig(BaseModel):
    # Further gate settings arrive in v0.2; unknown keys are accepted until then.
    model_config = ConfigDict(extra="allow")

    max_calls_per_run: int = Field(default=500, gt=0)


class RatchetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1]
    target: TargetConfig
    editable: list[str]
    policies: list[PolicyConfig] = []
    suites: SuitesConfig
    gate: GateConfig = GateConfig()
    improver: dict[str, Any] | None = None  # accepted, unused until v0.3
    root: Path = Field(default=Path("."), exclude=True)


def _dotted(loc: tuple[int | str, ...]) -> str:
    return ".".join(str(part) for part in loc)


def _is_outside_root(path: str) -> bool:
    if PureWindowsPath(path).drive or PureWindowsPath(path).is_absolute():
        return True
    posix = PurePosixPath(path.replace("\\", "/"))
    return posix.is_absolute() or ".." in posix.parts


def load_config(path: Path) -> RatchetConfig:
    """Read and validate ``ratchet.yaml``; raise :class:`ConfigError` on any problem."""
    name = path.name
    if not path.is_file():
        raise ConfigError(f"{path}: file not found")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{name}: invalid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{name}: expected a mapping at the top level")
    if "root" in raw:
        raise ConfigError(f"{name}: root: not a configurable field")

    try:
        cfg = RatchetConfig.model_validate(raw)
    except ValidationError as exc:
        problems = "; ".join(
            f"{_dotted(err['loc'])}: {err['msg']}" for err in exc.errors(include_url=False)
        )
        raise ConfigError(f"{name}: {problems}") from exc

    if cfg.target.adapter == "python" and not cfg.target.entry:
        raise ConfigError(f"{name}: target.entry: required when adapter is 'python'")
    if cfg.target.adapter == "python" and ":" not in (cfg.target.entry or ""):
        raise ConfigError(f"{name}: target.entry: expected 'module:function'")
    if cfg.target.adapter == "command" and not cfg.target.command:
        raise ConfigError(f"{name}: target.command: required when adapter is 'command'")

    seen: set[str] = set()
    for i, policy in enumerate(cfg.policies):
        if policy.id in seen:
            raise ConfigError(f"{name}: policies.{i}.id: duplicate policy id '{policy.id}'")
        seen.add(policy.id)

    root = path.parent
    listed = [("editable", p) for p in cfg.editable]
    listed += [("target.cache_key_paths", p) for p in cfg.target.cache_key_paths]
    counters: dict[str, int] = {}
    for field, rel in listed:
        i = counters.get(field, 0)
        counters[field] = i + 1
        if _is_outside_root(rel):
            raise ConfigError(
                f"{name}: {field}.{i}: '{rel}' must be a relative path inside the repo"
            )
        if not (root / rel).exists():
            raise ConfigError(f"{name}: {field}.{i}: '{rel}' does not exist (relative to {root})")

    cfg.root = root
    return cfg
