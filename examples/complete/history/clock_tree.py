"""Compare clocks to parent links on the published redacted SDK spans.
Usage: python clock_tree.py live-review.zip pickup.zip
Retrospective. This is workflow-specific, not a general SDK defect claim.
"""
from pathlib import Path
import sys, json, zipfile, hashlib
from collections import Counter

one,two=map(Path,sys.argv[1:3])
z1,z2=map(zipfile.ZipFile,(one,two))
def select(scope):
    if scope=='worker':
        return {int(Path(k).stem):json.loads(z2.read(k)) for k in z2.namelist()if k.startswith('pickup/spans/16') and k.endswith('.json')}
    return {n:json.loads(z1.read('live-review/%s/spans/%s.json'%(scope,n)))for n in json.loads(z1.read('live-review/%s/episodes.json'%scope))}
def analyse(scope):
    source=select(scope)
    count=Counter(sessions=len(source)); details=[]
    for seq,sp in source.items():
        chats=sorted([x for x in sp if x['op']=='gen_ai.chat'],key=lambda x:x['start'])
        assert all(a['end']<=b['start'] for a,b in zip(chats,chats[1:]))
        bad=[]
        for s in sp:
            if s['op']!='handoff.validate':continue
            parent=sp[s['parent']]
            if parent['op']!='output.process':raise ValueError('Unexpected path')
            owner=parent['parent']
            assert sp[owner]['op']=='gen_ai.invoke_agent'
            count['validators']+=1
            if parent['end']<s['end'] or s['start']<parent['start']:
                count['outside_by_endpoints']+=1
            if s['status']!='error':continue
            # In the submitted serial tool loop, out.step is the 1-based turn being validated.
            prior=parent['fields']['out.step']
            later=[x for x in chats if x['parent']==owner and x['start']>=s['end']]
            next_chat=[x for x in chats if x['parent']==owner][prior:prior+1]
            if next_chat:
                count['next_chat_by_turn']+=1
                gap=round(next_chat[0]['start']-s['end'],6)
                if next_chat[0]['start']==s['start']:count['same_start']+=1
                if gap<0:count['starts_before_validation_ends']+=1
                details.append(dict(seq=seq,gap_ms=gap,validator_ms=[s['start'],s['end']],chat_ms=[next_chat[0]['start'],next_chat[0]['end']]))
            count['next_chat_by_clock']+=bool(later)
            bad.append((later,next_chat))
        count['with_error']+=bool(bad)
        if scope!='worker':
            raw=json.loads(z1.read('live-review/%s/runs/%s.json'%(scope,seq)))
            assert len(chats)==len(raw['responses'])
            # Independently check the model answered again after a rejected nomination.
            calls=len(raw['responses'])-2
            assert calls in (0,1)
            count['retries_in_saved_model_records']+=calls
            assert sum(bool(b) for a,b in bad)==calls
        if scope=='worker':
            for lane in ['repair','late']:
                got=[v for v in sp if v['op']=='pickup.take' and v['fields']['check.count'] and v['fields']['check.'+lane]]
                for method in range(2):
                    alarm=any(q['start']<=w['start']and w['end']<=q['end']for b in bad for q in b[method] for w in got)
                    count['pickup_'+lane+'_'+('turn' if method else 'clock')]+=alarm
    return dict(counts=count,retries=details)
print(json.dumps(dict(note='Known cases, inspected after unblinding. Assessment of local SDK time and structure only. No additional agent run. Excludes provider errors outside these archives.',files={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in (one,two)},sets={g:analyse(g)for g in ['panel','contrast','native','worker']}),indent=2))

