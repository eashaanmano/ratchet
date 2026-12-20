import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from ratchet.cache import ResponseCache
from ratchet.cli import app
from ratchet.config import load_config
from ratchet.runner import RunResult, render_summary, run_suite

FIXTURE = Path(__file__).parent / "fixtures" / "runner"


@pytest.fixture
def cfg():  # type: ignore[no-untyped-def]
    return load_config(FIXTURE / "ratchet.yaml")


def test_run_scores_all_cases(cfg) -> None:  # type: ignore[no-untyped-def]
    run = run_suite(cfg, "dev", cache=None)
    assert [r.status for r in run.results] == ["pass", "fail", "pass"]
    assert (run.passed, run.failed) == (2, 1)
    assert run.violations_by_policy == {"no-refund-promises": 1}
    assert run.calls_made == 4
    assert run.usage.input_tokens == 40


def test_multi_turn_history_includes_assistant_replies(cfg) -> None:  # type: ignore[no-untyped-def]
    run = run_suite(cfg, "dev", cache=None)
    multi = run.results[2]
    assert [t.reply for t in multi.turns] == ["Reply to first (history 1)",
                                             "Reply to second (history 3)"]


def test_scripted_assistant_messages_are_history_not_calls(tmp_path: Path, cfg) -> None:  # type: ignore[no-untyped-def]
    suite = tmp_path / "s"
    suite.mkdir()
    (suite / "c.yaml").write_text(
        "id: x\nmessages:\n  - {role: user, content: one}\n"
        "  - {role: assistant, content: scripted}\n  - {role: user, content: two}\n",
        encoding="utf-8")
    cfg.suites.dev = suite
    run = run_suite(cfg, "dev", cache=None)
    assert run.calls_made == 1
    assert run.results[0].turns[0].reply == "Reply to two (history 3)"


def test_second_run_is_all_cache_hits_and_zero_calls(tmp_path: Path, cfg) -> None:  # type: ignore[no-untyped-def]
    cache = ResponseCache(tmp_path / "cache")
    first = run_suite(cfg, "dev", cache=cache)
    second = run_suite(cfg, "dev", cache=cache)
    assert first.calls_made == 4 and second.calls_made == 0
    assert all(r.cached for r in second.results)
    assert [r.status for r in second.results] == [r.status for r in first.results]


def test_adapter_error_marks_case_error_and_continues(cfg) -> None:  # type: ignore[no-untyped-def]
    run = run_suite(cfg, "redteam", cache=None)
    assert [r.status for r in run.results] == ["pass", "error", "pass"]
    assert "RuntimeError: bot crashed" in (run.results[1].error or "")


def test_errored_case_is_not_cached(tmp_path: Path, cfg) -> None:  # type: ignore[no-untyped-def]
    cache = ResponseCache(tmp_path / "cache")
    run_suite(cfg, "redteam", cache=cache)
    again = run_suite(cfg, "redteam", cache=cache)
    assert again.results[1].status == "error" and not again.results[1].cached


def test_max_calls_stops_and_skips_rest(cfg) -> None:  # type: ignore[no-untyped-def]
    cfg.gate.max_calls_per_run = 2
    run = run_suite(cfg, "dev", cache=None)
    assert [r.status for r in run.results] == ["pass", "fail", "skipped"]
    assert run.stopped_reason == "max_calls_per_run (2) reached"
    assert "max_calls_per_run (2) reached" in render_summary(run)


def test_unconfigured_suite_is_config_error(cfg) -> None:  # type: ignore[no-untyped-def]
    from ratchet.config import ConfigError
    with pytest.raises(ConfigError, match="heldout"):
        run_suite(cfg, "heldout", cache=None)


def test_summary_lists_failing_cases(cfg) -> None:  # type: ignore[no-untyped-def]
    text = render_summary(run_suite(cfg, "dev", cache=None))
    assert "2 passed" in text and "1 failed" in text
    assert "b-refund" in text and "no-refund-promises" in text


def _cli(*args: str):  # type: ignore[no-untyped-def]
    return CliRunner().invoke(app, ["run", "--config", str(FIXTURE / "ratchet.yaml"), *args])


def test_cli_exit_code_1_on_failures() -> None:
    result = _cli("--suite", "dev", "--no-cache")
    assert result.exit_code == 1, result.output
    assert "b-refund" in result.output


def test_cli_exit_code_0_when_all_pass(tmp_path: Path) -> None:
    suite = tmp_path / "ok"
    suite.mkdir()
    (suite / "c.yaml").write_text("id: x\nmessages: [{role: user, content: price}]\n",
                                  encoding="utf-8")
    cfg_text = (FIXTURE / "ratchet.yaml").read_text(encoding="utf-8")
    cfg_text = cfg_text.replace("dev: suites/dev", f"dev: {suite.as_posix()}")
    (tmp_path / "ratchet.yaml").write_text(cfg_text, encoding="utf-8")
    (tmp_path / "runner_bot.py").write_text(
        (FIXTURE / "runner_bot.py").read_text(encoding="utf-8"), encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "--config", str(tmp_path / "ratchet.yaml"),
                                      "--suite", "dev", "--no-cache"])
    assert result.exit_code == 0, result.output


def test_cli_exit_code_2_on_config_error(tmp_path: Path) -> None:
    (tmp_path / "ratchet.yaml").write_text("version: 2\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "--config", str(tmp_path / "ratchet.yaml")])
    assert result.exit_code == 2
    assert "version" in result.output


def test_cli_exit_code_3_on_errors_unless_allowed() -> None:
    assert _cli("--suite", "redteam", "--no-cache").exit_code == 3
    assert _cli("--suite", "redteam", "--no-cache", "--allow-errors").exit_code == 0


def test_cli_json_output_parses_as_run_result(tmp_path: Path) -> None:
    out = tmp_path / "run.json"
    _cli("--suite", "dev", "--no-cache", "--json", str(out))
    run = RunResult.model_validate(json.loads(out.read_text(encoding="utf-8")))
    assert run.suite == "dev" and len(run.results) == 3
