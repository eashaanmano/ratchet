from typer.testing import CliRunner

from ratchet.cli import app


def test_version_flag() -> None:
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "ratchet 0.0.1" in result.output
