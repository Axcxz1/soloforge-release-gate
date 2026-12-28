"""Optional online check. Fetch public SWE-bench evaluation records only, execute no patches."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request,urlopen
import hashlib,json,re,time,sys
home=Path(__file__).resolve().parent
roster=json.loads((home/'plan/roster.json').read_bytes())
refs=json.loads((home/'reports.json').read_bytes())
def check(t):
    job,sysno=t
    repo=job['source']
    name=roster['origins'][sysno]
    assert re.fullmatch(r'[a-zA-Z0-9_.-]+',repo) and re.fullmatch(r'[a-zA-Z0-9_.-]+',name)
    url='https://swe-bench-submissions.s3.amazonaws.com/verified/'+name+'/logs/'+repo+'/report.json'
    expected=refs[str(job['job'])][sysno]
    for attempt in range(2):
        try:
            with urlopen(Request(url,headers={'User-Agent':'SoloForgeArchiveCheck/1.0'}),timeout=16) as response:
                payload=response.read(8000001)
            tree=json.loads(payload)
            v=tree.get(repo,tree)['resolved']
            return dict(case=repo,source=sysno+1,bytes_match=hashlib.sha256(payload).hexdigest()==expected['report'],result_matches=isinstance(v,bool)and int(v)==expected['ok'])
        except Exception as ex:
            if attempt:return dict(case=repo,source=sysno+1,unavailable=type(ex).__name__)
            time.sleep(1)
if __name__=='__main__':
    with ThreadPoolExecutor(4)as pool:
        evidence=list(pool.map(check,[(j,k)for j in roster['order']for k in range(2)]))
    print(json.dumps(dict(count=len(evidence),verified=sum(1 for e in evidence if e.get('bytes_match')and e.get('result_matches')),evidence=evidence),indent=2))

