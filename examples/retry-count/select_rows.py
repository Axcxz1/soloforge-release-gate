"""Turn a visible Sentry result into audit order. Standard library, no external calls.

For the recorded experiment the first column is a public numeric job ID. For
other projects provide per-chat CSV with case, status and retry.returned. A
case key should be local to a review, not a personal or authentication ID.
"""
from pathlib import Path
import argparse, json, csv, hashlib, re, sys
root=Path(__file__).resolve().parent


def need(ok,note):
    if not ok:raise ValueError(note)


def inspect_export(path,key="case"):
    selected=set();unknown=0;yes=0;seen=set()
    with path.open(encoding='utf-8-sig',newline='')as f:
        obj=csv.DictReader(f)
        for row in obj:
            name=(row.get(key) or "").strip()
            n=row.get("retry.returned") or row.get("tags[retry.returned,number]") or ""
            state=row.get("span.status")or row.get("status")
            if not name or not state or not n.isdecimal():
                unknown+=1
                continue
            seen.add(name)
            if state.lower()=="ok" and int(n)>1:
                yes+=1
                selected.add(name)
    return {"cases":len(seen),"positive_chats":yes,"flagged":sorted(selected),"unusable_rows":unknown}


def select_visible(data, frozen):
    need(data["scope"]==frozen["scope"],"unexpected cohort")
    query=data["queries"]["discovery"]
    need(query["expression"]==frozen["candidate"],"unexpected filter")
    need(query["fields"]==[frozen["key"]],"unexpected grouping")
    need(query["aggregates"]==["count(span.duration)","sum(tags[retry.returned,number])"],"unexpected sums")
    need(not query.get("warnings"),"investigate sampling")
    selected=[];chats=0;calls=0
    for row in query["rows"]:
        k,count,count_ok=[int(str(v).replace(",","")) for v in row]
        need(k not in selected and count>=1 and count_ok>=count*2,"ambiguous return group")
        selected.append(k);chats+=count;calls+=count_ok
    return dict(query=frozen["scope"]+' '+frozen["candidate"],group=frozen["key"],
        ids=sorted(selected),cases=len(selected),hits=chats,returns=calls)


def disposition(primary,last):
    if primary and not last:return "test earlier answer"
    if not primary and last:return "recovery"
    return "both meet the slice" if last else "neither meets the slice"


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument("--csv",type=Path)
    ap.add_argument("--key",default="case")
    ap.add_argument("--recorded",type=Path,default=root/'selection.json')
    ap.add_argument("--signals",type=Path,default=root.parent/'lab/signals.json')
    opts=ap.parse_args()
    if opts.csv:
        report=inspect_export(opts.csv,opts.key)
    else:
        report=select_visible(json.loads(opts.recorded.read_bytes()),json.loads(opts.signals.read_bytes()))
    print(json.dumps(report,sort_keys=True,indent=2))

