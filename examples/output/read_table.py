"""Compare one decision and at most one queue receipt per job in a Sentry Explore view.

Python 3.11+. Read-only. This program never retries a job, writes to a DB or fetches anything.
Input is the table projected by the demo (see README.md). Use one study arm, one environment,
a fixed list of jobs and a time window covering the entire run. Counts alone are insufficient.
Identifiers 1 and 2 refer to stable patch identities in this exercise. 3 means the two together.
"""
from collections import Counter,defaultdict
from dataclasses import dataclass,asdict
import json,re,sys
from pathlib import Path

@dataclass(frozen=True)
class Finding:
    job: int
    state: str
    accepted: int|None
    observed: int|None
    reason: str

def number(value):
    if value is None or value=='(no value)':return None
    if type(value)is int:return value
    if isinstance(value,str)and re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)',value):
        return int(value.replace(',',''))
    raise ValueError('unexpected numerical format')

def audit(table,jobs):
    required=set(map(int,jobs))
    if not required or len(required)!=len(jobs):raise ValueError('provide a distinct expected job list')
    if table['columns']!=['check.job','count(spans)','sum(check.result)','sum(out.lane)']:
        raise ValueError('unexpected columns')
    index=defaultdict(list)
    for raw in table['rows']:
        if len(raw)!=4:raise ValueError('row width')
        job=number(raw[0])
        if job not in required:raise ValueError('unexpected job or contaminated query')
        index[job].append(raw[1:])
    for job in sorted(required):
        if len(index[job])!=1:
            yield Finding(job,'unknown',None,None,'missing or repeated group')
            continue
        try:n,accepted,observed=map(number,index[job][0])
        except ValueError:
            yield Finding(job,'unknown',None,None,'ambiguous number')
            continue
        if accepted not in (0,1,2,3) or not n:
            yield Finding(job,'unknown',accepted,observed,'decision unavailable')
        elif n==1 and observed is None:
            if accepted==0:
                yield Finding(job,'consistent',0,None,'hold with no observed write')
            else:
                yield Finding(job,'unknown',accepted,None,'missing commit evidence')
        elif n!=2 or observed not in (1,2,3):
            yield Finding(job,'investigate',accepted,None,'unexpected multiplicity or incomplete fields')
        elif accepted!=observed:
            why='write on hold'if accepted==0 else 'different patch'
            yield Finding(job,'investigate',accepted,observed,why)
        else:
            yield Finding(job,'consistent',accepted,observed,'one matching marker')

def check():
    base=Path(__file__).resolve().parent
    folder=base/'tables'
    jobs=json.loads((base/'jobs.json').read_text(encoding='utf8'))
    names=sys.argv[1:]or['key-all','after-early','after-all','again-all']
    for name in names:
        tab=json.loads((folder/(name+'.json')).read_bytes())
        rows=list(audit(tab,jobs))
        print(name,dict(Counter(r.state for r in rows)))
        for r in rows:
            if r.reason=='different patch' or r.state=='unknown':
                print(' ',r.job,r.reason,'accepted',r.accepted,'observed',r.observed)
if __name__=='__main__':check()
