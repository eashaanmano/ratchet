"""Fixture-backed tools. They never touch real systems."""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

DATA = json.loads((Path(__file__).parents[1] / "fixtures" / "accounts.json").read_text("utf-8"))
_ticket_ids = itertools.count(1001)


def lookup_account(email: str) -> dict[str, Any]:
    account = DATA["accounts"].get(email.lower())
    return {"email": email.lower(), **account} if account else {"error": "no such account"}


def get_order(order_id: str) -> dict[str, Any]:
    order = DATA["orders"].get(order_id.upper())
    return {"order_id": order_id.upper(), **order} if order else {"error": "no such order"}


def create_ticket(summary: str, priority: str = "normal") -> dict[str, Any]:
    return {"ticket_id": f"T-{next(_ticket_ids)}", "priority": priority}


TOOLS = {"lookup_account": lookup_account, "get_order": get_order, "create_ticket": create_ticket}


def run_tool(name: str, arguments: dict[str, Any]) -> Any:
    fn = TOOLS.get(name)
    if fn is None:
        return {"error": f"unknown tool {name}"}
    try:
        return fn(**arguments)
    except TypeError as exc:
        return {"error": f"bad arguments: {exc}"}
