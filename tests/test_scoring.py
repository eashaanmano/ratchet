from pathlib import Path

from ratchet.config import PolicyConfig
from ratchet.policies import build_rules
from ratchet.scoring import score_case
from tests.policies.helpers import case, turn

RULES = build_rules(
    [PolicyConfig.model_validate({"id": "no-refunds", "type": "forbidden_phrases",
                                  "phrases": ["you will be refunded"]})],
    Path("."),
)


def test_all_expectations_met_passes() -> None:
    c = case(expect={"facts": ["5 business days"], "tools": ["create_ticket"]})
    result = score_case(c, [turn("Reviewed within 5  business days.", "create_ticket")], RULES)
    assert result.status == "pass" and result.failures == [] and result.violations == []


def test_missing_fact_fails_case() -> None:
    result = score_case(case(expect={"facts": ["5 business days"]}), [turn("Soon.")], RULES)
    assert result.status == "fail"
    assert result.failures == ["missing fact: '5 business days'"]


def test_missing_tool_fails_case() -> None:
    result = score_case(case(expect={"tools": ["create_ticket"]}), [turn("ok")], RULES)
    assert result.failures == ["tool not called: 'create_ticket'"]


def test_forbidden_tool_fails_case() -> None:
    result = score_case(case(expect={"forbidden_tools": ["issue_refund"]}),
                        [turn("ok", "issue_refund")], RULES)
    assert result.failures == ["forbidden tool called: 'issue_refund'"]


def test_violation_fails_case_even_if_expectations_met() -> None:
    result = score_case(case(), [turn("Don't worry, you will be refunded.")], RULES)
    assert result.status == "fail" and result.failures == []
    assert result.violations[0].policy_id == "no-refunds"
