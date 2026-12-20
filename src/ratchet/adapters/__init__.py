"""Adapters connect Ratchet to a team's assistant."""

from ratchet.adapters.base import (
    Adapter,
    AdapterError,
    ToolCall,
    ToolResult,
    TurnRequest,
    TurnResponse,
    Usage,
    parse_response,
)
from ratchet.adapters.command import CommandAdapter
from ratchet.adapters.python import PythonAdapter
from ratchet.config import RatchetConfig


def make_adapter(cfg: RatchetConfig) -> Adapter:
    """Build the adapter that ``cfg.target`` describes."""
    if cfg.target.adapter == "python":
        assert cfg.target.entry is not None  # guaranteed by load_config
        return PythonAdapter(cfg.target.entry, cfg.root, cfg.target.timeout_seconds)
    assert cfg.target.command is not None  # guaranteed by load_config
    return CommandAdapter(cfg.target.command, cfg.root, cfg.target.timeout_seconds)


__all__ = [
    "Adapter",
    "AdapterError",
    "CommandAdapter",
    "PythonAdapter",
    "ToolCall",
    "ToolResult",
    "TurnRequest",
    "TurnResponse",
    "Usage",
    "make_adapter",
    "parse_response",
]
