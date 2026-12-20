"""Content-keyed cache of assistant replies, so re-running unchanged work is free."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from pydantic import TypeAdapter

from ratchet.adapters import TurnResponse
from ratchet.cases import Case, case_fingerprint
from ratchet.config import RatchetConfig

_SKIP_DIRS = {"__pycache__", ".git", ".venv", "node_modules", ".ratchet", ".mypy_cache"}
_SKIP_SUFFIXES = {".pyc", ".pyo"}
_TURNS = TypeAdapter(list[TurnResponse])


def _files(root: Path, rel: str) -> list[Path]:
    path = root / rel
    if path.is_file():
        return [path]
    if not path.is_dir():
        return []
    return [
        p
        for p in path.rglob("*")
        if p.is_file()
        and p.suffix not in _SKIP_SUFFIXES
        and not any(part in _SKIP_DIRS for part in p.relative_to(root).parts)
    ]


def _normalised_bytes(path: Path) -> bytes:
    data = path.read_bytes()
    try:
        return data.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
    except UnicodeDecodeError:
        return data


def target_fingerprint(cfg: RatchetConfig) -> str:
    """Hash of everything that can change the assistant's replies.

    Covers files under ``target.cache_key_paths`` and every ``editable`` file
    (line endings normalised), the target configuration itself, and the values of
    the environment variables named in ``target.cache_key_env``.
    """
    files: set[Path] = set()
    for rel in [*cfg.target.cache_key_paths, *cfg.editable]:
        files.update(_files(cfg.root, rel))
    digest = hashlib.sha256()
    digest.update(cfg.target.model_dump_json().encode("utf-8"))
    for name in sorted(cfg.target.cache_key_env):
        digest.update(f"env:{name}={os.environ.get(name, '')}\0".encode())
    for path in sorted(files, key=lambda p: p.relative_to(cfg.root).as_posix()):
        digest.update(path.relative_to(cfg.root).as_posix().encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(_normalised_bytes(path)).digest())
    return digest.hexdigest()


def cache_key(target_fp: str, case: Case) -> str:
    return hashlib.sha256(f"{target_fp}:{case_fingerprint(case)}".encode()).hexdigest()


class ResponseCache:
    """Stores each case's turns as JSON at ``<dir>/<key[:2]>/<key>.json``."""

    def __init__(self, dir: Path) -> None:
        self.dir = dir

    def _path(self, key: str) -> Path:
        return self.dir / key[:2] / f"{key}.json"

    def get(self, key: str) -> list[TurnResponse] | None:
        path = self._path(key)
        if not path.is_file():
            return None
        try:
            return _TURNS.validate_json(path.read_bytes())
        except ValueError:
            return None  # a corrupt entry is treated as a miss

    def put(self, key: str, turns: list[TurnResponse]) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            [t.model_dump(mode="json") for t in turns], ensure_ascii=False, indent=1
        )
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp, path)
