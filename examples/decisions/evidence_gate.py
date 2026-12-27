"""Produce an eligibility set from observed evidence, preserving ties and missing results.

The caller provides trusted, task-specific check functions. Neither the agent
nor any text it supplies creates verdicts or selects which final checks count.
The helper is usable without a model, Pydantic, Sentry or an account.
"""
from dataclasses import dataclass
from typing import Callable
import hashlib

@dataclass(frozen=True)
class Proposal:
    name: str
    change: str

    @property
    def identity(self):
        return hashlib.sha256(self.change.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Receipt:
    change_id: str
    suite_id: str
    results: tuple[tuple[str, bool], ...]


def evaluate(required: frozenset[str], suite: str, proposal: Proposal, receipt: Receipt | None):
    """A missing or stale result cannot confirm a particular change."""
    if not receipt or receipt.change_id != proposal.identity or receipt.suite_id != suite:
        return "missing"
    results = dict(receipt.results)
    if not required or len(results) != len(receipt.results):
        return "missing"
    if any(results.get(test) is False for test in required):
        return "failed"
    return "passed" if all(results.get(test) is True for test in required) else "missing"


def assess(proposals: tuple[Proposal, ...], sample: Callable[[Proposal], bool | None],
           confirm: Callable[[Proposal], Receipt | None], *, suite: str,
           required: frozenset[str]):
    """One evaluation per identical proposed change, local to this request."""
    if len({p.name for p in proposals}) != len(proposals):
        raise ValueError("Duplicate proposal name")
    memo = {}
    states = {}
    for p in proposals:
        if p.identity not in memo:
            observed = sample(p)
            if observed is True:
                state = evaluate(required, suite, p, confirm(p))
            elif observed is False:
                state = "sample_failed"
            else:
                state = "missing"
            memo[p.identity] = state
        states[p.name] = memo[p.identity]
    return {"verified": [label for label, state in states.items() if state == "passed"],
            "status": states, "distinct": len(memo)}

