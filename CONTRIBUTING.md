# Contributing

## Development setup

PowerShell (Windows):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

bash (macOS/Linux):

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Checks

```
ruff check .
mypy
pytest
```

All three run in CI on Windows, macOS and Linux for every pull request.

## Workflow

Each change starts as an issue, is built on a branch named `<type>/<slug>`
(for example `feat/config`), and lands through a pull request that closes the
issue. Fixes from review go in as new commits on the same pull request.
