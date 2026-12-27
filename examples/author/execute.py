# /// script
# requires-python = ">=3.11"
# dependencies = ["text-unidecode==1.3", "typing-extensions>=4.12"]
# ///
"""Check submitted tests against local, hash-verified snapshots of four public projects.
Optional downloader and local execution are separate operations. No code from model output.
"""
import sys,subprocess,json,os,tempfile,argparse,re
from pathlib import Path
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
base=Path(__file__).resolve().parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(base))
from check import cases,sha,check
def pieces(record,side,folder):
    docs=record['code'][side]
    repo=docs['repo'];ref=docs['ref']
    assert repo in ('python-humanize/humanize','python-semver/python-semver','mahmoud/boltons','un33k/python-slugify')
    assert bool(re.fullmatch(r'[0-9a-f]{40}',ref))
    root=(folder/record['key']/side).resolve()
    assert root.is_relative_to(folder.resolve())
    for k,stamp in docs['files'].items():
        assert re.fullmatch('[a-zA-Z0-9_/.-]+[.]py',k)and '..'not in k.split('/')
        p=(root/k).resolve()
        assert p.is_relative_to(root)
        yield p,k,stamp,'https://raw.githubusercontent.com/'+repo+'/'+ref+'/'+k
def download(entry):
    dest,_,expected,href=entry
    if dest.is_file():assert sha(dest.read_bytes())==expected;return
    from urllib.error import URLError
    import time
    for attempt in range(3):
        try:
            with urlopen(Request(href,headers={'User-Agent':'SoloForge-Reproduce'}),timeout=25)as req:
                data=req.read(3000000)
            break
        except (URLError,TimeoutError) as exc:
            if attempt==2 or getattr(exc,'code',503)not in (408,429,500,502,503,504):raise
            time.sleep(1+2*attempt)
    if sha(data)!=expected:raise ValueError('Upstream bytes changed')
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open('xb')as handle:handle.write(data)
def run(test,side,source):
    key=test['key'];records=test['records']
    tests=[records['initial']['initial'],*[r['submissions'][0]for r in records.values()]]
    calls=[row['packet'][q]for row in tests for q in ('change','steady')]
    with tempfile.TemporaryDirectory(prefix='compare-source-')as temp:
        target=Path(temp)
        for p,k,h,href in pieces(test,side,source):
            data=p.read_bytes();assert sha(data)==h
            fn=target/k;fn.parent.mkdir(parents=True,exist_ok=True);fn.write_bytes(data)
        if key.startswith('humanize'):
            path=target/'src/humanize-0.dist-info/METADATA'
            path.parent.mkdir(exist_ok=True,parents=True);path.write_text('Name: humanize\nVersion: 0+local\n',encoding='utf8')
            v=target/'src/humanize/_version.py'
            if not v.exists():v.write_text('__version__="0+local"\n',encoding='utf8')
        env={k:v for k,v in os.environ.items()if k.upper()in ('SYSTEMROOT','SYSTEMDRIVE','WINDIR','TEMP','TMP','COMSPEC','PATHEXT')}
        job=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(base/'application/fixture.py'),key,test['module']],cwd=temp,
            input=json.dumps(calls,ensure_ascii=True).encode(),capture_output=True,env=env,timeout=25)
        if job.returncode:raise RuntimeError(job.stderr.decode('utf8','replace').splitlines()[-1][:148])
        observed=json.loads(job.stdout)
        field='prior'if side=='old'else'clean'
        for i,r in enumerate(tests):
            assert observed[2*i:2*i+2]==r[field],(key,side,i)
        print(key,side,'matched',len(calls),'calls including repeated observations')
def checkout(item,side,folder):
    import io,tarfile
    entries=list(pieces(item,side,folder))
    for dest,_,expected,_ in entries:
        if dest.exists():assert sha(dest.read_bytes())==expected
    pending={k:(dest,h)for dest,k,h,url in entries if not dest.exists()}
    if not pending:return
    docs=item['code'][side]
    repo,revision=docs['repo'],docs['ref']
    url='https://codeload.github.com/'+repo+'/tar.gz/'+revision
    try:
        with urlopen(Request(url,headers={'User-Agent':'SoloForge-Reproduce'}),timeout=40)as response:
            data=response.read(24*1024*1024)
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz')as arc:
            for node in arc:
                name=node.name.partition('/')[2]
                if name not in pending or not node.isfile()or node.size>3000000:continue
                dest,stamp=pending[name]
                raw=arc.extractfile(node).read()
                if sha(raw)!=stamp:raise ValueError('Snapshot mismatch')
                dest.parent.mkdir(exist_ok=True,parents=True)
                with dest.open('xb')as f:f.write(raw)
                pending.pop(name)
    except (OSError,tarfile.TarError):pass
    for entry in entries:
        if entry[1]in pending:download(entry)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('--id',type=int,default=118007);parser.add_argument('--all',action='store_true')
    parser.add_argument('--source',type=Path,default=Path('source'));parser.add_argument('--download',action='store_true')
    args=parser.parse_args();check()
    items=[r for r in cases()if args.all or r['id']==args.id]
    if not items:raise SystemExit('Unknown example')
    if args.download:
        entries=[e for t in items for s in ('old','fixed')for e in pieces(t,s,args.source)]
        for item in items:
            for side in ('old','fixed'):checkout(item,side,args.source)
        print('Verified files downloaded',len(entries),'. Inspect sources before execution.')
    else:
        for t in items:
            for s in ('old','fixed'):run(t,s,args.source)

