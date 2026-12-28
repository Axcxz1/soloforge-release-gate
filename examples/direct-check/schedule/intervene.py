"""Run a specified polling order on fresh SQLite files. Does not need the original receipts."""
from pathlib import Path
import sys,json,subprocess,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import local_sql as sql
def consumer(folder):
    for line in sys.stdin:
        n=int(line)
        if n==0:break
        result=sql.claim(folder,n)
        print(json.dumps(result),flush=True)
    # This read takes place after all claim transactions have exited.
    with sql.link(folder/'consumer.db',True)as c:
        seen=dict(c.execute('SELECT policy,candidate FROM inbox'))
    print(json.dumps({key:seen.get(key,0)for key in sql.POLICIES}),flush=True)
def run(states,final,cut):
    """The last poll runs after close in both arms. 'open' means before any proposal."""
    assert cut in ['open','first','last','close']
    assert final in (0,1,2)and all(i in (1,2)for i in states)
    with tempfile.TemporaryDirectory(prefix='slot-')as temp:
        home=Path(temp).resolve()
        sql.init(home)
        with subprocess.Popen([sys.executable,'-I','-B','-S',str(Path(__file__).resolve()),'child',str(home)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))as proc:
            def exchange(n):
                proc.stdin.write(str(n)+'\n');proc.stdin.flush()
                return json.loads(proc.stdout.readline())
            poll=[]
            if cut=='open':poll.append(exchange(1))
            for i,n in enumerate(states):
                sql.change(home,n,False)
                if (cut=='first'and i==0)or (cut=='last'and i==len(states)-1):poll.append(exchange(1))
            sql.change(home,final,True)
            if cut=='close':poll.append(exchange(1))
            poll.append(exchange(2))
            ack=exchange(0);proc.stdin.close();proc.wait(timeout=10)
            assert proc.returncode==0
        # Score only after the consumer returned its independent record.
        check=sql.inspect(home)
        assert ack==check['taken']
        return dict(sender=check['visible'],worker=ack,ledger=check['taken'],poll=poll)
if __name__=='__main__'and sys.argv[1:2]==['child']:consumer(Path(sys.argv[2]))

