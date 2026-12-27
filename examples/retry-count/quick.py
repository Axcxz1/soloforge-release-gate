# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "httpx2==2.18.2", "openai==3.76.1"]
# ///
"""Two HTTP-shaped returns and one Sentry chat, entirely in memory.
Place next to green.py and run uv run quick.py or python quick.py with the pins.
This is a transport fixture. There is no inference, bill or Sentry account.
"""
from pathlib import Path
import asyncio
import json
import os
import socket
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "lab"))
from green import SuccessfulPosts
os.environ.update(PYDANTIC_AI_NO_BANNER="1", PYDANTIC_AI_NO_VERSION_CHECK="1")

import httpx2
import sentry_sdk
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.capabilities import RetryOnModelErrors
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider


class Capture(sentry_sdk.transport.Transport):
    def __init__(self):
        super().__init__()
        self.items = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "span":
                self.items.extend(json.loads(item.get_bytes())["items"])


def offline(*args, **kwargs):
    raise RuntimeError("The fixture must stay offline")


async def run():
    socket.socket.connect = socket.socket.connect_ex = socket.create_connection = offline
    sink = Capture()
    sentry_sdk.init(dsn="https://abc@localhost/1", transport=sink,
                    before_send_span=SuccessfulPosts(), traces_sample_rate=1,
                    send_client_reports=False, auto_session_tracking=False,
                    data_collection={"gen_ai": {"inputs": False, "outputs": False}})
    totals = []

    def fake(req):
        assert req.url.host == "example.invalid" and req.method == "POST"
        i = len(totals)
        reply, a, b = [("Draft", 11, 3), ("Done", 17, 5)][i]
        totals.append(a + b)
        answer = dict(role="assistant", content=reply)
        return httpx2.Response(200, json=dict(id=f"r{i}", object="chat.completion",
                 created=1700000000, model="fixture", choices=[dict(index=0, message=answer,
                 finish_reason="stop")], usage=dict(prompt_tokens=a, completion_tokens=b, total_tokens=a+b)))

    def needs_work(r: ModelResponse) -> bool:
        return r.text == "Draft"

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(fake), trust_env=False) as http:
        client = AsyncOpenAI(api_key="unused", base_url="https://example.invalid/v1",
                             http_client=http, max_retries=0)
        model = OpenAIChatModel("fixture", provider=OpenAIProvider(openai_client=client))
        retry = RetryOnModelErrors(retry_on=needs_work, initial_delay=0, max_attempts=2)
        result = await Agent(model, capabilities=[retry]).run("Check the draft.")
    sentry_sdk.flush(timeout=4)
    facts = [{k: a["value"] for k, a in s["attributes"].items()} for s in sink.items]
    chats = [r for r in facts if r["sentry.op"] == "gen_ai.chat"]
    answer = dict(answer=result.output, receipts=totals, chats=len(chats),
                  returned=chats[0]["retry.returned"],
                  native_chat_sum=sum(r.get("gen_ai.usage.total_tokens", 0) for r in chats))
    print(json.dumps(answer))
    if answer != {"answer":"Done","receipts":[14,22],"chats":1,"returned":2,"native_chat_sum":22}:
        raise ValueError("Check the pinned versions before comparing.")


if __name__ == "__main__":
    asyncio.run(run())

