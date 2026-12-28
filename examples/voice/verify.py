"""Check the two saved histories against each other and against Sentry Explore.
Default: Python 3.11+ standard library. Optional: python verify.py fresh.json
A fresh experiment may not have the same scheduling. Report its actual counts.
"""

from collections import Counter, defaultdict
from pathlib import Path
import hashlib, json, sys

root = Path(__file__).resolve().parent
steps = [
    "1 Tentative",
    "2 Confirmed",
    "3 Session",
    "4 Checkpoint",
    "5 Next model input",
]
names = ["1 Revised", "2 No preview", "3 Unchanged", "4 No memory"]
conditions = [
    [None, True, True],
    [False, True, True],
    [None, False, True],
    [None, True, False],
]
labels = {"I prefer Wednesday.": "Wed", "I prefer Thursday.": "Thu"}


def read(path):
    return json.loads((root / path).read_bytes().decode("utf-8-sig"))


def check(value, note):
    if not value:
        raise ValueError(note)


def read_days(messages):
    return (
        " + ".join(
            labels[t]
            for role, t in messages
            if role in ("human", "user") and t in labels
        )
        or "None"
    )


def num(s):
    return int(s.replace(",", ""))


def table(title):
    return read("cloud/" + title + ".json")["cells"][1:]


def audit(trial, frozen):
    lookup, summary, ledger = {}, defaultdict(Counter), []
    matrix = Counter()
    for row in trial["cases"]:
        seq, name = row["sequence"], row["case"]
        check(seq not in lookup, "Repeated session")
        enabled, changed, memory = row["control"]
        check(row["control"] == conditions[names.index(name)], "Condition drift")
        correct, other = row["confirmed"], row["alternative"]
        check({correct, other} == set(labels), "Unexpected day")
        matrix[(name, correct)] += 1
        check(row["provisional"] == (other if changed else correct), "Preflight drift")
        incoming = row["model_inputs"]
        check(row["graph_calls"] == incoming, "Graph and model input disagree")
        check(
            incoming[-1][-1] == ["human", "What was my confirmed day?"],
            "Missing follow-up",
        )
        check(row["visible"][:2] == row["session_before"], "History changed")
        check(
            row["session_before"]
            == [["user", correct], ["assistant", "Read: " + correct]],
            "Session mismatch",
        )
        check(memory == (row["saved_before"] is not None), "Checkpoint availability")
        values = [
            labels[row["provisional"]],
            labels[correct],
            read_days(row["session_before"]),
            read_days(row["saved_before"]) if memory else None,
            read_days(incoming[-1]),
        ]
        observations = {k: v for k, v in zip(steps, values) if v is not None}
        lookup[seq] = observations
        other_present = [int(labels[other] in (v or "").split(" + ")) for v in values]
        reported = {
            "check.session": other_present[2],
            "check.next": other_present[4],
            "check.confirmed": int(labels[correct] in values[4].split(" + ")),
            "check.calls": len(incoming),
        }
        if memory:
            reported["check.saved"] = other_present[3]
        check(reported == row["measures"], "Wrong summary for " + str(seq))
        summary[name].update(reported)
        summary[name]["n"] += 1
        ledger.append(dict(sequence=seq, group=name, days=values, other=labels[other]))
    check(set(lookup) == set(range(872401, 872417)), "Unexpected set of session IDs")
    check(
        matrix == Counter({(n, k): 2 for n in names for k in labels}),
        "Unbalanced groups",
    )
    if frozen:
        cloud = {}
        for part in [1, 2]:
            for _, seq, step, day, n in table("voice-rows-" + str(part)):
                key = num(seq), step
                check(
                    num(n) == 1 and key not in cloud, "A span is missing or duplicated"
                )
                cloud[key] = day
        check(
            cloud == {(seq, k): v for seq, r in lookup.items() for k, v in r.items()},
            "Sentry Explore and raw inputs disagree",
        )
        snapshots = read("sdk.json")
        check(
            len(snapshots) == 16 and set(lookup) == {i["sequence"] for i in snapshots},
            "SDK set mismatch",
        )
        check(
            sum(len(r["spans"]) for r in snapshots) == trial["span_count"],
            "SDK count mismatch",
        )
        cases = {r["sequence"]: r for r in trial["cases"]}
        for run in snapshots:
            key = run["sequence"]
            fields = [s["fields"] for s in run["spans"]]
            check(all(s["check.sequence"] == key for s in fields), "SDK session drift")
            views = [
                (s["voice.step"], s["voice.days"])
                for s in fields
                if s["sentry.op"] == "voice.observe"
            ]
            check(
                len(views) == len(lookup[key]) and dict(views) == lookup[key],
                "SDK and observed days disagree",
            )
            (comparison,) = [s for s in fields if s["sentry.op"] == "voice.compare"]
            check(
                all(comparison[k] == v for k, v in cases[key]["measures"].items()),
                "SDK summary drift",
            )
        for n, query in [(872401, "voice-day"), (872402, "voice-no-preview")]:
            check(
                sorted((s, d, num(c)) for _, s, d, c in table(query))
                == sorted((s, d, 1) for s, d in lookup[n].items()),
                "Single-session check failed",
            )
        rows = table("voice-groups")
        check(
            len(rows) == 4 and set(r[1] for r in rows) == set(names), "Missing groups"
        )
        for _, name, count, hist, saved, next_input in rows:
            group = summary[name]
            check(
                [num(count), num(hist), num(next_input)]
                == [group["n"], group["check.session"], group["check.next"]],
                "Explore summary disagreement",
            )
            check(
                num(saved) == group["check.saved"]
                if "check.saved" in group
                else saved == "(no value)",
                "Missing and zero must not be conflated",
            )
        print(
            f"Explore matches all {len(cloud)} observed rows, four groups and both featured sessions."
        )
    for name in names:
        s = summary[name]
        print(
            f"{name}: retained the other day in session {s['check.session']}, "
            f"checkpoint {s.get('check.saved', 'N/A')}, next input {s['check.next']} of {s['n']}."
        )
    return ledger


if __name__ == "__main__":
    for row in (root / "SHA256SUMS").read_text(encoding="utf8").splitlines():
        digest, filename = row.split("  ", 1)
        check(
            hashlib.sha256((root / filename).read_bytes()).hexdigest() == digest,
            "File changed: " + filename,
        )
    fresh = len(sys.argv) > 1
    if fresh:
        p = Path(sys.argv[1]).read_bytes()
        trial = json.loads(
            p.decode(
                "utf-16" if p.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            )
        )
        print("Fresh run. No cloud data are attributed to it.")
    else:
        trial = read("sessions.json")
    audit(trial, not fresh)
