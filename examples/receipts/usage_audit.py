"""Compare one isolated CI window of provider receipts with Sentry chat usage.

No SDK dependency. No changes to native fields. The counts are input plus
output, cache already included. Only compare windows with the same accounting
basis, requests, sample rate and chat operations. This is a measurement alarm,
never an instruction to retry, release, or reject a user's work.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Mapping


def _number(n):
    return type(n) is int and n >= 0


def _amount(input_count, output_count, total):
    if input_count is None and output_count is None:
        return total if _number(total) else None
    if not _number(input_count) or not _number(output_count):
        return None
    amount = input_count + output_count
    if total is not None and (not _number(total) or total != amount):
        return None
    return amount


def _read(record, key):
    if isinstance(record, Mapping):
        return record.get(key)
    return getattr(record, key, None)


def _field(row, key):
    v = row.get(key)
    return v["value"] if isinstance(v, dict) and "value" in v else v


@dataclass
class Window:
    """One fresh object per test. Supply either usage() or the HTTP hook, once.

    The generic usage() method only needs numeric fields. It accepts typed
    model receipts and dictionaries. chat() takes flat attributes or a raw
    Sentry span item with typed attributes. Calls can arrive in either order.
    """
    observed: list[int | None] = field(default_factory=list)
    reported: list[int | None] = field(default_factory=list)
    incomplete: list[str] = field(default_factory=list)
    non_success: int = 0
    total_fields: int = 0
    missing_chats: int = 0

    def usage(self, usage):
        amount = _amount(
            _read(usage, "prompt_tokens") if _read(usage, "prompt_tokens") is not None
            else _read(usage, "input_tokens"),
            _read(usage, "completion_tokens") if _read(usage, "completion_tokens") is not None
            else _read(usage, "output_tokens"),
            _read(usage, "total_tokens"),
        )
        # All-zero replies also occur as library defaults when no receipt exists.
        self.observed.append(amount if amount else None)

    def chat(self, span):
        row = span.get("attributes", span.get("data", span))
        if _field(row, "sentry.op") != "gen_ai.chat":
            return
        fields = [_field(row, "gen_ai.usage." + name + "_tokens")
                  for name in ("input", "output", "total")]
        if all(v is None for v in fields):
            self.missing_chats += 1
            self.reported.append(None)
            return
        amount = _amount(*fields)
        if amount is None:
            self.incomplete.append("native token basis")
        if _number(fields[2]):
            self.total_fields += 1
        self.reported.append(amount)

    def partial(self):
        self.incomplete.append("partial response")

    async def buffered_chat(self, response):
        """Optional response hook for a dedicated, buffered Chat Completions CI client.

        Reads JSON into memory only on this path. It retains numeric counts,
        never messages. It skips SSE without draining it. Pass completed stream
        receipts explicitly in a separate window instead. Never combine two
        observers of the same response.
        """
        request = response.request
        if request.method != "POST" or not request.url.path.rstrip("/").endswith("/chat/completions"):
            return
        if not 200 <= response.status_code < 300:
            self.non_success += 1
            return
        media = response.headers.get("content-type", "").split(";")[0].strip().lower()
        if media != "application/json":
            self.incomplete.append("unobserved media")
            return
        try:
            await response.aread()
            self.usage(response.json().get("usage"))
        except (ValueError, UnicodeError, TypeError, AttributeError):
            self.incomplete.append("invalid receipt")

    def verdict(self):
        left = sum(n for n in self.observed if n is not None)
        right = sum(n for n in self.reported if n is not None)
        reason = sorted(set(self.incomplete))
        if any(n is None for n in self.observed):
            reason.append("unavailable provider usage")
        if reason:
            state = "unknown"
        elif not self.observed:
            state = "no_receipt"
        elif not self.reported:
            state = "no_chat"
        elif left > right:
            state = "short"
        elif left < right:
            state = "over"
        else:
            state = "equal"
        return {
            "result": state,
            "alarm": state in ("short", "over"),
            "provider_sum": left if self.observed and not reason else None,
            "native_sum": right,
            "delta": left-right if state in ("short", "over", "equal") else None,
            "responses": len(self.observed), "chats": len(self.reported),
            "no_fields": self.missing_chats, "total_fields": self.total_fields,
            "non_success": self.non_success,
            "reason": reason,
        }


def read_capture(path):
    """Minimal input contract: {receipts: [usage, ...], spans: [span, ...]}."""
    with open(path, "rb") as f:
        capture = json.load(f)
    w = Window()
    for usage in capture["receipts"]:
        w.usage(usage)
    for s in capture["spans"]:
        w.chat(s)
    if capture.get("partial"):
        w.partial()
    return w.verdict()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Check one CI case. Only print usage metrics.")
    ap.add_argument("capture")
    ap.add_argument("--assert-balanced", action="store_true",
                    help="Exit 1 on mismatch, 2 on insufficient evidence.")
    args = ap.parse_args()
    v = read_capture(args.capture)
    print(json.dumps(v, sort_keys=True))
    if args.assert_balanced:
        raise SystemExit(1 if v["alarm"] else 0 if v["result"] == "equal" else 2)

