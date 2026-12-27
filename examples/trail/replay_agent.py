"""No credentials. Replay Pydantic AI from recorded responses, run both Python implementations again."""
from pathlib import Path
import sys,asyncio,tempfile
home=Path(__file__).resolve().parent
sys.path[:0]=[str(home/'engine'),str(home/'modules')]
from route_agent import read,setup,run
from recorder import isolate
async def main():
    sink=setup();isolate()
    with tempfile.TemporaryDirectory()as d:
        for saved in read(home/'fresh/answers.json'):
            item=saved['done']['item'];q=Path(d)/str(item['sequence'])
            await run(item,sink,q,'replay',saved)
            assert read(q/'done.json')['answer']==saved['done']['answer']
            assert read(q/'observed.json')==saved['actual']
        print('Six recorded model flows. Python executed the tool calls on fresh interpreters. No new calls or uploads.')
if __name__=='__main__':asyncio.run(main())
