"""Single-thread serial clock check for the pinned Sentry Python SDK. No remote transport."""
import os
os.environ.pop('SENTRY_DSN',None)
import sys,json,time,platform
from importlib.metadata import version
from collections import Counter
import sentry_sdk as sdk
from sentry_sdk.transport import Transport
class Memory(Transport):
    def __init__(self):
        super().__init__()
        self.frames=[]
    def capture_envelope(self,envelope):
        for i in envelope.items:
            if i.type=='span':self.frames.extend(json.loads(i.get_bytes())['items'])
s=Memory()
sdk.init(dsn='https://example@localhost/1',transport=s,traces_sample_rate=1,default_integrations=False,
         auto_enabling_integrations=False,send_client_reports=False,auto_session_tracking=False)
N=500
markers=[]
with sdk.start_span(name='serial') as parent:
    for i in range(N):
        with sdk.start_span(name='one',attributes={'local.i':i}):pass
        finished=time.perf_counter_ns()
        before_next=time.perf_counter_ns()
        with sdk.start_span(name='two',attributes={'local.i':i}):pass
        markers.append((finished,before_next))
sdk.flush(timeout=5)
frames={(f['attributes']['local.i']['value'],f['name']):f for f in s.frames if 'local.i' in f['attributes']}
assert len(frames)==2*N and all(t<=u for t,u in markers)
stats=Counter()
rows=[]
for i in range(N):
    a,b=frames[i,'one'],frames[i,'two']
    assert a['parent_span_id']==b['parent_span_id']
    gap=round((b['start_timestamp']-a['end_timestamp'])*1000000,2)
    same=a['start_timestamp']==b['start_timestamp']
    stats['equal_start']+=same
    stats['appearing_overlapped']+=gap<0
    for tol in [20,50,100,1000]:
        stats['still_negative_after_'+str(tol)+'us']+=gap<-tol
    rows.append(gap)
print(json.dumps(dict(environment=[platform.system(),sys.version.split()[0],version('sentry-sdk')],N=N,
    stats=dict(stats),min_gap_us=min(rows),max_gap_us=max(rows),verified_serial=True,notes='A tight loop in a single Python process. No model, agent or cloud sentry traffic. Not an estimate for production workloads.'),indent=2))
