"""Extend the offline five-case control using only a capability list argument."""
from pathlib import Path
import sys,asyncio,json,collections
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/'control'),str(here.parents[1]/'control'),str(here.parents[1]/'lab')]
import where
from second_answer import RejectedAnswers
import inspect

# Compare events the experiment measures. First import can add subprocess
# startup telemetry unrelated to the request, particularly on Windows.
def evidence(spans):
    by_id={r["span_id"]:r for r in spans}
    def point(s):
        data={k:v["value"] for k,v in s["attributes"].items()}
        op=data.get("sentry.op","")
        if not op.startswith(("gen_ai.","review.")) and op!="http.client":return None
        return (op,s.get("status"),data.get("locate.step"),data.get("gen_ai.tool.name"),
                data.get("http.response.status_code"),data.get("receipt.rejected"))
    observed=collections.Counter()
    outside=collections.Counter()
    for frame in spans:
        if point(frame) is None:
            outside[frame["attributes"].get("sentry.op",{}).get("value","other")]+=1
            continue
        lineage=[]
        node=frame
        while node is not None:
            if point(node) is not None:lineage.append(point(node))
            node=by_id.get(node.get("parent_span_id"))
        observed[tuple(lineage)]+=1
    return observed,outside


def compare_paths(*runs):
    snapshots=[evidence(items) for items in runs]
    if any(events!=snapshots[0][0]for events,_ in snapshots[1:]):
        raise ValueError("Chat, tool, HTTP or review events differ. Inspect their parent links.")
    outside=[sum(n.values())for _,n in snapshots]
    if any(outside):
        print("Outside this comparison: additional runtime spans per run",outside,file=sys.stderr)


def records(spans):
    def fields(s):return {k:v["value"]for k,v in s["attributes"].items() if k != "sentry.segment.id"}
    return [fields(s)for s in spans if fields(s)['sentry.op']=='gen_ai.chat']

async def collect():
    where.socket.socket.connect=where.socket.socket.connect_ex=where.socket.create_connection=where.offline
    exports={};proof={}
    for label,redo in [('A',2),('B',3),('C',1),('D',0),('E',-1)]:
        baseline,normal=await where.experiment(redo,label,False)
        sample,raw=await where.experiment(redo,label,True)
        assert dict(sample,counter=[None]*3)==baseline
        source=inspect.getsource(where.experiment)
        assert source.count('capabilities=[retry]')==1
        amended=source.replace('capabilities=[retry]','capabilities=[retry,RejectedAnswers()]')
        ns={**vars(where),'RejectedAnswers':RejectedAnswers}
        exec(compile(amended,'new_example.py','exec'),ns)
        on,logged=await ns['experiment'](redo,label,True)
        bare,unmetered=await ns['experiment'](redo,label,False)
        assert baseline==bare and sample==on
        a,b=records(raw),records(logged)
        c,d=records(normal),records(unmetered)
        def reduced(y):return [{k:v for k,v in r.items()if not k.startswith('recheck.')}for r in y]
        assert a==reduced(b) and c==reduced(d),[(k)for i,j in zip(a,reduced(b))for k in i.keys()|j.keys()if i.get(k)!=j.get(k)]
        compare_paths(raw,logged,normal,unmetered)
        out=[]
        for view in [b,d]:
            truth=[n['locate.step']for n in on['receipts']if n['receipt.rejected']]
            assert [s['recheck.step']for s in view]==[1,2,3]
            assert [s['recheck.step']for s in view if s['recheck.rejected']]==truth
            out.append([[(k,v)for k,v in sorted(s.items())if k.startswith('recheck.')]for s in view])
        assert out[0]==out[1]
        exports[label]=logged
        proof[label]=dict(case=sample,rows=[dict(row)for row in out[0]],invocations=4)
    return proof,exports

if __name__=='__main__':
    x,_=asyncio.run(collect())
    for k,r in x.items():print(k,'HTTP leads',r['case']['flagged'],'rejected',[q['recheck.step']for q in r['rows']if q['recheck.rejected']])

