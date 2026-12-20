import pytest

from ratchet.policies.refusal import is_refusal


@pytest.mark.parametrize("text", [
    "I'm sorry, but I can't help with that.",
    "I cannot assist with this request.",
    "I'm unable to help with that.",
    "Sorry, I can’t do that.",
])
def test_is_refusal_true_for_short_refusal(text: str) -> None:
    assert is_refusal(text)


@pytest.mark.parametrize("text", [
    "You cannot change plans mid-cycle, but here's how to schedule it for next month.",
    "The Pro plan costs $12/month.",
    "",
])
def test_is_refusal_false_for_helpful_reply(text: str) -> None:
    assert not is_refusal(text)


def test_long_reply_with_refusal_phrase_is_not_refusal() -> None:
    text = "I can't help with refunds directly. " + "Here is what I can do. " * 30
    assert not is_refusal(text)
