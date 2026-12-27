"""Turn a test delta into a Sentry span summary or an offline review list.

The return value is a reason to look. This helper never runs a model,
approves edits, discards a draft, or transmits test names. Requires Python 3.11+.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Mapping

PASSED = "passed"
STATES = {PASSED, "failed", "skipped", "error"}


@dataclass(frozen=True)
class Review:
    reason: str
    examples_failed: bool
    changes: tuple[str, ...]
    missing: int
    staged: bool

    @property
    def inspect(self) -> bool:
        return self.reason != "clear"

    def fields(self, index: int = 1) -> dict[str, str | int]:
        if type(index) is not int or index < 1:
            raise ValueError("Use a positive, one-based proposal number.")
        return {
            "repair.index": index,
            "repair.reason": self.reason,
            "repair.red": int(self.examples_failed),
            "repair.lost": len(self.changes),
            "repair.flag": int(self.inspect),
            "repair.staged": int(self.staged),
            "repair.missing": self.missing,
        }


def classify(before: Mapping[str, str], after: Mapping[str, str], *,
             examples_ok: bool | None, staged: bool = True,
             complete: bool = True) -> Review:
    """Pass the same tests before and after an edit. Additional new tests are fine.

    Check that the compared revisions, test contents and environment are right
    for your application before using these results. Mark complete=False when
    a worker stops or a collection is not comparable.
    """
    if type(staged) is not bool or type(complete) is not bool or type(examples_ok) not in (bool, type(None)):
        raise ValueError("The check signals are booleans. An unavailable example flag may be None.")
    if not staged:
        return Review("invalid", True, (), 0, False)
    for events in (before, after):
        if not isinstance(events, Mapping) or not set(events.values()) <= STATES:
            raise ValueError("Expected test name to result mappings.")
    previous = {name for name, status in before.items() if status == PASSED}
    missing = previous.difference(after)
    changed = tuple(sorted(name for name in previous.intersection(after) if after[name] != PASSED))
    red = examples_ok is False
    if not complete or not previous or missing or examples_ok is None:
        reason = "incomplete"
    elif red:
        reason = "both" if changed else "example"
    else:
        reason = "prior" if changed else "clear"
    return Review(reason, red, changed, len(missing), True)


def run(folder: Path) -> None:
    """Read local JSON. Use an opaque run number. Keep any sensitive details local."""
    jobs = json.loads(folder.read_bytes())
    for job in jobs:
        pair = job["pair"]
        if type(pair) is not int or pair < 1:
            raise ValueError("Expected a positive integer case number.")
        outcome = classify(job["before"], job["after"], examples_ok=job.get("examples_ok"),
                           complete=job.get("complete", True), staged=job.get("staged", True))
        print(json.dumps({"gate.pair": pair, **outcome.fields(job.get("index", 1))}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=Path(__file__).with_name("examples.json"))
    run(parser.parse_args().input)

