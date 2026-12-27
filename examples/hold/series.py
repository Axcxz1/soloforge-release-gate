"""Companion native tool run. Same pair contents, queue definitions and archived validation."""
from pathlib import Path
import sys,os,time,json,asyncio,datetime,collections
home=Path(__file__).resolve().parents[1];lab=home/'lab';sys.path.insert(0,str(lab))
from transport import *
A=home.parent/'live-study';B=home.parent/'differential'
p=home/'study'
cache=home.parent/'verdict/peer/public-bench/cache'
def design():
    main=[];remaining=[];sources={}
    for k,project in [('panel',A),('split',B)]:
        source=read(project/'study/selection.json')
        sources[k]=digest(source)
        observed=set()
        for job in source['jobs']:
            prefix=job['key'].rsplit('-',1)[0]
            if prefix not in observed:
                observed.add(prefix);main.append([k,job['number']])
            elif k=='split':
                remaining.append([k,job['number']])
        assert len(observed)==8
    core=sorted(main,key=lambda z:digest(z))
    sequence=[]
    for turn in (0,1):
        for key,n in core:
            side=turn^int(digest(str(n).encode())[0],16)%2
            sequence.append(dict(source=key,number=n,flip=side,set='paired'))
    # These extra observations are never pooled with the fixed paired comparison.
    for key,n in sorted(remaining,key=lambda z:digest(z)):
        sequence.append(dict(source=key,number=n,flip=int(digest(str(n).encode())[0],16)%2,set='extension'))
    for v in sequence:v['seq']=v['number']*2+v['flip']
    return dict(model=MODEL,order=sequence,source=sources,program={v.name:digest(v.read_bytes()) for v in sorted(lab.glob('*.py'))},
                deadline='2026-12-27T07:50:00+00:00')
def get_case(spec):
    top={'panel':A,'split':B}[spec['source']]
    card=read(top/'source/cases'/f"{spec['number']}.json")
    source=read(top/'study/selection.json')
    info=next(j for j in source['jobs'] if j['number']==spec['number'])
    assert digest({k:v for k,v in card.items()if k not in ('number','flip')})==info['view']
    return card
def outcome(card,n):
    job=card['key'];pick=read(A/'study/sequence.json')['sources'][n-1]
    obj=read(cache/pick/job/'report.json')
    return obj.get(job,obj)['resolved']
async def run(profile):
    plan=read(p/'design.json')
    assert plan==design()
    session=connect(profile);sink=setup()
    stop=datetime.datetime.fromisoformat(plan['deadline'])
    for index,spec in enumerate(plan['order']):
        code=spec['seq'];desk=p/'native'/str(code)
        if (desk/'begin.json').exists():continue
        if datetime.datetime.now(datetime.timezone.utc)>=stop:print('Window complete. No further episodes.',flush=True);break
        card=get_case(spec)
        def save_turn(z):put(desk/f'turn-{len(z)}.json',z[-1])
        def grade(n):return outcome(card,n)
        put(desk/'begin.json',dict(at=now(),spec=spec))
        try:
            facts,frames=await solve(card,spec['flip'],sink,grade,session=session,pulse=save_turn)
            put(desk/'record.json',facts);put(desk/'frames.json',frames)
            units=sum(sum(r['usage'][:2])for r in facts['responses'])
            put(desk/'done.json',dict(at=now(),ms=facts['ms'],record=digest(facts),frames=digest(frames),units=units))
            print(now()[11:19],code,spec['set'],index+1,'calls',len(facts['responses']),'time',round(facts['ms']/1000,1),'units',units,flush=True)
        except Exception as exc:
            sdk.flush(timeout=3);nodes,sink.items=sink.items,[]
            put(desk/'unavailable.json',dict(at=now(),error=type(exc).__name__,responses=len(list(desk.glob('turn-*.json')))))
            put(desk/'partial.frames.json',nodes)
            print(now()[11:19],code,'recorded incomplete',type(exc).__name__,flush=True)
            if type(exc).__name__in ('APIConnectionError','APITimeoutError'):break
if __name__=='__main__':
    if sys.argv[1]=='prepare':
        plan=design();put(p/'design.json',plan)
        for q in plan['order']:get_case(q)
        print('Specification',digest(plan),collections.Counter(x['set']for x in plan['order']))
    elif sys.argv[1]=='start':asyncio.run(run(sys.argv[2]))
