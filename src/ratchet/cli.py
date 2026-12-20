"""Command-line interface for Ratchet."""

from pathlib import Path
from typing import Annotated

import typer

from ratchet import __version__
from ratchet.cache import ResponseCache
from ratchet.cases import CaseError
from ratchet.config import ConfigError, load_config

app = typer.Typer(
    help="Release gate and self-improvement loop for chat assistants.",
    no_args_is_help=True,
)

EXIT_OK, EXIT_FAILED, EXIT_CONFIG, EXIT_ERRORS = 0, 1, 2, 3


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"ratchet {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = None,
) -> None:
    """Ratchet command-line tool."""


@app.command()
def run(
    config: Annotated[Path, typer.Option(help="Path to ratchet.yaml.")] = Path("ratchet.yaml"),
    suite: Annotated[str, typer.Option(help="Suite to run: dev, heldout or redteam.")] = "dev",
    no_cache: Annotated[bool, typer.Option("--no-cache", help="Ignore saved replies.")] = False,
    json_out: Annotated[
        Path | None, typer.Option("--json", help="Also write the full result as JSON here.")
    ] = None,
    allow_errors: Annotated[
        bool,
        typer.Option("--allow-errors", help="Don't fail the run when the assistant errors."),
    ] = False,
) -> None:
    """Run a suite of test cases against your assistant and score it."""
    from ratchet.runner import render_summary, run_suite

    try:
        cfg = load_config(config)
        cache = None if no_cache else ResponseCache(cfg.root / ".ratchet" / "cache")
        result = run_suite(cfg, suite, cache=cache)
    except (ConfigError, CaseError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(EXIT_CONFIG) from exc

    typer.echo(render_summary(result))
    if json_out:
        json_out.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    if result.failed or result.skipped:
        raise typer.Exit(EXIT_FAILED)
    if result.errored and not allow_errors:
        raise typer.Exit(EXIT_ERRORS)
    raise typer.Exit(EXIT_OK)
