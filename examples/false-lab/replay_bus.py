"""Re-execute the 32 assigned failure schedules against a fresh local NATS JetStream server.
This step makes no model calls and only uses loopback for the broker.
"""
from pathlib import Path
import asyncio,sys,json,tempfile,os,shutil
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/'lab'));sys.path.insert(0,str(base/'modules'))
from challenge import test
from bus import Bus,setup
async def exercise():
    exe=os.environ.get('NATS_SERVER_PATH')or shutil.which('nats-server')
    if not exe:raise SystemExit('Set NATS_SERVER_PATH to your installed nats-server executable.')
    os.environ['NATS_SERVER_PATH']=str(Path(exe).resolve(strict=True))
    plan=json.loads((base/'lab/faults.json').read_bytes())
    reference=json.loads((base/'faults.json').read_bytes())
    assert len(plan)==len(reference)==32
    sink=setup()
    with tempfile.TemporaryDirectory()as t:
        async with Bus(Path(t)/'local')as service:
            for item,control in zip(plan,reference):
                assert item==control['case']
                record,spans=await test(service,sink,item)
                assert record['signal']==control['signal']
                for k,v in record['store'].items():
                    assert all(v[f]==control['store'][k][f]for f in ['last','commits','inbox','actions'])
                print(item['seq'],item['fault'],record['signal']['held']['signal'],flush=True)
if __name__=='__main__':asyncio.run(exercise())
