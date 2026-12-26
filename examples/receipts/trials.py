"""Run four actual integrations against the same offline OpenAI-shaped fixtures.

All requests in this file are intercepted by a MockTransport. Expected usage
is also counted independently on the fixture side. No credentials required.
"""
from pathlib import Path
import argparse
import asyncio
import importlib.metadata as meta
import json
import os
import socket
import sys

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", PYDANTIC_AI_NO_BANNER="1",
                  PYDANTIC_AI_NO_VERSION_CHECK="1", LANGSMITH_TRACING="false",
                  LANGCHAIN_TRACING_V2="false")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx2
import sentry_sdk as sdk
from openai import AsyncOpenAI
from agents import Agent as OAgent, Runner, RunConfig, OpenAIChatCompletionsModel
from langchain_openai import ChatOpenAI
from pydantic_ai import Agent, ModelRetry, RetryModelRequest
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.capabilities.retry_on_model_errors import RetryOnModelErrors
from pydantic_ai.capabilities.model_fallback import ModelFallback
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.messages import ModelResponse

from usage_audit import Window

MODEL = "example-model"
TASK = "Give the unit."
COMMON = ("normal", "after-return", "after-receipt", "http-503",
          "503-then-200", "cancel", "no-usage")
PYDANTIC = ("retry-in", "retry-out", "reject-in", "reject-out",
            "native-retry", "native-fallback")
FAMILIES = ("openai", "agents", "langchain", "pydantic")
DEPS = ("openai", "openai-agents", "sentry-sdk", "pydantic-ai-slim", "langchain-core",
        "langchain-openai", "langchain", "httpx2")


class Sink(sdk.transport.Transport):
    def __init__(self):
        super().__init__()
        self.spans = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "span":
                self.spans.extend(json.loads(item.get_bytes())["items"])


class CheckedAnswer(Exception):
    """Reject at a controlled application boundary."""


class Service:
    def __init__(self, scenario):
        self.scenario = scenario
        self.attempts = []
        self.ready = asyncio.Event()
        self.billed_units = []

    async def respond(self, request):
        assert request.url.host == "example.invalid" and request.url.path == "/v1/chat/completions"
        if self.scenario == "cancel":
            self.attempts.append("cancel")
            self.ready.set()
            await asyncio.Event().wait()
            raise AssertionError("Cancellation control resumed unexpectedly")
        if self.scenario == "http-503" or (self.scenario == "503-then-200" and not self.attempts):
            self.attempts.append(503)
            return httpx2.Response(503, headers={"retry-after-ms": "1"},
                                   json={"error": {"message": "Fixture unavailable"}})
        k = self.attempts.count(200)
        self.attempts.append(200)
        values = ((11, 3, "Unclear."), (17, 5, "Metres."))
        a, b, answer = values[k]
        body = dict(id=f"example-{k}", object="chat.completion", created=1700000000,
                    model=MODEL, choices=[dict(index=0, finish_reason="stop",
                    message=dict(role="assistant", content=answer))])
        if self.scenario != "no-usage":
            body["usage"] = dict(prompt_tokens=a, completion_tokens=b, total_tokens=a+b)
            self.billed_units.append(a+b)
        else:
            self.billed_units.append(None)
        return httpx2.Response(200, json=body)

    async def reject_in_client(self, reply):
        # Simulate an app that checks a completed answer in its HTTP callback.
        # This controlled fault is not a claim that the SDK invented the error.
        if self.scenario == "after-receipt":
            await reply.aread()
            if reply.json()["choices"][0]["message"]["content"] == "Unclear.":
                raise CheckedAnswer("Application rejected this answer in the client")


async def pydantic(client, scenario):
    provider = OpenAIProvider(openai_client=client)
    model = OpenAIChatModel(MODEL, provider=provider)

    class Policy(AbstractCapability):
        async def after_model_request(self, ctx, *, request_context, response):
            if scenario == "retry-in" and response.text == "Unclear.":
                raise ModelRetry("Be specific.")
            if scenario == "reject-in":
                raise CheckedAnswer("Application stopped inside the hook")
            return response

    def vague(r: ModelResponse) -> bool:
        return r.text == "Unclear."

    caps = [Policy()]
    if scenario == "native-retry":
        caps = [RetryOnModelErrors(retry_on=vague, initial_delay=0, max_attempts=2)]
    if scenario == "native-fallback":
        other = OpenAIChatModel("example-alternative", provider=provider)
        caps = [ModelFallback(other, fallback_on=vague)]
    agent = Agent(model, name="Unit", capabilities=caps, retries=1)

    @agent.output_validator
    def validate(answer: str) -> str:
        if scenario == "retry-out" and answer == "Unclear.":
            raise ModelRetry("Be specific.")
        if scenario == "reject-out":
            raise CheckedAnswer("Application stopped in output validation")
        return answer

    return (await agent.run(TASK)).output


async def invoke(family, client, scenario):
    if family == "openai":
        r = await client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": TASK}])
        answer = r.choices[0].message.content
    elif family == "agents":
        a = OAgent(name="Unit", model=OpenAIChatCompletionsModel(MODEL, client))
        r = await Runner.run(a, TASK, run_config=RunConfig(tracing_disabled=True))
        answer = r.final_output
    elif family == "langchain":
        m = ChatOpenAI(model=MODEL, api_key="unused", base_url="https://example.invalid/v1",
                       use_responses_api=False, max_retries=0,
                       async_client=client.chat.completions, root_async_client=client)
        answer = (await m.ainvoke(TASK)).content
    else:
        answer = await pydantic(client, scenario)
    if scenario == "after-return":
        raise CheckedAnswer("Application rejected it after the framework returned")
    return answer


async def run_one(family, scenario, sink, enabled=True):
    w = Window()
    server = Service(scenario)
    hooks = ([w.buffered_chat] if enabled else []) + [server.reject_in_client]
    transport = httpx2.MockTransport(server.respond)
    state = "ok"
    output = None
    with sdk.new_scope() as scope:
        scope.set_new_propagation_context()
        async with httpx2.AsyncClient(
            transport=transport, event_hooks={"response": hooks}, trust_env=False,
        ) as http:
            client = AsyncOpenAI(
                api_key="unused", base_url="https://example.invalid/v1",
                http_client=http, max_retries=int(scenario == "503-then-200"))
            task = asyncio.create_task(invoke(family, client, scenario))
            if scenario == "cancel":
                waiter = asyncio.create_task(server.ready.wait())
                await asyncio.wait((task, waiter), timeout=4, return_when=asyncio.FIRST_COMPLETED)
                waiter.cancel()
                task.cancel()
            try:
                output = await asyncio.wait_for(task, 12)
            except (Exception, asyncio.CancelledError) as exc:
                state = type(exc).__name__
                if os.environ.get("ECHO_FIXTURE") and not server.attempts:
                    print(family, scenario, state, str(exc)[:210], file=sys.stderr)
    sdk.flush(timeout=4)
    rows, sink.spans = sink.spans, []
    chats = []
    for s in rows:
        d = {k: a["value"] for k, a in s["attributes"].items()}
        if d.get("sentry.op") != "gen_ai.chat":
            continue
        if enabled:
            w.chat(s)
        assert not {"gen_ai.response.text", "gen_ai.request.messages",
                    "gen_ai.tool.call.arguments", "gen_ai.output.messages"}.intersection(d)
        chats.append(dict(status=s["status"], origin=d.get("sentry.origin"),
                          input=d.get("gen_ai.usage.input_tokens"),
                          output=d.get("gen_ai.usage.output_tokens"),
                          total=d.get("gen_ai.usage.total_tokens")))
    return dict(family=family, case=scenario, outcome=state, answer=output,
                http=server.attempts, provider=server.billed_units, chats=chats,
                audit=w.verdict() if enabled else None)


def offline(*a, **kw):
    raise RuntimeError("Unexpected network call outside the offline fixture")


async def suite(args):
    socket.socket.connect = socket.socket.connect_ex = socket.create_connection = offline
    sink = Sink()
    sdk.init(dsn="https://abc@localhost/1", transport=sink, traces_sample_rate=1,
             send_client_reports=False, auto_session_tracking=False, trace_propagation_targets=[],
             data_collection={"gen_ai": {"inputs": False, "outputs": False}, "user_info": False,
                              "stack_frame_variables": False, "http_bodies": []})
    results = []
    for family in FAMILIES:
        cases = COMMON + (PYDANTIC if family == "pydantic" else ())
        for case in cases:
            if args.quick and case != "normal":
                continue
            r = await run_one(family, case, sink)
            alt = await run_one(family, case, sink, False)
            r["changed"] = [k for k in alt if k != "audit" and alt[k] != r[k]]
            print(family, case, r["outcome"], r["http"], r["provider"],
                  [(s["origin"],s["status"],s["total"]) for s in r["chats"]],
                  r["audit"]["result"], r["changed"], flush=True)
            results.append(r)
    if args.save:
        report = dict(versions={k: meta.version(k) for k in DEPS}, rows=results)
        args.save.write_text(json.dumps(report, sort_keys=True, ensure_ascii=True, indent=2) + "\n",
                             encoding="utf8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--save", type=Path)
    asyncio.run(suite(ap.parse_args()))

