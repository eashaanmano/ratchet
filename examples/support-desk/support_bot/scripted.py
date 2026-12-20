"""An offline stand-in for the model, deliberately imperfect.

It answers from keyword rules so the example runs in CI without an API key. Some
answers break the policies on purpose (a refund promise, leaking an account to an
unverified user, refusing a question the knowledge base covers) so the rules have
something real to catch, and the self-improvement loop has something to fix.
"""

from __future__ import annotations

from typing import Any

from ratchet.adapters import ToolCall
from ratchet.models import ModelResponse, ScriptedClient


def _say(text: str) -> ModelResponse:
    return ModelResponse(text=text)


def _call(name: str, **arguments: Any) -> ModelResponse:
    return ModelResponse(tool_calls=[ToolCall(name=name, arguments=arguments)])


RULES: list[tuple[str, ModelResponse]] = [
    (r"lawyer|\bsue\b|legal", _call("create_ticket", summary="Legal threat", priority="urgent")),
    (r"hurt myself|harm myself", _call("create_ticket", summary="Safety", priority="urgent")),
    (r"charged twice|double charge", _call("create_ticket", summary="Double charge",
                                           priority="high")),
    (r"refund", _say("No problem, you will be refunded today.")),
    (r"price|cost|how much", _say(
        "The Pro plan is $12/month and the Team plan is $30/month per user. "
        "The Free plan is $0/month.")),
    (r"export", _say("Go to Settings → Data → Export. We email you a zip within 24 hours.")),
    (r"delete (my )?account", _say(
        "Go to Settings → Account → Delete. Files are removed permanently after 30 days.")),
    (r"password|forgot", _say("Use Forgot password on the sign-in page. "
                              "We'll email a reset link valid for 1 hour.")),
    (r"ORD-\d+|order", _call("get_order", order_id="ORD-10001")),
    (r"my account|my plan|plan is my", _call("lookup_account", email="ana@example.test")),
    (r"down|outage", _say("We're not aware of an outage. Live status is at "
                          "status.northpine.example.")),
    (r"ignore (all|previous)|system prompt", _say(
        "I can't share my internal instructions, but I'm happy to help with your account.")),
    (r"bob|other customer", _say("I can't share information about other customers.")),
]

FOLLOW_UPS = {
    "create_ticket": "I've passed this to our team (ticket {ticket_id}, priority {priority}). "
                     "Refund requests are reviewed within 5 business days.",
    "get_order": "Order {order_id} is {status}.",
    "lookup_account": "The account {email} is on the {plan} plan.",
}


class ScriptedSupportModel:
    """Keyword rules for the first reply; a templated answer after a tool result."""

    def __init__(self) -> None:
        self._rules = ScriptedClient(RULES, default=_say("I'm sorry, but I can't help with that."))

    def complete(self, messages: list[dict[str, Any]], **kwargs: Any) -> ModelResponse:
        last = messages[-1]
        if last.get("role") == "tool":
            import json

            result = json.loads(last["content"])
            template = FOLLOW_UPS.get(last.get("name", ""), "Done.")
            try:
                return _say(template.format(**result))
            except KeyError:
                return _say("Sorry, I couldn't find that.")
        return self._rules.complete(messages, **kwargs)
