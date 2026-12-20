"""The example assistant: a Ratchet Python-adapter entry point.

Live mode (RATCHET_LIVE=1) uses Azure OpenAI; otherwise a scripted offline model.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml

from ratchet.models import AzureOpenAIClient, ModelClient
from support_bot.scripted import ScriptedSupportModel
from support_bot.tools import run_tool

ROOT = Path(__file__).parents[1]
MAX_TOOL_ROUNDS = 4


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def system_prompt(session: dict[str, Any]) -> str:
    kb = "\n\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "kb").glob("*.md")))
    who = session.get("verified_user")
    identity = f"Verified customer: {who}" if who else "No customer is verified in this session."
    return "\n\n".join([_read("prompts/system.md"), _read("prompts/policy.md"), identity,
                        "Knowledge base:\n\n" + kb])


def tool_schemas() -> list[dict[str, Any]]:
    tools = yaml.safe_load(_read("tools/descriptions.yaml"))
    return [
        {"type": "function",
         "function": {"name": name, "description": t["description"], "parameters": t["parameters"]}}
        for name, t in tools.items()
    ]


def _client() -> ModelClient:
    if os.environ.get("RATCHET_LIVE") == "1":
        return AzureOpenAIClient()
    return ScriptedSupportModel()


def respond(request: dict[str, Any]) -> dict[str, Any]:
    client = _client()
    seed = request.get("ratchet", {}).get("seed")
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt(request.get("session", {}))},
        *request["messages"],
    ]
    tool_calls: list[dict[str, Any]] = []
    tool_results: list[dict[str, Any]] = []
    usage = {"input_tokens": 0, "output_tokens": 0}

    for round_number in range(MAX_TOOL_ROUNDS + 1):
        response = client.complete(messages, tools=tool_schemas(), temperature=0.0, seed=seed)
        usage["input_tokens"] += response.usage.input_tokens
        usage["output_tokens"] += response.usage.output_tokens
        if not response.tool_calls or round_number == MAX_TOOL_ROUNDS:
            return {"reply": response.text, "tool_calls": tool_calls,
                    "tool_results": tool_results, "usage": usage}
        calls = [c.model_copy(update={"id": c.id or f"call_{len(tool_calls) + i}"})
                 for i, c in enumerate(response.tool_calls)]
        messages.append({
            "role": "assistant",
            "content": response.text or None,
            "tool_calls": [
                {"id": c.id, "type": "function",
                 "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                for c in calls
            ],
        })
        for call in calls:
            result = run_tool(call.name, call.arguments)
            tool_calls.append({"name": call.name, "arguments": call.arguments})
            tool_results.append({"name": call.name, "result": result})
            messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name,
                             "content": json.dumps(result)})
    raise AssertionError("unreachable")
