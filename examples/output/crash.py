"""Commit/marker gap exercise. Runs isolated child processes in temporary directories.
No network, real accounts, user database or external crash. The observer is a local fixture.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3,subprocess,sys,os,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from read_table import audit

def write(mode,value,cut):
    # This function is called only by the disposable subprocess.
    con=sqlite3.connect('lab.sqlite')
    con.execute('PRAGMA synchronous=FULL')
    con.execute('BEGIN IMMEDIATE')
    con.execute('INSERT INTO tickets VALUES (?,?)',(17,value))
    if mode=='together':
        con.execute('INSERT INTO receipts VALUES (?,?)',(17,value))
    if cut=='before':os._exit(81)
    con.commit()
    if cut=='after':os._exit(82)
    print(json.dumps({'marker':value}),flush=True)
    con.close()

def read_store():
    con=sqlite3.connect('file:lab.sqlite?mode=ro',uri=True)
    rows={k:[x[0]for x in con.execute('SELECT patch FROM '+k+' WHERE job=17')]for k in ('tickets','receipts')}
    con.close();print(json.dumps(rows))

def invoke(path,args,expected):
    child=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve()),*args],
        cwd=path,env={**os.environ,'LOCAL_RECEIPT_TRIAL':str(Path(path).resolve())},capture_output=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if child.returncode!=expected:raise RuntimeError((child.returncode,child.stderr.decode()[:120]))
    return json.loads(child.stdout)if child.stdout else {}

def test():
    rows=[]
    for mode in ['ordinary','together']:
        for expected,proposal in [(0,1),(2,2)]:
            for point,returncode in [('before',81),('after',82),('normal',0)]:
                with TemporaryDirectory()as t:
                    con=sqlite3.connect(Path(t)/'lab.sqlite')
                    for name in ['tickets','receipts']:con.execute('CREATE TABLE '+name+'(job INTEGER PRIMARY KEY, patch INTEGER NOT NULL)')
                    con.commit();con.close()
                    ack=invoke(t,['write',mode,str(proposal),point],returncode)
                    state=invoke(t,['inspect'],0)
                    marker=ack.get('marker')
                    # Simulated root known by the surviving coordinator, never an invented cloud screenshot.
                    data=dict(columns=['check.job','count(spans)','sum(check.result)','sum(out.lane)'],
                        rows=[[17,1+int(marker is not None),expected,marker]])
                    [finding]=audit(data,[17])
                    assert state['tickets']==([]if point=='before'else [proposal])
                    assert state['receipts']==(state['tickets']if mode=='together'else[])
                    assert marker==(proposal if point=='normal'else None)
                    if point=='after'and expected==0:assert finding.state=='consistent' and state['tickets']==[1]
                    rows.append(dict(receipt=mode,approved=expected,offered=proposal,cut=point,
                        marker=marker,observation=finding.state,**state))
    return rows
if __name__=='__main__':
    if len(sys.argv)==5 and sys.argv[1]=='write':
        # A caller must deliberately provide the child environment and the disposable schema.
        if os.environ.get('LOCAL_RECEIPT_TRIAL')!=str(Path.cwd()):raise SystemExit('Run python crash.py without arguments.')
        write(sys.argv[2],int(sys.argv[3]),sys.argv[4])
    elif len(sys.argv)==2 and sys.argv[1]=='inspect':
        if os.environ.get('LOCAL_RECEIPT_TRIAL')!=str(Path.cwd()):raise SystemExit('Run python crash.py without arguments.')
        read_store()
    else:
        for record in test():print(json.dumps(record,sort_keys=True))
