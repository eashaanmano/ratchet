# Ratchet

A release gate and self-improvement loop for chat assistants.

Ratchet runs your assistant against your own test cases and policies on every
pull request, blocks changes that make it worse, and can propose its own
improvements as pull requests that a human reviews. Like a ratchet, the
assistant only moves forward.

**Status: v0.1 (pre-alpha).** `ratchet run` works today. The pull-request gate
(v0.2) and the self-improvement loop (v0.3) are next. See
[the design](docs/design/2026-12-20-ratchet-design.md).

## Quickstart

```powershell
git clone https://github.com/eashaanmano/ratchet
cd ratchet
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
ratchet run --config examples/support-desk/ratchet.yaml --suite dev
```

This runs the bundled [example support assistant](examples/support-desk/)
offline against 15 test cases and 6 policies.

## Using it on your own assistant

1. Expose your assistant to Ratchet: a Python function
   `respond(request: dict) -> dict`, or any command that reads one JSON request
   per line on stdin and writes one JSON response per line.
2. Write `ratchet.yaml`: how to call it, which files the improver may edit,
   your policies, your test suites.
3. Write test cases as YAML under your suite folder.
4. `ratchet run --suite dev`.

Built-in policy rules: `forbidden_phrases`, `required_phrases`,
`required_tool_call`, `forbidden_tool_call`, `pii_leak`, `must_answer`,
`fact_match`, and `python` for your own checks.

## License

Apache-2.0
