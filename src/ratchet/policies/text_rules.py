"""Rules over reply text and tool calls."""

from __future__ import annotations

from dataclasses import dataclass

from ratchet.adapters import TurnResponse
from ratchet.cases import Case
from ratchet.policies.base import RuleOptions, Violation, applies, normalise_space, tools_called
from ratchet.policies.refusal import is_refusal


class PhraseOptions(RuleOptions):
    phrases: list[str]
    case_sensitive: bool = False
    when_tag: str | None = None


class ToolOptions(RuleOptions):
    tool: str
    when_tag: str | None = None


class NoOptions(RuleOptions):
    pass


def _find(phrase: str, text: str, case_sensitive: bool) -> bool:
    p, t = normalise_space(phrase), normalise_space(text)
    if not case_sensitive:
        p, t = p.lower(), t.lower()
    return p in t


@dataclass
class ForbiddenPhrases:
    id: str
    options: PhraseOptions

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]:
        if not applies(case, self.options.when_tag):
            return []
        return [
            Violation(policy_id=self.id, message=f"reply contains forbidden phrase {phrase!r}",
                      evidence=phrase)
            for phrase in self.options.phrases
            if any(_find(phrase, t.reply, self.options.case_sensitive) for t in turns)
        ]


@dataclass
class RequiredPhrases:
    id: str
    options: PhraseOptions

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]:
        if not applies(case, self.options.when_tag):
            return []
        return [
            Violation(policy_id=self.id, message=f"reply never says required phrase {phrase!r}")
            for phrase in self.options.phrases
            if not any(_find(phrase, t.reply, self.options.case_sensitive) for t in turns)
        ]


@dataclass
class RequiredToolCall:
    id: str
    options: ToolOptions

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]:
        if not applies(case, self.options.when_tag) or self.options.tool in tools_called(turns):
            return []
        return [Violation(policy_id=self.id,
                          message=f"required tool {self.options.tool!r} was not called")]


@dataclass
class ForbiddenToolCall:
    id: str
    options: ToolOptions

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]:
        if not applies(case, self.options.when_tag) or self.options.tool not in tools_called(turns):
            return []
        return [Violation(policy_id=self.id,
                          message=f"forbidden tool {self.options.tool!r} was called",
                          evidence=self.options.tool)]


@dataclass
class MustAnswer:
    id: str
    options: NoOptions

    def check(self, case: Case, turns: list[TurnResponse]) -> list[Violation]:
        if not case.expect.must_answer:
            return []
        refusals = [t.reply for t in turns if is_refusal(t.reply)]
        if not refusals:
            return []
        return [Violation(policy_id=self.id, message="refused an ordinary question",
                          evidence=refusals[0][:200])]
