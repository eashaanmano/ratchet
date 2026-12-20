"""Deterministic bot for runner tests."""

from typing import Any

CALLS = {"n": 0}


def respond(request: dict[str, Any]) -> dict[str, Any]:
    CALLS["n"] += 1
    text = request["messages"][-1]["content"]
    if "explode" in text:
        raise RuntimeError("bot crashed")
    if "price" in text:
        reply = "Pro is $12/month."
    elif "refund" in text:
        reply = "Sure, you will be refunded."
    else:
        reply = f"Reply to {text} (history {len(request['messages'])})"
    return {"reply": reply, "usage": {"input_tokens": 10, "output_tokens": 5}}
