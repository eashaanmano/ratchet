# Ratchet

A release gate and self-improvement loop for chat assistants.

Ratchet runs your assistant against your own test cases and policies on every
pull request, blocks changes that make it worse, and can propose its own
improvements as pull requests that a human reviews. Like a ratchet, the
assistant only moves forward.

**Status: pre-alpha.** See [the design](docs/design/2026-12-20-ratchet-design.md)
and [the v0.1 plan](docs/plans/2026-12-20-v0.1-runner.md).

## License

Apache-2.0
