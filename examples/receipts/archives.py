"""Optional audit of public, previously captured model runs. Never extracts or executes the ZIPs."""
from pathlib import Path
from collections import Counter
import argparse
import json
import sys
import zipfile

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base))
from usage_audit import Window

INDEX = {
    "placement": ["placement/provider.json"],
    "handoff": ["handoff/captures.json"],
    "proposal": ["proposal/captures.json"],
    "turn": ["turn/captures.json"],
    "port": ["port/read/captures.json", "port/native-read/captures.json",
             "port/repaired-read/captures.json", "port/preserved-read/captures.json", "port/stock/cases.json"]
}


def observe(row):
    w = Window()
    statuses = []
    if "projection" in row:
        for r in row["receipts"]:
            w.usage(dict(input_tokens=r["input"], output_tokens=r["output"], total_tokens=r["total"]))
        for s in row["projection"]:
            if s["op"] == "gen_ai.chat":
                statuses.append(s["status"])
                w.chat({"sentry.op": s["op"], "gen_ai.usage.total_tokens": s["total"]})
    else:
        if "reply" in row:
            pairs = [(row["reply"]["usage"], row["reply"]["reported"])]
        else:
            pairs = zip(row["usage"], row["provider_total"], strict=True)
        for (i, o, _), total in pairs:
            w.usage(dict(input_tokens=i, output_tokens=o, total_tokens=total))
        for span in row["spans"]:
            if span["data"]["sentry.op"] == "gen_ai.chat":
                statuses.append(span["status"])
            w.chat(span)
    v = w.verdict()
    return {"outcome": v["result"], "gap": v["delta"], "chat_error": any(x != "ok" for x in statuses),
            "chats": v["chats"], "model_returns": v["responses"], "usage": v["provider_sum"],
            "chat_sum": v["native_sum"], "alert": v["alarm"]}


def summarize(obj):
    rows = obj.get("rows", obj)
    checks = [observe(r) for r in rows.values()]
    counts = Counter(r["outcome"] for r in checks)
    return dict(windows=len(rows), results=dict(counts),
                **{k:sum(a[k] for a in checks if a[k] is not None)
                   for k in ("chats", "model_returns", "usage", "chat_sum", "gap")},
                green_differences=sum(r["alert"] and not r["chat_error"] for r in checks),
                red_differences=sum(r["alert"] and r["chat_error"] for r in checks))


def run(folder):
    result = {}
    for file, traces in INDEX.items():
        src = folder / (file+".zip")
        if not src.is_file():
            continue
        with zipfile.ZipFile(src) as z:
            for path in traces:
                if z.getinfo(path).file_size > 36_000_000:
                    raise ValueError("Unexpected archive size")
                result[path] = summarize(json.loads(z.read(path)))
    if not result:
        raise ValueError("Supply the directory containing at least one public study ZIP.")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    args = ap.parse_args()
    print(json.dumps(run(args.folder), indent=2))

