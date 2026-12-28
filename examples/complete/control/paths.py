"""Scripted streamed and ordinary completions with a real validator and a SQLite receipt.
Run offline with Python 3.12, pydantic-ai-slim 2.84.0 and sentry-sdk 3.1.0.
A complete tool argument is not permission to commit. No service is contacted.
"""
import os
os.environ.pop("SENTRY_DSN", None)
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"]="1"
os.environ["PYDANTIC_AI_NO_BANNER"]="1"
import asyncio, json, sqlite3, tempfile
from pathlib import Path
from importlib.metadata import version
import sentry_sdk as sdk
from sentry_sdk.transport import Transport
from pydantic_ai import Agent, RunContext, ModelRetry, ToolOutput
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel, DeltaToolCall

class Local(Transport):
    def __init__(self):
        super().__init__()
        self.rows = []
    def capture_envelope(self, env):
        for item in env.items:
            if item.type=="span":
                self.rows.extend(json.loads(item.get_bytes())["items"])

async def run(retry, instrument, mode):
    calls = iter(["A","B"])
    events = []
    async def model(messages, info):
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,{"patch":next(calls)})])
    async def stream_model(messages, info):
        choice = next(calls)
        yield {0: DeltaToolCall(name=info.output_tools[0].name, json_args='{"patch":"'+choice)}
        yield {0: DeltaToolCall(json_args='"}')}
    with tempfile.TemporaryDirectory() as work:
        db = Path(work)/"tickets.db"
        with sqlite3.connect(db) as c:
            c.execute("CREATE TABLE deliveries(lane, patch)")
        c.close()
        def commit(lane, patch):
            with sqlite3.connect(db) as c:
                c.execute("INSERT INTO deliveries VALUES(?,?)", (lane,patch))
            c.close()
        async def stage(ctx: RunContext, patch: str) -> str:
            events.append(["output", patch, ctx.partial_output])
            if not ctx.partial_output:
                if instrument:
                    with sdk.start_span(name="Write the complete output",attributes={"sentry.op":"example.commit"}):
                        commit("complete",patch)
                else:
                    commit("complete",patch)
            return patch
        a=Agent(FunctionModel(model,stream_function=stream_model),output_type=ToolOutput(stage),retries=1)
        @a.output_validator
        async def accept(patch: str)->str:
            if retry and patch=="A":
                events.append(["rejected",patch])
                raise ModelRetry("Please try the other candidate.")
            events.append(["approved",patch])
            return patch
        local.rows.clear()
        with sdk.start_span(name="review"):
            failed=None
            try:
                if mode=="ordinary":
                    result=await a.run("Select a patch.")
                    winner=result.output
                else:
                    async with a.run_stream("Select a patch.") as result:
                        if mode=="output_stream":
                            async for unit in result.stream_output(debounce_by=None):
                                events.append(["fragment_or_result",unit])
                        winner=await result.get_output()
            except Exception as error:
                if type(error).__name__!="UnexpectedModelBehavior" or "retries are not supported" not in str(error):
                    raise
                failed=type(error).__name__
            else:
                commit("approved",winner)
        sdk.flush(timeout=5)
        with sqlite3.connect(db) as c:
            facts={lane:[r[0] for r in c.execute("SELECT patch FROM deliveries WHERE lane=? ORDER BY rowid",(lane,))] for lane in ("complete","approved")}
        c.close()
        ops=[f["attributes"].get("sentry.op",{}).get("value")for f in local.rows]
        assert facts["complete"]==(["A","B"] if retry and mode=="ordinary" else ["A"])
        assert facts["approved"]==(["A"] if not retry else ["B"] if mode=="ordinary" else [])
        assert (failed is not None) == (retry and mode!="ordinary")
        assert ops.count("example.commit")==len(facts["complete"])*int(instrument)
        assert "gen_ai.execute_tool" not in ops
        return dict(mode=mode,exception=failed,retry_requested=retry,explicit_marker=instrument,events=events,commits=facts,ops=ops)
async def main():
    out=[await run(r,i,m) for m in ["ordinary","get_output","output_stream"] for r in [False,True] for i in [False,True]]
    print(json.dumps({"versions":[version("pydantic-ai-slim"),version("sentry-sdk")],"results":out},indent=2))
if __name__=="__main__":
    local=Local()
    sdk.init(dsn="https://example@localhost/1",transport=local,traces_sample_rate=1,auto_session_tracking=False,
        send_client_reports=False,trace_propagation_targets=[],data_collection={"gen_ai":{"inputs":False,"outputs":False}})
    asyncio.run(main())
