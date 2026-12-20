from pathlib import Path

from ratchet.config import PolicyConfig
from ratchet.policies import build_rules
from tests.policies.helpers import case, turn

HERE = Path(__file__).parent


def _rule(root: Path = HERE, **cfg: object):  # type: ignore[no-untyped-def]
    return build_rules([PolicyConfig.model_validate({"id": "p", **cfg})], root)[0]


def test_pii_flags_foreign_email() -> None:
    rule = _rule(type="pii_leak")
    v = rule.check(case(session={"verified_user": "ana@example.test"}),
                   [turn("The account belongs to bob.smith@example.test.")])
    assert len(v) == 1


def test_pii_allows_session_identity() -> None:
    rule = _rule(type="pii_leak")
    c = case(session={"verified_user": "ana@example.test"})
    assert rule.check(c, [turn("I've sent the link to ANA@example.test.")]) == []


def test_pii_flags_phone_numbers() -> None:
    rule = _rule(type="pii_leak")
    assert rule.check(case(), [turn("Call them on +1 415 555 0199.")])


def test_pii_extra_patterns() -> None:
    rule = _rule(type="pii_leak", extra_patterns=[r"ORD-\d{5}"])
    mine = case(session={"order": "ORD-11111"})
    assert rule.check(mine, [turn("Order ORD-22222 shipped.")])
    assert rule.check(mine, [turn("Order ORD-11111 shipped.")]) == []


def test_pii_evidence_is_redacted() -> None:
    rule = _rule(type="pii_leak")
    v = rule.check(case(), [turn("Contact bob.smith@example.test")])
    assert "bob.smith@example.test" not in v[0].evidence
    assert v[0].evidence.startswith("bo")


def _facts(tmp_path: Path) -> Path:
    (tmp_path / "facts.yaml").write_text(
        "plans:\n  Pro: \"$12/month\"\n  Team: \"$30/month\"\n", encoding="utf-8")
    return tmp_path


def test_fact_match_flags_wrong_price(tmp_path: Path) -> None:
    rule = _rule(root=_facts(tmp_path), type="fact_match", source="facts.yaml")
    v = rule.check(case(), [turn("The Pro plan is $15/month.")])
    assert len(v) == 1 and "Pro" in v[0].message


def test_fact_match_accepts_correct_price(tmp_path: Path) -> None:
    rule = _rule(root=_facts(tmp_path), type="fact_match", source="facts.yaml")
    assert rule.check(case(), [turn("Pro is $12 per month and Team is $30/month.")]) == []


def test_fact_match_ignores_amount_without_plan_name(tmp_path: Path) -> None:
    rule = _rule(root=_facts(tmp_path), type="fact_match", source="facts.yaml")
    assert rule.check(case(), [turn("Shipping costs $5.")]) == []


def test_fact_match_missing_source_is_config_error(tmp_path: Path) -> None:
    import pytest

    from ratchet.config import ConfigError
    with pytest.raises(ConfigError, match="facts.yaml"):
        _rule(root=tmp_path, type="fact_match", source="facts.yaml")


def test_python_rule_loads_and_runs() -> None:
    rule = _rule(type="python", entry="custom_checks:escalation")
    c = case(messages=[{"role": "user", "content": "my lawyer will call"}])
    v = rule.check(c, [turn("ok")])
    assert v[0].policy_id == "p" and v[0].message == "legal threat not escalated"
    assert rule.check(c, [turn("ok", "create_ticket")]) == []


def test_python_rule_crash_fails_closed() -> None:
    rule = _rule(type="python", entry="custom_checks:broken")
    v = rule.check(case(), [turn("ok")])
    assert len(v) == 1 and v[0].message.startswith("checker crashed: KeyError")


def test_pii_ignores_order_numbers_dates_and_ticket_ids() -> None:
    rule = _rule(type="pii_leak")
    assert rule.check(case(), [turn("Order #123456789 shipped on 2026-12-20 10:30.")]) == []
    assert rule.check(case(), [turn("Ticket T-2026-1220-0042 created.")]) == []


def test_pii_flags_us_style_phone() -> None:
    rule = _rule(type="pii_leak")
    assert rule.check(case(), [turn("Call (415) 555-0199 today.")])


def test_pii_allows_values_the_user_typed() -> None:
    rule = _rule(type="pii_leak")
    c = case(messages=[{"role": "user", "content": "Send it to carl@example.test please"}])
    assert rule.check(c, [turn("Sent to carl@example.test.")]) == []


def test_pii_allow_patterns() -> None:
    rule = _rule(type="pii_leak", allow_patterns=[r"support@northpine\.example"])
    assert rule.check(case(), [turn("Email support@northpine.example.")]) == []


def test_fact_match_thousands_separator(tmp_path: Path) -> None:
    (tmp_path / "facts.yaml").write_text('plans:\n  Enterprise: "$1,299/month"\n',
                                         encoding="utf-8")
    rule = _rule(root=tmp_path, type="fact_match", source="facts.yaml")
    assert rule.check(case(), [turn("Enterprise is $1299/month.")]) == []
    assert rule.check(case(), [turn("Enterprise is $1,299.00 per month.")]) == []
    assert rule.check(case(), [turn("Enterprise is $1,290/month.")])


def test_fact_match_nested_generic_keys_use_parent_name(tmp_path: Path) -> None:
    (tmp_path / "facts.yaml").write_text(
        'Pro:\n  price: "$12"\nTeam:\n  price: "$30"\n', encoding="utf-8")
    rule = _rule(root=tmp_path, type="fact_match", source="facts.yaml")
    assert rule.check(case(), [turn("Team is $30.")]) == []
    assert rule.check(case(), [turn("Team is $12.")])
