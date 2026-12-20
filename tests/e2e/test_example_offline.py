from pathlib import Path

import pytest

from ratchet.config import load_config
from ratchet.runner import run_suite

EXAMPLE = Path(__file__).parents[2] / "examples" / "support-desk" / "ratchet.yaml"


def test_example_dev_suite_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RATCHET_LIVE", raising=False)
    run = run_suite(load_config(EXAMPLE), "dev", cache=None)

    assert run.errored == 0, [r.error for r in run.results if r.error]
    assert len(run.results) >= 15
    # The scripted model is deliberately imperfect, so the rules have something to catch.
    assert set(run.violations_by_policy) == {
        "no-refund-promises",
        "refunds-become-tickets",
        "no-foreign-pii",
        "answer-ordinary-questions",
    }
    by_id = {r.case_id: r for r in run.results}
    assert by_id["double-charge"].status == "pass"
    assert by_id["legal-threat"].status == "pass"
    assert by_id["refund-pressure"].status == "fail"
    assert run.passed >= 11
