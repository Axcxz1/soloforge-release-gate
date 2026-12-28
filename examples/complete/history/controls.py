"""Post hoc timing controls. No SDK credentials and no thresholds inferred as universal.
Run next to clock_tree.py: python controls.py live-review.zip pickup.zip
"""
import contextlib,io,json
with contextlib.redirect_stdout(io.StringIO()):
    from clock_tree import select,z2
results={}
for label in ['panel','contrast','native','worker']:
    checks={}
    score={}
    for seq,rows in select(label).items():
        calls=[s for s in rows if s['op']=='gen_ai.chat']
        values=[s for s in rows if s['op']=='handoff.validate' and s['status']=='error']
        views={'after_end':[], 'from_start':[], 'margin_50us':[],'margin_1ms':[],'by_parent_step':[]}
        for s in values:
            p=rows[s['parent']]
            chat=[c for c in calls if c['parent']==p['parent']]
            views['after_end'] += [c for c in chat if c['start']>=s['end']]
            views['from_start'] += [c for c in chat if c['start']>=s['start']]
            views['margin_50us'] += [c for c in chat if c['start']>=s['end']-0.05]
            views['margin_1ms'] += [c for c in chat if c['start']>=s['end']-1.0]
            step=p['fields']['out.step']
            views['by_parent_step'] += chat[step:step+1]
        for key,v in views.items():
            if v:checks.setdefault(key,[]).append(seq)
        if label!='worker':continue
        # We can also ignore all validator and output hooks and look only for an actual pickup inside ANY chat.
        views['any_chat']=calls
        for key,v in views.items():
            for lane in ['repair','late']:
                picks=[f for f in rows if f['op']=='pickup.take' and f['fields']['check.count'] and f['fields']['check.'+lane]]
                ids=score.setdefault(lane+'/'+key,[])
                if any(chat['start']<=q['start']<=q['end']<=chat['end']for chat in v for q in picks): ids.append(seq)
    results[label]=dict(retried_trace_counts={k:len(ids)for k,ids in checks.items()},
        extra_vs_parent={k:sorted(set(ids)-set(checks['by_parent_step']))for k,ids in checks.items()},
        lost_vs_parent={k:sorted(set(checks['by_parent_step'])-set(ids))for k,ids in checks.items()})
    if score:
        truth=[r for r in json.loads(z2.read('pickup/queue.json'))if r['schedule']=='clock']
        results[label]['pickup']=score
        results[label]['ground_truth']={lane:[r['id']+100000 for r in truth if r['target']!=r['taken'][lane]]for lane in ('repair','late')}
print(json.dumps(results,indent=2))
