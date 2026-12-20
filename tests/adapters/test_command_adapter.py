import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from ratchet.adapters import AdapterError, CommandAdapter, TurnRequest
from ratchet.cases import Message

ROOT = Path(__file__).parent


def _req(text: str) -> TurnRequest:
    return TurnRequest(case_id="c", messages=[Message(role="user", content=text)],
                       ratchet={"mode": "test", "seed": 7})


def _adapter(*args: str, timeout: float = 10) -> CommandAdapter:
    return CommandAdapter([sys.executable, *args], ROOT, timeout)


@pytest.fixture
def echo() -> Iterator[CommandAdapter]:
    adapter = _adapter("echo_bot.py")
    adapter.start()
    yield adapter
    adapter.close()


def test_echo_round_trip(echo: CommandAdapter) -> None:
    assert echo.turn(_req("hi")).reply == "echo: hi"


def test_multiple_turns_reuse_one_process(echo: CommandAdapter) -> None:
    first = echo.turn(_req("a")).tool_calls[0].arguments["pid"]
    second = echo.turn(_req("b")).tool_calls[0].arguments["pid"]
    assert first == second


def test_utf8_round_trip(echo: CommandAdapter) -> None:
    assert echo.turn(_req("café — 東京")).reply == "echo: café — 東京"


def test_crash_reports_exit_code_and_recovers() -> None:
    adapter = _adapter("bad_bots.py", "flaky")
    adapter.start()
    with pytest.raises(AdapterError, match="exited with code 3"):
        adapter.turn(_req("boom"))
    assert adapter.turn(_req("fine")).reply == "ok: fine"
    adapter.close()


def test_garbage_output_reports_invalid_json() -> None:
    adapter = _adapter("bad_bots.py", "garbage")
    adapter.start()
    with pytest.raises(AdapterError, match="invalid JSON"):
        adapter.turn(_req("x"))
    adapter.close()


def test_hang_times_out() -> None:
    adapter = _adapter("bad_bots.py", "hang", timeout=1)
    adapter.start()
    with pytest.raises(AdapterError, match="timed out after 1"):
        adapter.turn(_req("x"))
    adapter.close()


def test_missing_executable_reports_clearly() -> None:
    adapter = CommandAdapter(["definitely-not-a-real-program-xyz"], ROOT, 5)
    with pytest.raises(AdapterError, match="cannot start"):
        adapter.start()


def test_make_adapter_builds_command_adapter() -> None:
    from ratchet.adapters import make_adapter
    from ratchet.config import RatchetConfig

    cfg = RatchetConfig.model_validate({
        "version": 1,
        "target": {"adapter": "command", "command": [sys.executable, "echo_bot.py"]},
        "editable": [], "suites": {"dev": "s"},
    })
    cfg.root = ROOT
    adapter = make_adapter(cfg)
    assert isinstance(adapter, CommandAdapter)


def test_crash_error_includes_stderr_tail() -> None:
    adapter = _adapter("bad_bots.py", "crash")
    adapter.start()
    with pytest.raises(AdapterError, match="fatal config missing API_URL"):
        adapter.turn(_req("x"))
    adapter.close()
