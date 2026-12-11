"""Deterministic, role-filtered policy assistant.

This is a safe demo seam, not a connected model: answers are chosen from a
small fixed corpus. Authorization filtering happens *before* ranking, so a
role never sees (or can be answered from) chunks it is not allowed to read.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .authz import EMPLOYEE, HR, MANAGER, PAYROLL, ROLES


@dataclass(frozen=True)
class Chunk:
    source_id: str
    title: str
    version: str
    text: str
    allowed_roles: frozenset[str]

    @property
    def label(self) -> str:
        return f"{self.title} · {self.version}"


@dataclass(frozen=True)
class Answer:
    text: str
    sources: tuple[str, ...]
    grounded: bool
    provider: str = "Deterministic demo provider"
    safe_mode: bool = True


_ALL = frozenset(ROLES)

CORPUS: tuple[Chunk, ...] = (
    Chunk(
        "leave-policy",
        "Leave policy",
        "v3.2",
        "A leave request moves to Approved only after PeopleCore checks the available balance, "
        "overlapping approved requests, and that the approver is HR or the employee's manager. "
        "Nobody can approve their own request.",
        _ALL,
    ),
    Chunk(
        "attendance-policy",
        "Attendance policy",
        "v2.1",
        "Attendance exceptions such as a missing clock-out are reviewed by the employee's manager "
        "or HR. Reviewing records who reviewed it and when; the original clock events are never edited.",
        _ALL,
    ),
    Chunk(
        "payroll-rules",
        "Payroll run rules",
        "v1.4",
        "Payroll uses a period snapshot hashed with the rule version, so the same payslip can be "
        "reproduced later. Opening review twice is safe. Once a snapshot exists, changed inputs are "
        "corrected through an adjustment, not a silent edit.",
        frozenset({HR, PAYROLL}),
    ),
    Chunk(
        "lifecycle",
        "Employee lifecycle states",
        "v1.1",
        "Employees move through Onboarding, Active, On leave, and Offboarded. Status changes are "
        "recorded in the audit log with the actor and time.",
        frozenset({HR, MANAGER}),
    ),
    Chunk(
        "performance-cycle",
        "Performance review cycle",
        "v2.0",
        "Each cycle collects goals, manager feedback, and a final acknowledgement from the employee. "
        "Managers see their direct reports; employees see their own review.",
        _ALL,
    ),
    Chunk(
        "payslip-access",
        "Payslip access",
        "v1.0",
        "Employees can view their own payslip. Payroll specialists and HR can view all payslips. "
        "Managers cannot see their team's pay.",
        _ALL,
    ),
)

_STOPWORDS = frozenset(
    "a an the is are was were be been do does did how what when where why who which can could "
    "should would i my me we our you your to of in on for and or it its this that with as at by".split()
)


def _terms(text: str) -> set[str]:
    return {w for w in re.findall(r"[\w']+", text.lower()) if w not in _STOPWORDS}


def filter_authorized(chunks: tuple[Chunk, ...] | list[Chunk], role: str) -> list[Chunk]:
    return [c for c in chunks if role in c.allowed_roles]


def rerank(query: str, chunks: list[Chunk]) -> list[tuple[float, Chunk]]:
    terms = _terms(query)
    scored = []
    for chunk in chunks:
        haystack = _terms(chunk.title + " " + chunk.text)
        score = len(terms & haystack) / len(terms) if terms else 0.0
        scored.append((score, chunk))
    return sorted(scored, key=lambda pair: pair[0], reverse=True)


def ask(query: str, role: str) -> Answer:
    allowed = filter_authorized(CORPUS, role)
    ranked = [pair for pair in rerank(query, allowed) if pair[0] > 0]
    if not ranked:
        return Answer(
            "I can't find that in the sources available to your role. Try asking about leave, "
            "attendance, performance reviews, or payslip access.",
            (),
            grounded=False,
        )
    best = ranked[0][1]
    return Answer(best.text, (best.label,), grounded=True)
