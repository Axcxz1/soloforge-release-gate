# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "openai==3.76.1", "httpx2==2.18.2", "pydantic==2.14.4"]
# ///
"""Re-run the application with recorded model responses and new SQLite files.
Optional --source-directory supplies cards rebuilt with confirm_source.py.
"""
import asyncio,sys,json,collections,argparse
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'app'));sys.path.insert(1,str(here))
sys.dont_write_bytecode=True
from verify import checksums,load,sha,design
from recorder import setup,isolate,decode
from transport import solve
async def replay(ids,folder):
    isolate()
    sink=setup()
    _,jobs,registry=design()
    marked=0;replaced=0
    for seq in ids:
        item=jobs[seq//2];rec=load(here/'runs'/f'{seq}.json')
        if folder:
            card=load(folder/f"{item['number']}.json")
            assert card['number']==item['number']and card['flip']==item['flip']
            assert sha({k:v for k,v in card.items()if k not in ('number','flip')})==item['view']
        else:
            card={k:item[k]for k in ('title','number','flip','key')}
            card['views']=[{'full':m,'delta':m}for m in item['hashes']]
        mock=rec if folder else {**rec,'input':[]}
        def grader(n):return registry[card['key']][n-1]['resolved']
        for observe in (False,True):
            got,nodes=await solve(card,seq%2,sink,grader,record=mock,watch=observe)
            for k in ('actions','format','positions','nominees','checks','result','db','responses','sequence','order','start'):
                assert got[k]==rec[k],(seq,k)
            if folder:
                assert got['input']==rec['input'];marked+=len(got['input'])
            ops=collections.Counter(decode(v)['sentry.op']for v in nodes)
            assert ops['gen_ai.chat']==len(rec['responses']) and ops['gen_ai.execute_tool']==1
            assert ops['output.body']==ops['output.process']==int(observe)*len(rec['nominees'])
        from unittest.mock import patch
        import repaired,transport
        with patch.object(transport,'review',repaired.review):
            safe,_=await solve(card,seq%2,sink,grader,record=mock,watch=True)
        assert safe['db']=={'inside':[],'key':[],'after':rec['db']['after']}
        for k in ('actions','result','checks','nominees','positions','responses'):
            assert safe[k]==rec[k]
        if folder:
            assert safe['input']==rec['input'];marked+=len(safe['input'])
        replaced+=int(bool(rec['result']) and rec['result']not in rec['db']['key'])
        if seq==ids[0] or seq==66066:
            print('Review',seq,'positions',rec['positions'],'stable IDs',rec['nominees'],'checks',rec['checks'])
            print('Stored rows',got['db'],'| accepted',rec['result']or'HOLD')
            print('Chat, ordinary tool, output body, output processing:',ops['gen_ai.chat'],ops['gen_ai.execute_tool'],ops['output.body'],ops['output.process'])
    print('Verified',len(ids),'episodes with and without custom observation in',len(ids)*2,'executions.')
    print('Also checked',len(ids),'late-only executions with the early writes removed.')
    if len(ids)==1:print('Did the early unique key displace the final choice?',bool(replaced))
    if folder:print('Checked',marked,'normalized request fingerprints including all three executions.')
    print('Only recorded model responses. No application network traffic, model or Sentry login.')
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',type=int,default=66066)
    parser.add_argument('--source-directory',type=Path)
    parser.add_argument('--all',action='store_true')
    opt=parser.parse_args()
    checksums()
    roster=load(here/'episodes.json')
    assert opt.all or opt.run in roster
    asyncio.run(replay(roster if opt.all else [opt.run],opt.source_directory))
if __name__=='__main__':main()

