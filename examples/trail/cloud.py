"""Check numeric Sentry exports, lengths and membership. No credentials or network."""
import collections,sys,json
from pathlib import Path
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here))
from locate import read,parse,ingest,diagnose,series
def num(v):return int(v.replace(',',''))
def rows(key):return read(here/'fresh'/(key+'.json'))['cells'][1:]
def verify():
    counts=collections.Counter()
    totals={};results={};signs={};events={}
    for row in read(here/'fresh/answers.json'):
        item=row['done']['item'];n=item['sequence']
        tree=read(here/'fresh'/f'{n}.json')
        assert all(x['fields']['check.sequence']==n for x in tree)
        assert sum(x['parent']is None for x in tree)==1
        counts.update(x['op'] for x in tree)
        chats=[x['fields']for x in tree if x['op']=='gen_ai.chat']
        totals[n]=(len(chats),sum(x['gen_ai.usage.input_tokens']for x in chats),sum(x['gen_ai.usage.output_tokens']for x in chats))
        r,=[x['fields']for x in tree if x['op']=='repeat.plan']
        signs[n]=tuple(r['check.'+v]for v in ['job','received','chosen','choice'])
        results[n]=tuple(r['check.'+v]for v in ['job','versions','choice','report'])
        for f in [x['fields']for x in tree if x['op']=='repeat.execute']:
            events[n,f['check.slot']]=f['check.valid'],f['check.different']
    assert dict(counts)=={k:num(v)for _,k,v in rows('totals')}
    assert totals=={num(a[1]):tuple(map(num,a[2:]))for a in rows('tokens')}
    assert signs=={num(a[1]):tuple(map(num,a[2:-1]))for a in rows('signals')}
    assert results=={num(a[1]):tuple(map(num,a[2:-1]))for a in rows('outcomes')}
    assert events=={(num(a[1]),num(a[2])):tuple(map(num,a[3:-1]))for a in rows('run-tests')}
    source=here/'explore'
    a,feeds=ingest(source);agenda=read(source/'roster.json')
    assert {v[0] for v in a}==set(agenda)
    assert all(len(set(n for n,v in b))==len(agenda)for b in feeds.values())
    roster={n:[job,slot]for n,job,slot,choice in a}
    result=series(read(source/'history.json'),roster)
    print('New calls',counts['gen_ai.chat'],'tools',counts['gen_ai.execute_tool'],'spans',sum(counts.values()),'tokens',sum(i+o for n,i,o in totals.values()))
    print('Follow-up recheck dispatches from earlier snapshots:',[(q['snapshot'],q['new_reviews'])for q in result if q['new_reviews']])
    assert result[-1]['counts']==diagnose(a,feeds,agenda)['totals']
    return result
if __name__=='__main__':verify()
