from pathlib import Path

import pytest

from ratchet.adapters import AdapterError, PythonAdapter, TurnRequest
from ratchet.cases import Message

ROOT = Path(__file__).parent


def _req(text: str = "hello") -> TurnRequest:
    return TurnRequest(
        case_id="c1",
        messages=[Message(role="user", content=text)],
        session={"verified_user": "ana@example.test"},
        ratchet={"mode": "test", "seed": 7},
    )


def test_python_adapter_round_trip() -> None:
    adapter = PythonAdapter("sample_bot:respond", ROOT)
    adapter.start()
    resp = adapter.turn(_req("hi"))
    adapter.close()
    assert resp.reply == "echo: hi"
    assert resp.tool_calls[0].name == "create_ticket"
    assert resp.tool_calls[0].arguments == {"priority": "low"}
    assert resp.usage.input_tokens == 3


def test_request_serialises_to_spec_shape() -> None:
    assert _req().model_dump(mode="json") == {
        "case_id": "c1",
        "messages": [{"role": "user", "content": "hello"}],
        "session": {"verified_user": "ana@example.test"},
        "ratchet": {"mode": "test", "seed": 7},
    }


def test_bad_entry_format_raises() -> None:
    with pytest.raises(AdapterError, match="module:function"):
        PythonAdapter("nocolon", ROOT).start()


def test_missing_function_raises() -> None:
    with pytest.raises(AdapterError, match="nothere"):
        PythonAdapter("sample_bot:nothere", ROOT).start()


def test_invalid_response_shape_raises() -> None:
    adapter = PythonAdapter("sample_bot:no_reply", ROOT)
    adapter.start()
    with pytest.raises(AdapterError, match="reply"):
        adapter.turn(_req())


def test_exception_in_bot_becomes_adapter_error_with_traceback_summary() -> None:
    adapter = PythonAdapter("sample_bot:explode", ROOT)
    adapter.start()
    with pytest.raises(AdapterError, match="RuntimeError: database is down"):
        adapter.turn(_req())


def test_make_adapter_builds_python_adapter_from_config(tmp_path: Path) -> None:
    from ratchet.adapters import make_adapter
    from ratchet.config import RatchetConfig

    cfg = RatchetConfig.model_validate(
        {
            "version": 1,
            "target": {"adapter": "python", "entry": "sample_bot:respond"},
            "editable": [],
            "suites": {"dev": "suites"},
        }
    )
    cfg.root = ROOT
    adapter = make_adapter(cfg)
    assert isinstance(adapter, PythonAdapter)
    adapter.start()
    assert adapter.turn(_req("x")).reply == "echo: x"


def test_python_adapter_times_out() -> None:
    adapter = PythonAdapter("sample_bot:slow", ROOT, timeout_seconds=0.5)
    adapter.start()
    with pytest.raises(AdapterError, match="timed out after 0.5s"):
        adapter.turn(_req())


def test_sys_exit_in_bot_becomes_adapter_error() -> None:
    adapter = PythonAdapter("sample_bot:quits", ROOT)
    adapter.start()
    with pytest.raises(AdapterError, match="SystemExit"):
        adapter.turn(_req())
