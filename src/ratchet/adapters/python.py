"""Call an assistant that is a Python function ``respond(request: dict) -> dict``."""

from __future__ import annotations

import importlib
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ratchet.adapters.base import AdapterError, TurnRequest, TurnResponse, parse_response


class PythonAdapter:
    def __init__(self, entry: str, root: Path) -> None:
        self.entry = entry
        self.root = root
        self._fn: Callable[[dict[str, Any]], Any] | None = None

    def start(self) -> None:
        module_name, sep, func_name = self.entry.partition(":")
        if not sep or not module_name or not func_name:
            raise AdapterError(f"entry '{self.entry}' must look like 'module:function'")
        root = str(self.root.resolve())
        if root not in sys.path:
            sys.path.insert(0, root)
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            raise AdapterError(f"cannot import '{module_name}': {exc}") from exc
        fn = getattr(module, func_name, None)
        if not callable(fn):
            raise AdapterError(f"'{module_name}' has no function '{func_name}'")
        self._fn = fn

    def turn(self, req: TurnRequest) -> TurnResponse:
        if self._fn is None:
            raise AdapterError("adapter not started")
        try:
            data = self._fn(req.model_dump(mode="json"))
        except Exception as exc:
            frames = traceback.extract_tb(exc.__traceback__)
            where = f" at {Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else ""
            raise AdapterError(f"{type(exc).__name__}: {exc}{where}") from exc
        return parse_response(data)

    def close(self) -> None:
        self._fn = None
