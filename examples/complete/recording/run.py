"""One run per fresh socket. Original model paths, one local worker per review."""
import sys,os,json,time,hashlib,asyncio,datetime,subprocess,concurrent.futures as cf,traceback
from pathlib import Path
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src))
home=src.parent
def load(p):return json.loads(p.read_bytes())
def hashed(b):return hashlib.sha256(b).hexdigest()
def canon(o):return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(p,obj):
    tmp=p.with_suffix('.part');tmp.write_bytes(canon(obj));os.replace(tmp,p)
roster=load(home/'plan/roster.json')
async def exercise(lane,n,test):
    from recorder import setup,isolate,decode
    spec=next(v for v in roster['order']if v['job']==n)
    iscli=lane=='cli'
    seq=n*2+(0 if iscli else 100000)
    dest=home/('smoke' if test else 'runs')/str(seq)
    if test:dest.mkdir(exist_ok=True,parents=True)
    else:dest.mkdir(parents=True)
    os.environ['RECEIPT_OUTBOX']=str(dest)
    card=load(home/'cards'/f'{n}.json')
    assert hashed(canon(card))==spec['card']
    save(dest/'start.json',dict(start=stamp(),sequence=seq,lane=lane,subject=spec['card'],test=test))
    if test or iscli:isolate()
    session=None
    def verdict(p):
        if test:return p==2
        assert p in (1,2)
        rec=load(home.parents[1]/'verdict/peer/public-bench/cache'/roster['origins'][p-1]/spec['source']/'report.json')
        v=rec.get(spec['source'],rec)['resolved']
        assert type(v)==bool
        return v
    def pulse(z):save(dest/('reply-%s.json'%len(z)),z[-1])
    mask='B'if card['flip']else'A'
    actions=['read_full',mask,('A'if mask=='B'else'B')]
    if iscli:
        from workflow import review
        from client import ask
        async def provider(content,allowed,index):
            if test:return dict(action=actions[index],reason='Scripted dry run',usage=[10,3,0])
            return await asyncio.to_thread(ask,content,allowed)
        sink=setup()
        facts,frames=await review(card,0,sink,verdict,provider,active=not test,pulse=pulse)
    else:
        from transport import solve,connect,pretend
        if test:
            record=dict(responses=[pretend('read_pair',dict(format='full'))]+[pretend('nominate',dict(candidate=v,reason='Local control'))for v in actions[1:]])
        else:
            record=None
            session=connect(sys.argv[4])
        sink=setup()
        facts,frames=await solve(card,0,sink,verdict,session=session,record=record,pulse=pulse,schedule='before' if test else 'clock')
    save(dest/'review.json',facts)
    save(dest/'spans.json',frames)
    end=stamp()
    assert len({s['trace_id']for s in frames})==1
    ops=[decode(t)['sentry.op'] for t in frames]
    assert ops.count('gen_ai.chat')==len(facts['responses'])
    assert ops.count('pickup.consumer')==1 and ops.count('pickup.take')==len(facts['pickup']['polls'])
    assert ops.count('output.body')==len(facts['nominees'])
    d=facts['pickup']
    receipt=dict(end=end,job=n,seq=seq,mode=lane,calls=len(facts['responses']),picks=facts['nominees'],checks=facts['checks'],
       result=facts['result'],repair=d['taken']['repair'],late=d['taken']['late'],risk=ops.count('pickup.provisional'),
       emitted=(dest/'early.json').exists(),tokens=sum(sum(r['usage'][:2])for r in facts['responses']),ms=facts['ms'])
    save(dest/'end.json',receipt)
    print(seq,receipt['mode'],receipt['calls'],receipt['risk'],receipt['emitted'],receipt['tokens'],round(facts['ms']/1000,1),flush=True)
def stamp_sources():
    return {f.name:hashed(f.read_bytes())for f in sorted(src.glob('*.py'))}
def batch(lane,profile):
    stampdata=load(home/'plan/lock.json')
    assert stampdata['program']==stamp_sources()
    assert stampdata['roster']==hashed((home/'plan/roster.json').read_bytes())
    jobs=[v['job']for v in roster['order']if lane in v['models']]
    def launch(n):
        dest=home/'runs'/str(n*2+(100000 if lane=='native'else 0))
        if dest.exists():return 'existing'
        p=subprocess.run([sys.executable,'-I','-B','-u',str(Path(__file__).resolve()),'go',lane,str(n),profile],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if p.returncode:
            dest.mkdir(exist_ok=True,parents=True)
            (dest/'local-error.txt').write_bytes(p.stderr)
            print(lane,n,'incomplete',p.returncode,flush=True)
        else:print(stamp(),p.stdout.decode('utf8','replace').strip(),flush=True)
        return p.returncode
    with cf.ThreadPoolExecutor(max_workers=2 if lane=='native'else 1)as pool:
        done=list(pool.map(launch,jobs))
    print(lane,stamp(),'attempts',len(done),'ok',done.count(0),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='batch':batch(sys.argv[2],sys.argv[3]if len(sys.argv)>3 else '-')
    else:asyncio.run(exercise(sys.argv[2],int(sys.argv[3]),sys.argv[1]=='mock'))
