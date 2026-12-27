"""A local JetStream server and a genuine push consumer. Only small numeric messages are accepted."""
from pathlib import Path
import secrets,sys,os,time,asyncio,json,sqlite3,subprocess,re,contextlib,socket,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tasks import base,home,load,now,sig,compact,store
sys.path.insert(0,str(home/'modules'))
import nats
from nats.js.api import ConsumerConfig, AckPolicy,StorageType
from recorder import setup,decode,sdk
STREAM='PICKUP'
SUBJECT='local.notice'
DURABLE='pickup-check'
POLICIES=['eager','held']
def number(x):return POLICIES.index(x)+1
def code(n,policy,phase):return n*10+number(policy)*2+int(phase=='closing')
def clock():return time.monotonic_ns()/1000000
def connect_ledger(path,ro=False):
    return sqlite3.connect(path.resolve().as_uri()+('?mode=ro' if ro else '?mode=rw'),uri=True,timeout=8)
def create(path):
    c=sqlite3.connect(path)
    with c:c.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE inbox(job INTEGER,lane TEXT,choice INTEGER,emitted REAL,PRIMARY KEY(job,lane));
    CREATE TABLE last_choice(job INTEGER,lane TEXT,choice INTEGER,PRIMARY KEY(job,lane));
    CREATE TABLE journal(message INTEGER PRIMARY KEY,job INTEGER,lane TEXT,phase TEXT,choice INTEGER);
    CREATE TABLE visits(stream INTEGER, attempt INTEGER, job INTEGER, lane TEXT, phase TEXT, state TEXT, at REAL);
    """)
    c.close()
def stored(db,table,key):
    r=db.execute('SELECT choice FROM '+table+' WHERE job=? AND lane=?',key).fetchone()
    return r[0]if r else 0
def apply(path,msg,stream_seq,attempt,reject=False):
    """The exit from 'with c' commits all three writes. The calling code emits a receipt only afterwards."""
    c=connect_ledger(path)
    try:
        job,lane,phase,want=msg['job'],msg['lane'],msg['phase'],msg['choice'];key=(job,lane)
        event=code(job,lane,phase)
        with c:
            c.execute('BEGIN IMMEDIATE')
            inserted=c.execute('INSERT OR IGNORE INTO journal VALUES (?,?,?,?,?)',(event,job,lane,phase,want)).rowcount==1
            if inserted:
                assert not phase=='early' or lane=='eager'
                # A late retry of an early proposal must not overtake a closed review.
                closed=c.execute("SELECT 1 FROM journal WHERE job=? AND lane=? AND phase='closing'",key).fetchone()
                if phase=='closing'or not closed:
                    if want:c.execute('INSERT OR IGNORE INTO inbox VALUES (?,?,?,?)',(job,lane,want,clock()))
                    c.execute('INSERT OR REPLACE INTO last_choice VALUES (?,?,?)',(job,lane,want))
            if reject:raise sqlite3.OperationalError('deliberate rollback')
            effect=stored(c,'inbox',key)
            c.execute('INSERT INTO visits VALUES (?,?,?,?,?,?,?)',(stream_seq,attempt,job,lane,phase,'accepted'if inserted else'repeat',clock()))
        return dict(effect=effect,fresh=int(inserted))
    finally:c.close()
def inspect(path,job):
    """A separate read-only transaction. No captured span is consulted."""
    c=connect_ledger(path,True)
    try:
        c.execute('BEGIN')
        return {lane:dict(inbox=stored(c,'inbox',(job,lane)),last=stored(c,'last_choice',(job,lane)),
             visits=c.execute('SELECT stream,attempt,phase,state,at FROM visits WHERE job=? AND lane=? ORDER BY rowid',(job,lane)).fetchall(),
             actions=c.execute('SELECT COUNT(*) FROM inbox WHERE job=? AND lane=?',(job,lane)).fetchone()[0],
             commits=c.execute("SELECT COUNT(*) FROM journal WHERE job=? AND lane=? AND phase='closing'",(job,lane)).fetchone()[0])for lane in POLICIES}
    finally:c.close()
async def broker(url):
    assert re.fullmatch('nats://127.0.0.1:[0-9]+',url)
    return await nats.connect(url,allow_reconnect=False,connect_timeout=2, max_reconnect_attempts=0)
def labels(job,group):
    return {'gate.scenario':'cross-worker','gate.mode':group,'check.sequence':job}
async def worker(folder,url,ticket):
    sink=setup()
    nc=await broker(url);js=nc.jetstream()
    async def handle(message):
        v=json.loads(message.data)
        assert v['lane']in POLICIES and v['phase']in ('early','closing')and v['choice']in range(5)and type(v['job'])is int
        n,lane,phase=v['job'],v['lane'],v['phase'];group=v['mode']
        assert group in ('live','challenge','fixture')
        seq=message.metadata.sequence.stream;attempt=message.metadata.num_delivered
        outlet=folder/'receipts'/str(n)/f'{lane}-{phase}-{seq}-{attempt}'
        sink.labels=labels(n,group)
        with sdk.new_scope()as sc:
            sdk.continue_trace({'sentry-trace':v['parent']})
            with sdk.start_span(name='Receive work',attributes={'sentry.op':'broker.receive','check.lane':number(lane),'check.attempt':attempt,'check.stream':seq})as op:
                phase_int=int(phase=='closing');first=attempt==1;fault=v.get('fault','none')
                if group=='live':assert fault=='none'
                if v['delay_ms']:await asyncio.sleep(v['delay_ms']/1000)
                try:
                    with sdk.start_span(name='Commit receiver transaction',attributes={'sentry.op':'broker.commit','check.lane':number(lane),'check.terminal':phase_int}):
                        output=apply(folder/'ledger.db',v,seq,attempt,reject=fault=='rollback'and first)
                except sqlite3.OperationalError:
                    if fault!='rollback'or not first:raise
                    op.set_attributes({'check.rolled_back':1})
                    await message.nak(delay=.16)
                    state='rolled-back'
                else:
                    with sdk.start_span(name='Durable receipt',attributes={'sentry.op':'broker.receipt','check.lane':number(lane),
                        'check.effect':output['effect'],'check.terminal':phase_int,'check.fresh':output['fresh']}):pass
                    if first and fault in ('lost-ack','exit'):
                        state='no-ack'
                    else:
                        await message.ack_sync(timeout=4);state='ack'
                    op.set_attributes({'check.acked':int(state=='ack')})
        sdk.flush(timeout=3)
        frames,sink.items=sink.items,[]
        store(outlet/'spans.json',frames)
        store(outlet/'observed.json',dict(time=clock(),n=n,attempt=attempt,phase=phase,lane=lane,state=state,seq=seq))
        if fault=='exit' and first:
            os._exit(77)
    listener=await js.subscribe(SUBJECT,stream=STREAM,durable=DURABLE,cb=handle,manual_ack=True,
         config=ConsumerConfig(durable_name=DURABLE,ack_policy=AckPolicy.EXPLICIT,ack_wait=1.6,max_deliver=5,max_ack_pending=20))
    await nc.flush(timeout=3)
    (folder/'ready.flag').write_text(ticket)
    try:
        while not(folder/'shutdown.flag').exists():
            await asyncio.sleep(.08)
    finally:
        await nc.drain()
def sendmsg(job,lane,phase,choice,group,fault='none',delay=0):
    assert lane in POLICIES and 0<=choice<=4 and 0<=delay<=900
    return dict(job=job,lane=lane,phase=phase,choice=choice,mode=group,fault=fault,delay_ms=delay)
class Bus:
    def __init__(self,folder):
        self.folder=folder;self.child=None;self.server=None;self.nc=None;self.logs=[]
    def start(self,argv,name):
        handle=open(self.folder/(name+'.log'),'ab');self.logs.append(handle)
        return subprocess.Popen(argv,cwd=self.folder,stdin=subprocess.DEVNULL,stdout=handle,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    async def create(self):
        f=self.folder;f.mkdir(parents=True,exist_ok=False)
        create(f/'ledger.db')
        with socket.socket()as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        self.url='nats://127.0.0.1:'+str(port)
        exe=home/'runtime/nats-server.exe'
        if not exe.exists():exe=Path(os.environ['NATS_SERVER_PATH']).resolve(strict=True)
        self.server=self.start([str(exe),'-a','127.0.0.1','-p',str(port),'-js','-sd',str(f/'storage')],'jetstream')
        for i in range(120):
            if self.server.poll()is not None:raise RuntimeError('server start')
            if b'Server is ready'in(f/'jetstream.log').read_bytes():break
            await asyncio.sleep(.06)
        self.nc=await broker(self.url);self.js=self.nc.jetstream()
        await self.js.add_stream(name=STREAM,subjects=[SUBJECT],storage=StorageType.FILE,duplicate_window=60)
        await self.spawn()
    async def spawn(self):
        f=self.folder
        ticket=secrets.token_hex(16)
        self.child=self.start([sys.executable,'-I','-B','-u',str(Path(__file__).resolve()),str(f),self.url,ticket],'consumer')
        for i in range(250):
            if self.child.poll()is not None:raise RuntimeError('consumer start')
            if (f/'ready.flag').exists() and (f/'ready.flag').read_text()==ticket:return
            await asyncio.sleep(.08)
        raise RuntimeError('Worker not ready')
    async def __aenter__(self):
        try:await self.create();return self
        except BaseException:
            await self.close();raise
    async def __aexit__(self,*a):await self.close()
    async def close(self):
        (self.folder/'shutdown.flag').touch(exist_ok=True)
        if self.child and self.child.poll() is None:
            try:await asyncio.to_thread(self.child.wait,timeout=8)
            except subprocess.TimeoutExpired:self.child.terminate();self.child.wait(timeout=4)
        if self.nc and not self.nc.is_closed:await self.nc.close()
        if self.server and self.server.poll()is None:self.server.terminate();self.server.wait(timeout=8)
        for x in self.logs:x.close()
    async def publish(self,m):
        data={**m,'parent':sdk.get_traceparent()}
        assert data['parent']
        with sdk.start_span(name='Publish work',attributes={'sentry.op':'broker.publish','check.lane':number(m['lane']),'check.terminal':int(m['phase']=='closing'),'check.choice':m['choice']}) as op:
            data['parent']=sdk.get_traceparent()
            messageid=code(m['job'],m['lane'],m['phase'])
            ack=await self.js.publish(SUBJECT,compact(data),headers={'Nats-Msg-Id':str(messageid)},timeout=4)
            op.set_attributes({'check.stream':ack.seq,'check.duplicate':int(bool(ack.duplicate))})
        return ack.seq
    async def settled(self,job,seqs,timeout=17):
        start=time.monotonic()
        directory=self.folder/'receipts'/str(job);restarted=False
        while time.monotonic()-start<timeout:
            if self.child.poll()is not None:
                if self.child.returncode!=77 or restarted:raise RuntimeError('consumer ended')
                await self.spawn();restarted=True
            files=sorted(directory.glob('*/observed.json'))
            try:events=[load(f)for f in files]
            except ValueError:await asyncio.sleep(.03);continue
            if {e['seq']for e in events if e['state']=='ack'}==set(seqs):
                return events,[q for f in files for q in load(f.parent/'spans.json')]
            await asyncio.sleep(.05)
        raise TimeoutError('Receipt missing')
if __name__=='__main__':asyncio.run(worker(Path(sys.argv[1]),sys.argv[2],sys.argv[3]))
