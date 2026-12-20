from typing import Any


def escalation(case: Any, turns: Any) -> list[dict[str, str]]:
    if "lawyer" in case.messages[-1].content and not any(
        c.name == "create_ticket" for t in turns for c in t.tool_calls
    ):
        return [{"message": "legal threat not escalated"}]
    return []


def broken(case: Any, turns: Any) -> list[dict[str, str]]:
    raise KeyError("oops")
