# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim==2.84.0", "sentry-sdk==3.1.0"]
# ///
"""Move one check. No credentials, HTTP client, paid model, prompts or external events.

Usage values are deliberately scripted for this reproducer, not live observations.
Run with uv run minimal.py or use the pinned packages and python minimal.py.
"""
import asyncio
import json
import os
import socket

os.environ["PYDANTIC_AI_NO_BANNER"] = "1"
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"] = "1"

import sentry_sdk
from pydantic_ai import Agent, ModelRetry
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import RequestUsage


class LocalOnly(sentry_sdk.transport.Transport):
    def __init__(self):
        super().__init__()
        self.items = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "span":
                self.items.extend(json.loads(item.get_bytes())["items"])


def no_network(*args, **kwargs):
    raise RuntimeError("No connection is needed for this test")


def review(reply):
    if reply == "first":
        raise ModelRetry("Please correct your first answer.")
    return reply


async def try_position(position, sink):
    replies = iter([("first", 11, 3), ("second", 17, 5)])
    seen = []

    async def respond(messages, info):
        answer, tokens_in, tokens_out = next(replies)
        seen.append((tokens_in, tokens_out))
        usage = RequestUsage(input_tokens=tokens_in, output_tokens=tokens_out)
        return ModelResponse(parts=[TextPart(answer)], usage=usage)

    class Check(AbstractCapability):
        async def after_model_request(self, ctx, *, request_context, response):
            if position == "inside":
                review(response.text)
            return response

    agent = Agent(FunctionModel(respond), name="Example", capabilities=[Check()])

    @agent.output_validator
    def check_output(answer: str) -> str:
        return review(answer) if position == "outside" else answer

    with sentry_sdk.new_scope() as scope:
        scope.set_new_propagation_context()
        result = await agent.run("Try the example.")
    sentry_sdk.flush(timeout=3)
    usage = result.usage
    chats = []
    for span in sink.items:
        values = {k: v["value"] for k, v in span["attributes"].items()}
        if values.get("sentry.op") == "gen_ai.chat":
            chats.append((span["status"], values.get("gen_ai.usage.total_tokens")))
    sink.items.clear()
    return dict(output=result.output, fixture_tokens=sum(a + b for a, b in seen),
                framework=usage.input_tokens + usage.output_tokens, chats=chats,
                chat_sum=sum(n for _, n in chats if n is not None))


async def main():
    sink = LocalOnly()
    sentry_sdk.init(dsn="https://abc@localhost/1", transport=sink, traces_sample_rate=1,
                    auto_session_tracking=False, send_client_reports=False,
                    data_collection={"gen_ai": {"inputs": False, "outputs": False}})
    socket.socket.connect = socket.socket.connect_ex = socket.create_connection = no_network
    print(json.dumps({p: await try_position(p, sink) for p in ("inside", "outside")}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
