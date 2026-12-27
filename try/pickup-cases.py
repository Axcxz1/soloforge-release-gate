"""Anonymous function pairs. Only pre-existing code and two fixed control edits are executed."""
import json, hashlib, re, random, itertools, statistics, ast
from pathlib import Path
import filesize_lab as lab
def encoded(x):return json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
def sig(x):return hashlib.sha256(x if type(x) is bytes else encoded(x)).hexdigest()
def save(path, data):
    b=encoded(data);path.parent.mkdir(exist_ok=True,parents=True)
    if path.exists():assert path.read_bytes()==b,path.name
    else:path.write_bytes(b)
def read(f):return json.loads(f.read_bytes())
def controls():
    s=lab.first
    part=s[s.index('    import re'):s.index('    # Check if rounding up')]
    fail=s.replace(part,'''    digits = format[2:-1] if format.startswith('%.') and format.endswith('f') else ''
    precision = int(digits) if digits.isdecimal() else 0
''')
    ok=lab.second.replace('    formatted_val_str = format % val',
'''    import re
    formatted_val_str = re.sub(r"^ +| +$", "", format % val)''')
    return dict(F=lab.first,R=lab.second,X=fail,Y=ok)
EDIT=controls()
def build():
    extensions={k:lab.parent.replace(lab.region,s) for k,s in EDIT.items()}
    assert extensions['F']==lab.sources['first'] and extensions['R']==lab.sources['second']
    orig=lab.sources,lab.sha
    try:
        lab.sources=extensions
        lab.sha={k:sig(s.encode())for k,s in extensions.items()}
        return lab.load()
    finally:lab.sources,lab.sha=orig
IMPL=build()
ORACLE=lab.functions['published']
def fragment(src):
    return '\n'.join(s.rstrip() for s in src.splitlines()if s.strip() and not s.strip().startswith('#'))
COMMON=fragment(lab.parent[lab.parent.index('    if gnu:\n'):lab.parent.index(lab.region)])
# label blind to the tested model. Each cell occurs in both orientations.
FIXTURES=['FR','YX','RY','XF','RF','XY','YR','FX']
def task(pair):
    return """You are a maintainer asked to decide whether either proposed Python change has a concrete behavioral bug. Both versions passed the project's ordinary checks. Either, both or neither could be wrong. Do not assume a difference.
The function displays an integer byte count in human-readable units. The change request is to use the next unit when rounding would otherwise display a full base in the previous unit. Preserve ordinary formatted values, separators, sign and the documented decimal / binary / GNU alternatives. Decimal suffixes kB, MB, GB, TB; binary KiB, MiB, GiB, TiB; GNU K, M, G, T. Translation is identity. log(x,b) is math.log. Python printf syntax applies.
You may query only existing functions with your own examples. Each example must predict the exact correct output string, including spaces, before its execution. A good test demonstrates a real defect or checks a nearby case which should remain correct. Seek high information under this small budget. You are not given any reference outputs or pass labels.
Inputs: n is a signed integer between -10^15 and 10^15. mode is decimal, binary or gnu. fmt is one ordinary Python percent-style fixed-point conversion for a number (ending in f), up to 10 characters, no other text, magnitudes in the conversion at most 9; no *.
Shared code before each ending:
"""+COMMON+'\n'+'\n'.join('Ending '+side+':\n'+fragment(EDIT[k]) for side,k in zip('AB',pair))
def args(q):
    n,style,fmt=q['n'],q['mode'],q['fmt']
    if type(n)!=int or abs(n)>10**15 or style not in ('decimal','binary','gnu') or type(fmt)!=str or len(fmt)>10 or not re.fullmatch(r'%[-+ #0]*[1-9]?(?:\.[0-9])?f',fmt):raise ValueError('outside interface')
    return (n,),dict(gnu=style=='gnu',binary=style=='binary',format=fmt)
def observe(pair,q):
    try:
        a,k=args(q);return {side:IMPL[i](*a,**k) for side,i in zip('AB',pair)}
    except (ValueError,OverflowError,TypeError):return {'invalid':True}
def grade(pair,q):
    ans=observe(pair,q)
    if 'invalid' in ans:return dict(valid=False,found=[],wrong=[])
    a,k=args(q)
    ref=ORACLE(*a,**k)
    errors=[s for s,v in ans.items() if v!=ref]
    exact=q.get('expect')==ref
    return dict(valid=True,answers=ans,reference=ref,expected=exact,wrong=errors,
        found=errors if exact else [],false_flags=[s for s in ans if ans[s]==ref and ans[s]!=q.get('expect')])
def score(pair,tests):
    rows=[grade(pair,q) for q in tests]
    first=lambda col:next((i+1 for i,v in enumerate(rows) if v[col]),None)
    return dict(rows=rows,first=first('found'),exposed=first('wrong'),correct=sum(bool(v.get('expected')) for v in rows),
        misleading=sum(bool(v.get('false_flags')) for v in rows),detected=sorted(set(z for v in rows for z in v['found'])),
        control=any(v.get('expected') and not v['wrong'] for v in rows))
def point(n,fmt,mode='decimal'):
    return dict(n=n,mode=mode,fmt=fmt)
def programs():
    # A maintainer's informed baseline. At equal four paired calls, cover points near
    # a unit change, both signs, an alternative format and both numeric bases.
    yield 'edge',[point(1000**2-i,f) for i,f in [(1,'%.1f'),(100,'%.1f'),(100,'%2.1f')]]+[point(-(1024**2-100),'%2.1f','binary')]
    # Conventional powers +/- 1, default format.
    yield 'powers',[point(b*b+i,'%.1f',mode) for b,mode in [(1000,'decimal'),(1024,'binary')] for i in (-1,1)]
    universe=[point(s*(b*b-d),fmt,mode) for b,mode in [(1000,'decimal'),(1024,'binary'),(1024,'gnu')]
       for s in (-1,1) for d in (0,1,5,10,25,50,100,250,500,1000) for fmt in ('%.0f','%.1f','%.2f','%2.1f','%+5.2f','%f')]
    for j in range(256):yield f'sweep{j:03}',random.Random(122700+j).sample(universe,4)
def check():
    for n in range(999000,1000000):
        for f in ['%.1f','%1.1f']:
            assert observe('FR',point(n,f))==observe('XY',point(n,f))
    for name,points in programs():
        for q in points:
            assert observe('FR',q)==observe('XY',q)
            assert observe('FR',q)['B']==ORACLE(*args(q)[0],**args(q)[1])
    assert len(set(FIXTURES))==8
    assert all(task(pair).count('Ending ')==2 for pair in FIXTURES)
if __name__=='__main__':check();print('Offline fixtures passed.',len(FIXTURES),len(list(programs())))
