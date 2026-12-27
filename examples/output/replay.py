# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "openai==3.76.1", "httpx2==2.18.2", "pydantic==2.14.4"]
# ///
"""Runs Pydantic AI, the local Sentry integration and disposable SQLite queues.
No remote service. The arguments to decide() come from prior model calls.
Pass --all for the 33-case panel and the controlled fixtures.
"""
from pathlib import Path
import asyncio,sys,json,runpy
base=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(base))
if not __debug__:raise RuntimeError("This check requires a normal interpreter with assertions.")
from pairs import run,read
import lane
from check import check_manifest
async def main():
    full='--all'in sys.argv
    subset=None if full else {9525933}
    check_manifest()
    got=await run(base/'records',focus=subset)
    selected=[q for q in read(base/'policies.json')if subset is None or q['id']in subset]
    assert got==selected,'replay did not match'
    print('\nDjango #15916 | replay | first and reversed reviews')
    for row in got:
        if row['id']==9525933 and row['order']=='second':
            counts=row['totals']
            view=lambda seq:[{'A':1,'B':2,'AB':3}[x]for x in seq]
            print(row['mode'].ljust(8),'labels',row['raw'],'origins',view(row['mapped']),'approved',view([row['accepted']]),'SQLite',view(row['written']))
            print(' '*8,'native tools',counts['native'],'bodies',counts['bodies'],'rejected',counts['declined'],'markers',counts['writes'])
    print('Matched',len(got),'recorded policy outcomes, with and without output observation.')
    if full:
        import single_run
        one_run=await single_run.grid()
        assert one_run==read(base/'single.json')
        print('\nNow the ten scripted control cases. These do not describe a field failure rate.')
        more=await lane.test()
        expected=next(k['rows']for k in read(base/'matrix.json')if k['sdk']=='3.1.0'and k['pydantic']=='2.84.0')
        # SQLite insert reports are tuples in memory and arrays in JSON.
        assert json.loads(json.dumps(more))==expected
    print('\nAll model replies are recorded or scripted. No new inference or outbound telemetry.')
if __name__=='__main__':
    asyncio.run(main())

