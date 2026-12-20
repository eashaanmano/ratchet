"""A tiny bot used by adapter tests."""

from typing import Any


def respond(request: dict[str, Any]) -> dict[str, Any]:
    last = request["messages"][-1]["content"]
    return {
        "reply": f"echo: {last}",
        "tool_calls": [{"name": "create_ticket", "arguments": {"priority": "low"}}],
        "usage": {"input_tokens": 3, "output_tokens": 2},
    }


def no_reply(request: dict[str, Any]) -> dict[str, Any]:
    return {"tool_calls": []}


def explode(request: dict[str, Any]) -> dict[str, Any]:
    raise RuntimeError("database is down")


def slow(request: dict[str, Any]) -> dict[str, Any]:
    import time

    time.sleep(5)
    return {"reply": "late"}


def quits(request: dict[str, Any]) -> dict[str, Any]:
    import sys

    sys.exit(2)
