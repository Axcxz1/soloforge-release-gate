# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "openai==3.76.1", "httpx2==2.18.2", "pydantic==2.14.4"]
# ///
"""Run alongside the extracted restart-lab folder. No upload, no model access.
uv run alert_check.py [--kit restart-lab/native] [--source-directory cards]
"""
from pathlib import Path
from collections import Counter
import sys,argparse,asyncio,json,hashlib
from unittest.mock import patch
sys.dont_write_bytecode=True
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()
async def test(kit,source=None,store=None):
    import_path=Path(kit).resolve()
    sys.path.insert(0,str(import_path))
    import twins,transport
    from recorder import setup,isolate,sdk,decode
    from verify import design,load
    from audit_restart import risk
    isolate()
    sink=setup();twins.collector=sink
    raw_entries=twins.entries
    records=[];proof=[];hashes=set();audit=[]
    def count(nodes):
        agent=[v for v in nodes if decode(v).get('sentry.op')=='gen_ai.invoke_agent']
        assert len(agent)==1
        uid=agent[0]['trace_id']
        assert uid not in hashes
        hashes.add(uid)
        audit.append(digest(nodes))
        return raw_entries(nodes)
    order=[s['seq']for s in design()[0]if s['set']=='paired']
    expected={group[0]['case']:group for group in load(import_path/'restart/paired-three.json')}
    for i,n in enumerate(order):
        outcomes={}
        # Alternate the order of the two independent executions.
        variants=['after','late']if i%2==0 else['late','after']
        for when in variants:
            policy='early_key'if when=='after'else'after_approval'
            sink.labels={}
            with patch.object(twins,'entries',count):
                # Each call builds a new app and opens a new SQLite file. It also
                # checks the actual response payloads and the on-disk ticket.
                fresh=await twins.compare(n,when,True,source)
            assert len(audit)==1
            prior=expected[n][4 if when=='after'else 5]
            assert all(fresh[key]==prior[key]for key in ('events','case','rows','result','side','watch'))
            sink.labels={'gate.mode':'replay','gate.scenario':'rule-check'}
            with sdk.new_scope()as scope:
                scope.set_new_propagation_context()
                with sdk.start_span(name='Test a delivery alert',attributes={
                    'sentry.op':'handoff.alert_test','check.sequence':n,'check.policy':policy})as span:
                    # The rule receives only the parent tree, operations and statuses.
                    flagged=risk(fresh['events'])
                    # The oracle uses only the actual ticket and the returned choice.
                    desired=[fresh['result']]if fresh['result']else[]
                    match=fresh['rows']==desired
                    f='flag'if flagged else 'quiet'
                    d='match'if match else'mismatch'
                    span.set_attributes({'check.rule':f,'check.delivery':d})
            sdk.flush(timeout=5)
            [note]=[x for x in sink.items if decode(x).get('sentry.op')=='handoff.alert_test']
            sink.items=[]
            fields=decode(note)
            assert fields['check.policy']==policy and fields['check.rule']==f and fields['check.delivery']==d
            records.append(dict(seq=n,policy=policy,rule=f,actual=d,raw_sha256=audit.pop(),graph=digest(fresh['events']),
                inputs_match=fresh['same_live'],returned=fresh['result'],rows=fresh['rows']))
            proof.append(note)
            outcomes[when]=fresh
        assert outcomes['after']['inputs']==outcomes['late']['inputs']
        assert outcomes['after']['events']==outcomes['late']['events']
    assert len(hashes)==64 and len({z['raw_sha256']for z in records})==64
    print('Independently captured SDK executions',len(hashes))
    for row,value in sorted(Counter((r['policy'],r['rule'],r['actual'])for r in records).items()):print(*row,value,sep=' | ')
    if store:store(records,proof)
    return records
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use an interpreter with assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--kit',type=Path,default=Path('restart-lab/native'))
    p.add_argument('--source-directory',type=Path)
    args=p.parse_args()
    asyncio.run(test(args.kit,args.source_directory))
