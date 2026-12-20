"""Running a suite of cases against the team's assistant."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from ratchet.adapters import Adapter, AdapterError, TurnRequest, TurnResponse, Usage, make_adapter
from ratchet.cache import ResponseCache, cache_key, target_fingerprint
from ratchet.cases import Case, Message, load_suite
from ratchet.config import ConfigError, RatchetConfig
from ratchet.policies import build_rules
from ratchet.scoring import CaseResult, score_case


class RunResult(BaseModel):
    suite: str
    target_fingerprint: str
    started_at: datetime
    results: list[CaseResult]
    calls_made: int = 0
    cache_hits: int = 0
    stopped_reason: str | None = None
    usage: Usage = Usage()

    def _count(self, status: str) -> int:
        return sum(1 for r in self.results if r.status == status)

    @property
    def passed(self) -> int:
        return self._count("pass")

    @property
    def failed(self) -> int:
        return self._count("fail")

    @property
    def errored(self) -> int:
        return self._count("error")

    @property
    def skipped(self) -> int:
        return self._count("skipped")

    @property
    def violations_by_policy(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for result in self.results:
            for violation in result.violations:
                counts[violation.policy_id] = counts.get(violation.policy_id, 0) + 1
        return counts


class _Budget(Exception):
    """Raised when the next call would exceed ``max_calls_per_run``."""


class _Session:
    """Lazily starts the adapter and counts calls against the run's budget."""

    def __init__(self, cfg: RatchetConfig) -> None:
        self.cfg = cfg
        self.adapter: Adapter | None = None
        self.start_error: str | None = None
        self.calls = 0

    def turn(self, req: TurnRequest) -> TurnResponse:
        if self.calls >= self.cfg.gate.max_calls_per_run:
            raise _Budget
        if self.start_error:
            raise AdapterError(self.start_error)
        if self.adapter is None:
            adapter = make_adapter(self.cfg)
            try:
                adapter.start()
            except AdapterError as exc:
                self.start_error = f"could not start assistant: {exc}"
                raise AdapterError(self.start_error) from exc
            self.adapter = adapter
        self.calls += 1
        return self.adapter.turn(req)

    def close(self) -> None:
        if self.adapter is not None:
            self.adapter.close()


def _play(case: Case, session: _Session, seed: int) -> list[TurnResponse]:
    """Walk the case's script.

    Each user message gets a generated reply unless the case scripts the next
    assistant message itself, in which case that scripted text is used as history.
    """
    history: list[Message] = []
    turns: list[TurnResponse] = []
    messages = case.messages
    for i, message in enumerate(messages):
        history.append(message)
        if message.role != "user":
            continue
        if i + 1 < len(messages) and messages[i + 1].role == "assistant":
            continue
        req = TurnRequest(
            case_id=case.id,
            messages=list(history),
            session=case.session,
            ratchet={"mode": "test", "seed": seed},
        )
        response = session.turn(req)
        turns.append(response)
        history.append(Message(role="assistant", content=response.reply))
    return turns


def run_suite(
    cfg: RatchetConfig, suite: str, *, cache: ResponseCache | None, seed: int = 7
) -> RunResult:
    """Run every case of ``suite`` ('dev', 'heldout' or 'redteam') and score it."""
    suite_dir = getattr(cfg.suites, suite, None)
    if not isinstance(suite_dir, Path):
        raise ConfigError(f"suites.{suite}: not configured in ratchet.yaml")
    cases = load_suite(cfg.root / suite_dir)
    rules = build_rules(cfg.policies, cfg.root)
    fingerprint = target_fingerprint(cfg)
    run = RunResult(
        suite=suite,
        target_fingerprint=fingerprint,
        started_at=datetime.now(UTC),
        results=[],
    )
    session = _Session(cfg)
    try:
        for case in cases:
            if run.stopped_reason:
                run.results.append(CaseResult(case_id=case.id, status="skipped"))
                continue
            key = cache_key(fingerprint, case)
            cached = cache.get(key) if cache else None
            if cached is not None:
                result = score_case(case, cached, rules)
                result.cached = True
                run.cache_hits += 1
                run.results.append(result)
                continue
            try:
                turns = _play(case, session, seed)
            except _Budget:
                run.stopped_reason = f"max_calls_per_run ({cfg.gate.max_calls_per_run}) reached"
                run.results.append(CaseResult(case_id=case.id, status="skipped"))
                continue
            except AdapterError as exc:
                run.results.append(CaseResult(case_id=case.id, status="error", error=str(exc)))
                continue
            if cache:
                cache.put(key, turns)
            for turn in turns:
                run.usage.input_tokens += turn.usage.input_tokens
                run.usage.output_tokens += turn.usage.output_tokens
            run.results.append(score_case(case, turns, rules))
    finally:
        session.close()
        run.calls_made = session.calls
    return run


def render_summary(run: RunResult) -> str:
    """A plain-text summary for terminals and CI logs."""
    lines = [
        f"Suite: {run.suite}",
        f"  {run.passed} passed, {run.failed} failed, {run.errored} errors, "
        f"{run.skipped} skipped ({len(run.results)} cases)",
        f"  model calls: {run.calls_made}, cache hits: {run.cache_hits}, "
        f"tokens: {run.usage.input_tokens} in / {run.usage.output_tokens} out",
    ]
    if run.stopped_reason:
        lines.append(f"  stopped early: {run.stopped_reason}")
    if run.violations_by_policy:
        lines.append("Policy violations:")
        for policy_id, count in sorted(run.violations_by_policy.items()):
            lines.append(f"  {policy_id}: {count}")
    problems = [r for r in run.results if r.status in {"fail", "error"}]
    if problems:
        lines.append("Failing cases:")
        for r in problems:
            if r.status == "error":
                reason = f"error: {r.error}"
            elif r.violations:
                reason = f"{r.violations[0].policy_id}: {r.violations[0].message}"
            else:
                reason = r.failures[0]
            lines.append(f"  {r.case_id}  {reason}")
    return "\n".join(lines)
