# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "httpx2==2.18.2", "openai==3.76.1"]
# ///
"""Same totals, different locations. Reproduce in memory with Python or uv run.

All responses and usage are fixtures. Pydantic AI executes the request loop,
tool calls and rejection policy. Sentry SDK captures real spans. Additional
cases illustrate an unrelated successful request inside a chat.
"""
from pathlib import Path
import asyncio
import json
import os
import socket
import sys
from collections import Counter

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent/"lab")]
from green import SuccessfulPosts
from receipts import record
os.environ.update(PYDANTIC_AI_NO_BANNER="1", PYDANTIC_AI_NO_VERSION_CHECK="1")

import httpx2
import sentry_sdk as sdk
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.capabilities import RetryOnModelErrors
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider


class Capture(sdk.transport.Transport):
    def __init__(self):
        super().__init__()
        self.items = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "span":
                self.items.extend(json.loads(item.get_bytes())["items"])


def offline(*args, **kwargs):
    raise RuntimeError("Offline only")


def scripted(slot, uid):
    message = {"role": "assistant", "content": None}
    if slot in (1, 2):
        name = ("read_scope", "test_parent")[slot-1]
        op = dict(name=name, arguments="{}")
        message["tool_calls"] = [dict(id="op_"+str(uid), type="function", function=op)]
    else:
        message["content"] = "Review" if slot == 3 else "Independent work"
    return dict(id="item-"+str(uid), created=1700000000, model="fixture", object="chat.completion",
                choices=[dict(message=message, index=0, finish_reason="tool_calls" if slot<3 else "stop")],
                usage=dict(prompt_tokens=40,completion_tokens=10,total_tokens=50))


async def experiment(redo, label, with_counter=True):
    seen = []
    calls = []
    returned = []
    transport = Capture()
    hook = SuccessfulPosts()
    sequence=0

    def tag(span, hint):
        nonlocal sequence
        if with_counter:
            hook(span,hint)
        fields = span["attributes"]
        op=fields["sentry.op"]
        fields["locate.sample"]=label
        fields["gate.scenario"]="locate-r1"
        fields["gate.mode"]="control"
        if op=="gen_ai.chat":
            sequence+=1
            fields["locate.step"]=sequence
        return span

    sdk.init(dsn="https://abc@localhost/1", transport=transport, before_send_span=tag,
             traces_sample_rate=1.0, auto_session_tracking=False, send_client_reports=False,
             trace_propagation_targets=[], data_collection={"gen_ai":{"inputs":False,"outputs":False},
             "http_bodies":[],"user_info":False,"stack_frame_variables":False})

    def model(request):
        if request.url.host!="example.invalid" or request.method!="POST":
            raise ValueError("Unexpected endpoint")
        payload=json.loads(request.content)
        if payload["messages"][0].get("content")=="unrelated":
            slot=4
        else:
            slot=1+sum(m["role"]=="tool"for m in payload["messages"])
        seen.append(slot)
        return httpx2.Response(200,json=scripted(slot,len(seen)))

    def repeat(response:ModelResponse) -> bool:
        step=seen[-1]
        return step == redo and seen.count(step)==1

    def read_scope() -> str:
        """Read a code block."""
        calls.append(1)
        return "One unit change."

    def test_parent() -> str:
        """Read the prior evidence."""
        calls.append(2)
        return "One assertion changed."

    async def extra(response):
        if redo==0 and seen==[1]:
            await http.post("https://example.invalid/v1/chat/completions",
                            json={"messages":[{"role":"user","content":"unrelated"}]})

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(model), trust_env=False,
                                  event_hooks={"response":[extra]})as http:
        client=AsyncOpenAI(api_key="unused",base_url="https://example.invalid/v1",
                           http_client=http,max_retries=0)
        class SeparateWork(OpenAIChatModel):
            async def request(self,*a,**kw):
                answer=await super().request(*a,**kw)
                if seen==[1]:
                    await http.post("https://example.invalid/v1/chat/completions",
                                    json={"messages":[{"role":"user","content":"unrelated"}]})
                return answer
        cls=SeparateWork if redo==-1 else OpenAIChatModel
        engine=cls("fixture",provider=OpenAIProvider(openai_client=client))
        retry=RetryOnModelErrors(retry_on=repeat,initial_delay=0,max_attempts=2)
        agent=Agent(engine,name="Location control",tools=[read_scope,test_parent],capabilities=[retry])
        with sdk.new_scope() as scope:
            scope.set_new_propagation_context()
            with sdk.start_span(name="Locate a repeated answer",attributes={"sentry.op":"review.locate"}):
                result=await agent.run("Read the code, inspect the example and suggest an action.")
                tags=record(result)
    sdk.flush(timeout=3)
    frames=sorted(transport.items,key=lambda t:t["start_timestamp"])
    def attr(node):return {k:v["value"]for k,v in node["attributes"].items()}
    chats=[t for t in frames if attr(t)["sentry.op"]=="gen_ai.chat"]
    posts=[t for t in frames if attr(t)["sentry.op"]=="http.client"]
    response_steps=[m for m in result.all_messages()if isinstance(m,ModelResponse)]
    answer=[i for i,m in enumerate(response_steps,1)if m.failed_attempts]
    linked=[sum(p.get("parent_span_id")==c["span_id"] for p in posts)for c in chats]
    flagged=[i for i,n in enumerate(linked,1)if n>1]
    usage=[attr(c)["gen_ai.usage.total_tokens"]for c in chats]
    observed=[attr(c).get("retry.returned")for c in chats]
    # D sends an unrelated nested request inside an HTTP response hook.
    # E sends it inside a single model wrapper, as a sibling of the first HTTP request.
    parents={n["span_id"]:n.get("parent_span_id")for n in frames}
    def path(n):
        while n in parents:
            n=parents[n]
            yield n
    nested=[sum(c["span_id"]in path(p["span_id"])for p in posts)for c in chats]
    if with_counter:assert observed==nested,(label,linked,nested,observed)
    else:assert observed==[None]*3
    assert (len(chats),len(posts),calls,usage)==(3,4,[1,2],[50,50,50])
    assert all(t["status"]=="ok"for t in chats)and all(attr(p)["http.response.status_code"]==200 for p in posts)
    assert len(response_steps)==3 and answer==([redo]if redo>0 else[])
    assert flagged==([redo]if redo>0 else []if redo==0 else [1]),(label,flagged)
    assert [i for i,n in enumerate(nested,1)if n>1]==[max(redo,1)]
    assert [x["locate.step"]for x in tags if x["receipt.rejected"]]==answer
    assert sum(x["receipt.known_tokens"]for x in tags)==50*len(answer)
    summary=dict(receipts=tags,label=label,chat_tokens=usage,chats=len(chats),posts=len(posts),tools=calls,
                  direct=linked,nested=nested,flagged=[i for i,n in enumerate(nested,1)if n>1],failed_attempt_steps=answer,provider_script=seen,
                  counter=observed,answer=result.output)
    return summary,frames


async def run():
    socket.socket.connect=socket.socket.connect_ex=socket.create_connection=offline
    out=[];logs={}
    for label,redo in [("A",2),("B",3),("C",1),("D",0),("E",-1)]:
        baseline,_=await experiment(redo,label,False)
        row,frames=await experiment(redo,label,True)
        assert dict(row,counter=[None]*3)==baseline
        out.append(row);logs[label]=frames
    return out,logs


if __name__=="__main__":
    trials,_=asyncio.run(run())
    print(json.dumps(trials,indent=2))

