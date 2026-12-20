"""Command-line interface for Ratchet."""

from typing import Annotated

import typer

from ratchet import __version__

app = typer.Typer(
    help="Release gate and self-improvement loop for chat assistants.",
    no_args_is_help=True,
)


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
