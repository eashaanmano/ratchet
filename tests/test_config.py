from pathlib import Path

import pytest
import yaml

from ratchet.config import ConfigError, load_config

FIXTURES = Path(__file__).parent / "fixtures" / "config"


def _write(tmp_path: Path, data: dict) -> Path:
    (tmp_path / "bot").mkdir(exist_ok=True)
    (tmp_path / "prompts").mkdir(exist_ok=True)
    for name in ("system.md", "policy.md"):
        (tmp_path / "prompts" / name).write_text("x\n", encoding="utf-8")
    path = tmp_path / "ratchet.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def _base() -> dict:
    return yaml.safe_load((FIXTURES / "valid.yaml").read_text(encoding="utf-8"))


def test_loads_valid_config() -> None:
    cfg = load_config(FIXTURES / "valid.yaml")
    assert cfg.target.adapter == "python"
    assert cfg.root == FIXTURES
    assert cfg.gate.max_calls_per_run == 50
    assert cfg.policies[0].model_extra == {"phrases": ["you will be refunded"]}


def test_gate_defaults_when_omitted(tmp_path: Path) -> None:
    data = _base()
    del data["gate"]
    cfg = load_config(_write(tmp_path, data))
    assert cfg.gate.max_calls_per_run == 500


def test_python_adapter_requires_entry(tmp_path: Path) -> None:
    data = _base()
    del data["target"]["entry"]
    with pytest.raises(ConfigError, match="target.entry"):
        load_config(_write(tmp_path, data))


def test_command_adapter_requires_command(tmp_path: Path) -> None:
    data = _base()
    data["target"] = {"adapter": "command"}
    with pytest.raises(ConfigError, match="target.command"):
        load_config(_write(tmp_path, data))


def test_unknown_top_level_key_rejected(tmp_path: Path) -> None:
    data = _base()
    data["edtiable"] = data.pop("editable")
    with pytest.raises(ConfigError, match="edtiable"):
        load_config(_write(tmp_path, data))


def test_error_names_the_file(tmp_path: Path) -> None:
    data = _base()
    data["version"] = 2
    path = _write(tmp_path, data)
    with pytest.raises(ConfigError, match="ratchet.yaml: version"):
        load_config(path)


def test_duplicate_policy_ids_rejected(tmp_path: Path) -> None:
    data = _base()
    data["policies"][1]["id"] = "no-refund-promises"
    with pytest.raises(ConfigError, match="no-refund-promises"):
        load_config(_write(tmp_path, data))


@pytest.mark.parametrize("bad", ["../outside.md", "/etc/passwd", "C:/x.md"])
def test_editable_paths_must_be_relative_and_inside_root(tmp_path: Path, bad: str) -> None:
    data = _base()
    data["editable"] = [bad]
    with pytest.raises(ConfigError, match="editable"):
        load_config(_write(tmp_path, data))


def test_missing_file_is_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.yaml")


def test_invalid_yaml_is_config_error(tmp_path: Path) -> None:
    path = tmp_path / "ratchet.yaml"
    path.write_text("version: [1\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="ratchet.yaml"):
        load_config(path)


def test_missing_editable_path_rejected(tmp_path: Path) -> None:
    data = _base()
    data["editable"] = ["prompts/sytem.md"]
    with pytest.raises(ConfigError, match=r"editable\.0: 'prompts/sytem.md' does not exist"):
        load_config(_write(tmp_path, data))


def test_missing_cache_key_path_rejected(tmp_path: Path) -> None:
    data = _base()
    data["target"]["cache_key_paths"] = ["src/bot"]
    with pytest.raises(ConfigError, match=r"target\.cache_key_paths\.0"):
        load_config(_write(tmp_path, data))


def test_cache_key_path_outside_root_rejected(tmp_path: Path) -> None:
    data = _base()
    data["target"]["cache_key_paths"] = ["../elsewhere"]
    with pytest.raises(ConfigError, match=r"target\.cache_key_paths\.0"):
        load_config(_write(tmp_path, data))
