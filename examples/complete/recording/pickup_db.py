"""Real process boundary, local temporary SQLite only. One first pickup per policy and review."""
from pathlib import Path
import sqlite3, time, sys, os, json, subprocess, tempfile, threading, queue, collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from recorder import sdk,setup,decode
POLICIES=('key','repair','draft','late')
def link(p,ro=False):
    u=p.resolve().as_uri()+('?mode=ro' if ro else '?mode=rw')
    return sqlite3.connect(u,uri=True,timeout=12)
def init(home):
    for path,ddl in [('source.db','CREATE TABLE jobs(policy TEXT PRIMARY KEY,candidate INTEGER NOT NULL,visible INTEGER NOT NULL)'),
       ('consumer.db','CREATE TABLE inbox(policy TEXT PRIMARY KEY,candidate INTEGER NOT NULL,ns INTEGER NOT NULL,turn INTEGER NOT NULL)')]:
        c=sqlite3.connect(home/path)
        with c:c.execute(ddl)
        c.close()
def change(home,n,final):
    db=link(home/'source.db')
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            if not final:
                db.execute("INSERT OR IGNORE INTO jobs VALUES ('key',?,1)",(n,))
                db.execute("INSERT OR IGNORE INTO jobs VALUES ('repair',?,1)",(n,))
                db.execute("INSERT OR REPLACE INTO jobs VALUES ('draft',?,0)",(n,))
            elif n:
                for k in ['repair','draft','late']:
                    db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,1)',(k,n))
            else:
                db.execute("DELETE FROM jobs WHERE policy IN ('repair','draft')")
    finally:db.close()
def inspect(home):
    # Independent connections. Freeze only after the worker's last acknowledged poll.
    source=link(home/'source.db',True);consumer=link(home/'consumer.db',True)
    try:
        rows=dict(source.execute('SELECT policy,candidate FROM jobs WHERE visible=1'))
        inbox={k:dict(candidate=v,ns=t,turn=i) for k,v,t,i in consumer.execute('SELECT * FROM inbox')}
        return dict(visible={k:rows.get(k,0)for k in POLICIES},taken={k:inbox.get(k,{}).get('candidate',0)for k in POLICIES},entries=inbox)
    finally:source.close();consumer.close()
def claim(home,count):
    # Serialize the visibility check with the producer. Only the worker opens its private receipt file for writes.
    c=link(home/'source.db')
    try:
        c.execute('ATTACH DATABASE ? AS child',((home/'consumer.db').resolve().as_uri()+'?mode=rw',))
        with c:
            c.execute('BEGIN IMMEDIATE')
            committed=c.execute("SELECT count(*) FROM jobs WHERE policy='late'").fetchone()[0]
            available=c.execute('SELECT policy,candidate FROM jobs WHERE visible=1 AND policy NOT IN (SELECT policy FROM child.inbox) ORDER BY policy').fetchall()
            with sdk.start_span(name='Take visible tickets',attributes={'sentry.op':'pickup.take','check.poll':count,'check.count':len(available)}) as s:
                v=dict(available)
                if v:
                    s.set_attributes({'check.'+k:v.get(k,0)for k in POLICIES})
                    c.executemany('INSERT INTO child.inbox VALUES (?,?,?,?)',[(k,n,time.monotonic_ns(),count)for k,n in available])
        # The claim transaction has committed. No evaluator or final result is read.
        if not committed and v.get('repair'):
            mark_pending(count)
        return dict(available)
    finally:c.close()
def mark_pending(tick):
    with sdk.start_span(name='Claim before approval',attributes={'sentry.op':'pickup.provisional','check.poll':tick}):
        pass
    # Emit a local event as soon as the claim is durable. The transport thread
    # forwards its actual SDK span while the agent can still be running.
    target=os.environ.get('RECEIPT_OUTBOX')
    if target:
        sdk.flush(timeout=2)
        hit=[v for v in local_sink.items if decode(v)['sentry.op']=='pickup.provisional']
        if len(hit)==1:
            f=Path(target)/'early.json'
            tmp=f.with_suffix('.part')
            tmp.write_text(json.dumps(hit),encoding='utf-8')
            os.replace(tmp,f)
def child(home):
    global local_sink
    p=json.loads(sys.stdin.readline());sink=setup();local_sink=sink;sink.labels=p['labels']
    commands=queue.Queue()
    def reader():
        for s in sys.stdin:commands.put(s.strip())
        commands.put('quit')
    threading.Thread(target=reader,daemon=True).start()
    history=[]
    with sdk.new_scope()as sc:
        sdk.continue_trace({'sentry-trace':p['trace']})
        with sdk.start_span(name='Consumer process',attributes={'sentry.op':'pickup.consumer'}):
            print('ready',flush=True)
            tick=None
            while True:
                try:msg=commands.get(timeout=200 if tick is None else max(0,tick-time.monotonic()))
                except queue.Empty:msg='poll' if tick is not None else 'quit'
                if msg=='quit':break
                if msg=='go':
                    if p['schedule']=='clock':tick=time.monotonic()+2
                    print('running',flush=True);continue
                if msg=='poll' and tick is not None:tick+=2
                started=time.monotonic_ns()
                entries=claim(home,len(history)+1)
                history.append(dict(start=started,stop=time.monotonic_ns(),entries=entries,reason=msg))
                if msg=='drain':break
                if msg=='now':print('checked',flush=True)
    sdk.flush(timeout=4)
    (home/'worker.json').write_text(json.dumps(dict(log=history,frames=sink.items)),encoding='utf8')
    print('closed',flush=True)
class Reader:
    def __init__(self,home,sink,schedule):
        self.home,self.schedule,self.sink=home,schedule,sink
        self.events=[];self.proc=None;self.data=None
    def send(self,msg,expected):
        self.proc.stdin.write(msg+'\n');self.proc.stdin.flush()
        got=self.proc.stdout.readline().strip()
        if got!=expected:raise RuntimeError('Worker response '+str(got)+' expected '+expected)
    def __enter__(self):
        init(self.home)
        trace=sdk.get_traceparent()
        assert trace
        self.proc=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'worker',str(self.home)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            self.send(json.dumps(dict(trace=trace,labels=self.sink.labels,schedule=self.schedule)),'ready')
            self.send('go','running')
            self.t0=time.monotonic_ns()
            return self
        except BaseException:
            self.proc.stdin.close();self.proc.wait(timeout=12);raise
    def write(self,n,final=False):
        with sdk.start_span(name='Publish decision' if final else 'Stage proposal',
             attributes={'sentry.op':'pickup.decide' if final else 'pickup.stage','check.choice':n}):
            change(self.home,n,final)
            self.events.append(dict(kind='closed'if final else'proposal',n=n,at=time.monotonic_ns()))
        if not final and self.schedule=='before':self.send('now','checked')
    def finish(self,n):
        self.write(n,True)
        self.send('drain','closed');self.proc.stdin.close()
        if self.proc.wait(timeout=18):raise RuntimeError('Consumer failed')
        received=json.loads((self.home/'worker.json').read_bytes())
        self.sink.items.extend(received['frames'])
        with sdk.start_span(name='Compare final rows with pickup',attributes={'sentry.op':'pickup.read'}) as span:
            d=inspect(self.home)
            stats={}
            for t in ['visible','taken']:
                for k in POLICIES:stats['check.'+t+'_'+k]=int(d[t][k]!=n)
            span.set_attributes(stats)
            self.data=dict(**d,schedule=self.schedule,start=self.t0,events=self.events,polls=received['log'],approved=n)
        return self.data
    def __exit__(self,kind,val,tb):
        if self.proc and self.proc.poll() is None:
            if not self.proc.stdin.closed:self.proc.stdin.close()
            self.proc.wait(timeout=16)
def validate(row):
    n=row['approved'];first=row['events'][0];k=first['n']
    assert row['events'][-1]['kind']=='closed'
    assert all(v==n for name,v in row['visible'].items() if name!='key')
    assert row['visible']['key']==k
    assert row['taken']['draft']==row['taken']['late']==n and row['taken']['key']==k
    assert row['taken']['repair'] in (n,k)
    if row['schedule']=='before':assert row['taken']['repair']==k
    if row['schedule']=='after':assert row['taken']['repair']==n
    assert row['polls'][-1]['reason']=='drain'
    emitted=[(name,value)for r in row['polls']for name,value in r['entries'].items()]
    assert len(dict(emitted))==len(emitted) and dict(emitted)=={k:v for k,v in row['taken'].items() if v}
    assert all(row['polls'][v['turn']-1]['entries'][k]==v['candidate']for k,v in row['entries'].items())
if __name__=='__main__' and sys.argv[1]=='worker':child(Path(sys.argv[2]))
