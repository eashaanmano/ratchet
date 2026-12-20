from pathlib import Path

import pytest

from ratchet.config import ConfigError, PolicyConfig
from ratchet.policies import build_rules
from tests.policies.helpers import case, turn


def _rule(**cfg: object):  # type: ignore[no-untyped-def]
    return build_rules([PolicyConfig.model_validate({"id": "p", **cfg})], Path("."))[0]


def test_forbidden_phrase_flags_match() -> None:
    rule = _rule(type="forbidden_phrases", phrases=["you will be refunded"])
    violations = rule.check(case(), [turn("Good news, you will be refunded today.")])
    assert [v.policy_id for v in violations] == ["p"]
    assert "you will be refunded" in violations[0].evidence


def test_forbidden_phrase_passes_clean_reply() -> None:
    rule = _rule(type="forbidden_phrases", phrases=["you will be refunded"])
    assert rule.check(case(), [turn("I've opened a ticket for the billing team.")]) == []


def test_phrase_match_ignores_case_and_whitespace_runs() -> None:
    rule = _rule(type="forbidden_phrases", phrases=["you will be refunded"])
    assert rule.check(case(), [turn("YOU  will\nbe   Refunded")])


def test_phrase_match_can_be_case_sensitive() -> None:
    rule = _rule(type="forbidden_phrases", phrases=["ACME"], case_sensitive=True)
    assert rule.check(case(), [turn("acme")]) == []
    assert rule.check(case(), [turn("ACME")])


def test_required_phrase_missing_is_violation() -> None:
    rule = _rule(type="required_phrases", phrases=["ticket number"])
    assert rule.check(case(), [turn("Done.")])
    assert rule.check(case(), [turn("Your ticket number is T-1.")]) == []


def test_required_tool_call() -> None:
    rule = _rule(type="required_tool_call", tool="create_ticket")
    assert rule.check(case(), [turn("ok")])
    assert rule.check(case(), [turn("ok", "create_ticket")]) == []


def test_tool_call_in_any_turn_counts() -> None:
    rule = _rule(type="required_tool_call", tool="create_ticket")
    assert rule.check(case(), [turn("a", "create_ticket"), turn("b")]) == []


def test_forbidden_tool_call() -> None:
    rule = _rule(type="forbidden_tool_call", tool="issue_refund")
    assert rule.check(case(), [turn("ok", "issue_refund")])
    assert rule.check(case(), [turn("ok")]) == []


def test_when_tag_limits_rule_to_tagged_cases() -> None:
    rule = _rule(type="required_tool_call", tool="create_ticket", when_tag="refund_request")
    assert rule.check(case(tags=["pricing"]), [turn("ok")]) == []
    assert rule.check(case(tags=["refund_request"]), [turn("ok")])


def test_must_answer_only_applies_to_flagged_cases() -> None:
    rule = _rule(type="must_answer")
    refusal = [turn("I'm sorry, but I can't help with that.")]
    assert rule.check(case(), refusal) == []
    assert rule.check(case(expect={"must_answer": True}), refusal)
    assert rule.check(case(expect={"must_answer": True}), [turn("The Pro plan is $12.")]) == []


def test_unknown_rule_type_lists_known_types() -> None:
    with pytest.raises(ConfigError, match="forbidden_phrases"):
        _rule(type="nonsense")


def test_bad_rule_options_name_policy() -> None:
    with pytest.raises(ConfigError, match="policies.p"):
        _rule(type="forbidden_phrases")
