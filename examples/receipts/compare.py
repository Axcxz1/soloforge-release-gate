"""Audit the fixed-response experiments using only the standard library."""
from pathlib import Path
from collections import Counter
import json
import sys

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base))
from usage_audit import Window


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def chat(row):
    fields = {"sentry.op": "gen_ai.chat"}
    for key in ("input", "output", "total"):
        if row[key] is not None:
            fields["gen_ai.usage." + key + "_tokens"] = row[key]
    return fields


def compare(report):
    origins = {"openai": "openai", "agents": "openai_agents",
               "pydantic": "pydantic_ai", "langchain": "langchain"}
    required = {(family, k) for family in origins for k in
                ("normal", "after-return", "after-receipt", "http-503",
                 "503-then-200", "cancel", "no-usage")}
    required |= {("pydantic", k) for k in
                 ("retry-in", "retry-out", "reject-in", "reject-out",
                  "native-retry", "native-fallback")}
    rows = report["rows"]
    require(len(rows) == len(required) and
            {(r["family"], r["case"]) for r in rows} == required, "trial coverage")
    observations = []
    counts = Counter()
    results = {k: Counter() for k in ("chat-error", "extra-http", "receipt")}
    for row in rows:
        key = row["case"]
        require(row["changed"] == [], "observer changed " + key)
        require(row["http"].count(200) == len(row["provider"]), "missing response")
        require(row["http"] and all(s["origin"] == "auto.ai." + origins[row["family"]]
                for s in row["chats"]), "integration")
        if key == "cancel":
            require(row["outcome"] == "CancelledError" and row["http"] == ["cancel"],
                    "cancellation never reached pending request")
        if key == "503-then-200":
            require(row["http"] == [503, 200] and row["outcome"] == "ok", "retry control")
        if key == "http-503":
            require(row["http"] == [503] and row["outcome"] != "ok", "HTTP error control")
        if key.startswith("after-") or key.startswith("reject-"):
            require(row["outcome"] == "CheckedAnswer", "rejection")
        if key in ("normal", "no-usage", "retry-in", "retry-out", "native-retry", "native-fallback"):
            require(row["outcome"] == "ok", "nominal answer")
        if key in ("retry-in", "retry-out", "native-retry", "native-fallback"):
            require(row["provider"] == [14, 22] and row["answer"] == "Metres.", "recovery")
        w = Window()
        for usage in row["provider"]:
            w.usage({"total_tokens": usage})
        w.non_success = row["http"].count(503)
        for s in row["chats"]:
            w.chat(chat(s))
            if s["total"] is not None and s["input"] is not None and s["output"] is not None:
                require(s["total"] == s["input"] + s["output"], "different counting basis")
        v = w.verdict()
        require(v == row["audit"], "observer disagrees with independent fixture")
        # Count completed fixture deliveries separately from mere transport attempts.
        # A red chat without any returned answer does not demonstrate missing usage.
        charges = row["provider"]
        if None in charges:
            oracle = "unknown"
        elif not charges:
            oracle = "no_return"
        else:
            sdk_sum = sum(s["total"] for s in row["chats"] if s["total"] is not None)
            oracle = "difference" if sum(charges) != sdk_sum else "equal"
        counts[oracle] += 1
        flags = {"chat-error": any(s["status"] != "ok" for s in row["chats"]),
                 "extra-http": sum(type(code) is int for code in row["http"]) > len(row["chats"]),
                 "receipt": v["alarm"]}
        for name, candidate in flags.items():
            if oracle in ("unknown", "no_return"):
                results[name][oracle + "_alerts"] += int(candidate)
            elif oracle == "difference":
                results[name]["hit" if candidate else "miss"] += 1
            else:
                results[name]["false_alarm" if candidate else "quiet"] += 1
        observations.append(dict(family=row["family"], case=key, oracle=oracle, alerts=flags))
    return {"coverage": dict(counts), "monitor": {k: dict(v) for k, v in results.items()},
            "observations": observations}


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else base / "fixtures.json"
    evidence = compare(json.loads(path.read_bytes()))
    print(json.dumps({k: v for k, v in evidence.items() if k != "observations"}, indent=2))

