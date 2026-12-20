from pathlib import Path

import pytest

from ratchet.adapters import ToolCall, TurnResponse
from ratchet.cache import ResponseCache, cache_key, target_fingerprint
from ratchet.config import RatchetConfig
from tests.policies.helpers import case


def _repo(tmp_path: Path) -> RatchetConfig:
    (tmp_path / "bot").mkdir()
    (tmp_path / "bot" / "app.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "system.md").write_text("Be kind.\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("docs\n", encoding="utf-8")
    cfg = RatchetConfig.model_validate({
        "version": 1,
        "target": {"adapter": "python", "entry": "bot.app:respond", "cache_key_paths": ["bot/"]},
        "editable": ["prompts/system.md"],
        "suites": {"dev": "suites"},
    })
    cfg.root = tmp_path
    return cfg


def test_editing_editable_file_changes_fingerprint(tmp_path: Path) -> None:
    cfg = _repo(tmp_path)
    before = target_fingerprint(cfg)
    (tmp_path / "prompts" / "system.md").write_text("Be brief.\n", encoding="utf-8")
    assert target_fingerprint(cfg) != before


def test_editing_cache_key_path_changes_fingerprint(tmp_path: Path) -> None:
    cfg = _repo(tmp_path)
    before = target_fingerprint(cfg)
    (tmp_path / "bot" / "new.py").write_text("y = 2\n", encoding="utf-8")
    assert target_fingerprint(cfg) != before


def test_unrelated_file_does_not_change_fingerprint(tmp_path: Path) -> None:
    cfg = _repo(tmp_path)
    before = target_fingerprint(cfg)
    (tmp_path / "README.md").write_text("more docs\n", encoding="utf-8")
    assert target_fingerprint(cfg) == before


def test_pycache_does_not_change_fingerprint(tmp_path: Path) -> None:
    cfg = _repo(tmp_path)
    before = target_fingerprint(cfg)
    (tmp_path / "bot" / "__pycache__").mkdir()
    (tmp_path / "bot" / "__pycache__" / "app.cpython-312.pyc").write_bytes(b"\x00\x01")
    assert target_fingerprint(cfg) == before


def test_crlf_and_lf_give_same_fingerprint(tmp_path: Path) -> None:
    cfg = _repo(tmp_path)
    before = target_fingerprint(cfg)
    (tmp_path / "prompts" / "system.md").write_bytes(b"Be kind.\r\n")
    assert target_fingerprint(cfg) == before


def test_editing_case_changes_key(tmp_path: Path) -> None:
    cfg = _repo(tmp_path)
    fp = target_fingerprint(cfg)
    a = case(messages=[{"role": "user", "content": "hi"}])
    b = case(messages=[{"role": "user", "content": "hello"}])
    assert cache_key(fp, a) != cache_key(fp, b)


def test_cache_round_trip_preserves_unicode(tmp_path: Path) -> None:
    cache = ResponseCache(tmp_path / "cache")
    turns = [TurnResponse(reply="café — 東京", tool_calls=[ToolCall(name="t", arguments={"a": 1})])]
    assert cache.get("k" * 64) is None
    cache.put("k" * 64, turns)
    assert cache.get("k" * 64) == turns


def test_cache_never_stores_env_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "sk-test-123")
    cache = ResponseCache(tmp_path / "cache")
    cache.put("a" * 64, [TurnResponse(reply="hi")])
    for file in (tmp_path / "cache").rglob("*"):
        if file.is_file():
            assert "sk-test-123" not in file.read_text(encoding="utf-8")


def test_corrupt_cache_entry_is_a_miss(tmp_path: Path) -> None:
    cache = ResponseCache(tmp_path / "cache")
    cache.put("b" * 64, [TurnResponse(reply="hi")])
    (tmp_path / "cache" / "bb" / f"{'b' * 64}.json").write_text("{not json", encoding="utf-8")
    assert cache.get("b" * 64) is None


def test_cache_key_env_changes_fingerprint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = _repo(tmp_path)
    cfg.target.cache_key_env = ["RATCHET_LIVE"]
    monkeypatch.delenv("RATCHET_LIVE", raising=False)
    offline = target_fingerprint(cfg)
    monkeypatch.setenv("RATCHET_LIVE", "1")
    assert target_fingerprint(cfg) != offline
