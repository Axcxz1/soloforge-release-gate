"""Portable routing, privacy boundary and executable regression. No live service or credentials required."""
from pathlib import Path
import sys,subprocess,json,tempfile,shutil,hashlib,collections,random,argparse,os
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here));sys.dont_write_bytecode=True
from locate import read,ingest,diagnose,series,parse
from queue_cases import route,unpack
def enc(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def sha(x):return hashlib.sha256(x if isinstance(x,bytes)else enc(x)).hexdigest()
def check_files():
    if not __debug__:raise RuntimeError('Enable assertions to validate the kit')
    if not (here/'SHA256SUMS').is_file():return
    for entry in (here/'SHA256SUMS').read_text('utf8').splitlines():
        h,x=entry.split('  ',1);p=here/x
        assert p.resolve().is_relative_to(here)and sha(p.read_bytes())==h,x
def classify():
    # Run in empty working directories with copied Explore fields. No expected values,
    # implementation names, sent ticket labels, test files or database are copied.
    def child(ignore):
        with tempfile.TemporaryDirectory() as f:
            d=Path(f)
            for a in ('roster','decisions','early','after'):
                src=here/'explore'/(a+'.json')
                if ignore and a in ['early','after']:(d/src.name).write_bytes(enc({'cells':[read(src)['cells'][0]]}))
                else:shutil.copy2(src,d/src.name)
            shutil.copy2(here/'locate.py',d/'locate.py')
            subprocess.run([sys.executable,'-I','-S','-B','locate.py','.','--out','r.json'],cwd=d,check=True,stdout=subprocess.PIPE)
            return read(d/'r.json')
    early=child(True);full=child(False)
    assert early['totals']['unknown']==2*full['expected']
    assert sorted((c['job'],c['choice'])for c in early['paired'])==sorted((c['job'],c['choice'])for c in full['paired'])
    assert route(early)==[]
    return full,early
def stress():
    f=here/'explore';labels=read(f/'roster.json')
    actions,acks=ingest(f)
    a=diagnose(actions,acks,labels);assert len(set(labels))==len(labels)
    final=list(parse(read(f/'distinct.json'),'job choice'))
    raw=read(f/'decisions.json')
    requested=collections.defaultdict(set);backed=collections.defaultdict(set)
    for n,j,s,c,q in parse(raw,'sequence job slot choice requested'):
        if q:requested[j,q].add(s)
        if c:backed[j,c].add(s)
    for observed,key in [(requested,'nominated'),(backed,'distinct')]:
        col=read(f/(key+'.json'))['cells'][1:]
        assert {k:len(v) for k,v in observed.items()}=={(int(r[1].replace(',','')),int(r[2])):int(r[3])for r in col}
    requested_ids={k for k,v in requested.items()if len(v)==2}
    backed_ids={k for k,v in backed.items()if len(v)==2}
    assert len(requested_ids)==2 and len(backed_ids)==1 and backed_ids<requested_ids
    # One receipt removed, contradicted or repeated at a time.
    runs=0
    for lane,v in acks.items():
        for i,row in enumerate(v):
            n,e=row
            for alt,missing in [(v[:i]+v[i+1:],True),(v+[row],False),(v+[(n,(e+1)%5)],True)]:
                actual=diagnose(actions,{**acks,lane:alt},labels)
                assert actual['totals']['unknown']==int(missing)
                assert all(t==p or (t['review']==n and t['lane']==lane and t['signal']=='unknown') for t,p in zip(actual['rows'],a['rows']))
                runs+=1
    for n,j,s,c in actions:
        assert diagnose(actions+[(n,j,s,c)],acks,labels)==a
    # ID equivariance. Rename the complete suite namespace and the review namespace;
    # IDs carry no chronological or ordinal signal. Randomize input file order.
    jobids=sorted(set(row[1]for row in actions));active=route(a)
    for seed in range(128):
        rng=random.Random(71000+seed)
        other=dict(zip(jobids,rng.sample(range(1000,9900),len(jobids))))
        new=dict(zip(labels,rng.sample(range(13000,980000),len(labels))))
        act=[(new[n],other[j],s,c)for n,j,s,c in actions];rng.shuffle(act)
        feeds={k:[(new[n],v)for n,v in values]for k,values in acks.items()}
        for t in feeds.values():rng.shuffle(t)
        t=diagnose(act,feeds,list(new.values()))
        assert t['totals']==a['totals']
        assert {(v['job'],v['choice'])for v in t['paired']}=={(other[j],q) for j,q in backed_ids}
        assert {(v['job'],v['selected'],v['received'])for v in route(t)}=={(other[v['job']],v['selected'],v['received'])for v in active}
    print('Passed',runs,'single-receipt perturbations and 128 independent ID permutations. Same observations, no new reviews.')
def score(decision):
    truth=read(here/'audit/receipts.json');result=collections.Counter()
    for item in decision['rows']:
        job=str(item['review']);lane=item['lane']
        expected=truth[job]['choice'];observed=truth[job][lane]
        assert item['chosen']==expected and item['received']==observed
        result[item['signal'],expected!=observed]+=1
    assert result['alert',True]==8 and result['match',False]==56
    print('Against independent receiver evidence:',dict(result))
def evaluate(item,arm,values):
    return json.loads(subprocess.check_output([sys.executable,'-I','-B','-S',str(here/'engine/execute.py'),item['adapter'],str(arm)],input=enc(values),timeout=15))
def generate(label='full'):
    result,_=classify()
    selected=route(result)
    print('Explore yielded',len(selected),'distinct substitutions before consulting the input catalogue.')
    unlocked=unpack(selected,read(here/'inputs.json'))
    return result,unlocked
def rerun(opened):
    branches=read(here/'fresh/answers.json')
    assert len(branches)==len(opened)*2
    for idx,s in enumerate(branches):
        case=opened[idx%len(opened)];item=s['done']['item'];assert item['job']==case['job']and item['adapter']==case['adapter']
        match=dict(zip([case['received'],case['selected']],case['examples']))
        assert [match[k]for k in item['positions']]==item['inputs']
        assert item['positions']==([case['selected'],case['received']]if idx<len(opened)else[case['received'],case['selected']])
        record=s['design']['data'];tests=item['inputs']+[record['control']]
        predictions=[record[k]for k in ('first','second','expected_control')]
        spans=read(here/'fresh'/(str(item['sequence'])+'.json'))
        assert [p['fields']['gen_ai.usage.total_tokens']for p in spans if p['op']=='gen_ai.chat']==[sum(s[k]['usage'][:2]) for k in ('design','judge')]
        assert len([p for p in spans if p['op']=='gen_ai.execute_tool'])==1
        for letter,arm in zip('AB',item['sides']):
            actual=evaluate(item,arm,tests);assert actual==s['actual'][letter]
            got=[v['value'] for v in actual]
            step,=[q['fields']for q in spans if q['op']=='repeat.execute' and q['fields']['check.slot']==1+'AB'.index(letter)]
            assert step['check.different']==sum(q['valid'] and q['value']!=p for q,p in zip(actual,predictions))
        pick=s['judge']['data'];rank=pick['strongest']
        print(item['sequence'],case['adapter'],'model preferred',('example '+str(item['positions'][rank-1])if rank in (1,2)else 'fresh control'if rank==3 else 'none'),'reported',pick['problem'])
    return branches
def make_python(pair,original):
    # The selector is API-agnostic. The small exported text test below is specific
    # to the table adapter. No code is built from a model answer.
    if pair['adapter']!='tabulate-47':raise ValueError('No text-preservation adapter')
    mapping=dict(zip([pair['received'],pair['selected']],pair['examples']))
    values=[mapping[p]for p in [pair['received'],pair['selected']]]
    assert all(q[0].isascii() and q[0].isalpha()and q[1].isdigit()and 1<=int(q[1])<=20 and q[2]in ('yes','no')for q in values)
    return """# Recovered inputs. Needs Python 3.12 and tabulate==0.10.0
# Compare with the same text rendered without a width. No constant expected string.
from tabulate import tabulate

examples = %s
failures = 0
for text, width, parse in examples:
    args = dict(tablefmt='plain', disable_numparse=parse=='no')
    baseline = tabulate([[text]], **args)
    wrapped = tabulate([[text]], maxcolwidths=[int(width)], **args)
    different = ''.join(wrapped.splitlines()) != baseline
    print(repr(text), width, repr(baseline), repr(wrapped), 'FAIL' if different else 'OK')
    failures += int(different)
raise SystemExit(int(bool(failures)))
"""%repr(values)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--write-test',metavar='PATH',help='Write to a new file, leaving any existing file alone')
    args=p.parse_args()
    check_files()
    decision,opened=generate()
    from cloud import verify
    verify();stress();score(decision);rerun(opened)
    if args.write_test:
        lead,=[item for item in opened if item['repeat']]
        with Path(args.write_test).open('x',encoding='utf8') as fp:fp.write(make_python(lead,decision))
        print('Generated a regression test for both recovered inputs. It should fail on the published build.')
if __name__=='__main__':main()
