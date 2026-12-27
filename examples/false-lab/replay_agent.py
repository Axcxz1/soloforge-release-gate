"""Re-run Pydantic AI and the Python tool on all four sealed cases with recorded model replies.
Use the optional packages in requirements.txt. The CLI is never launched."""
from pathlib import Path
import sys,asyncio,tempfile,json,copy
base=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(base/'lab'),str(base/'modules')]
from resolve import setup,judge_model,run,load,sig,decode
from recorder import isolate
async def replay():
    cases=load(base/'disputes.json');sink=setup();isolate()
    with tempfile.TemporaryDirectory()as d:
        for case in cases:
            row=case['done'];n=row['seq'];steps=[]
            def reply(payload,action):
                steps.append(action)
                v=case[action]
                assert sig(payload)==v['input'],('Prompt changed',n,action)
                return copy.deepcopy(v)
            judge_model.ask=reply
            folder=Path(d)/str(n)
            await run({k:row[k]for k in ('seq','variant','record')},folder,sink)
            assert steps==['verify','decide']
            assert load(folder/'observed.json')==case['observed']
            assert load(folder/'done.json')['conclusion']==row['conclusion']
            print(n,'Recorded model responses. Fresh Python tool returned', [v['output']for v in case['observed']])
    print('Four replayed workflows match. No fresh model calls or Sentry uploads.')
if __name__=='__main__':asyncio.run(replay())
