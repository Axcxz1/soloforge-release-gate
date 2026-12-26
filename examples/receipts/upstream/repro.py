# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim==2.84.0", "sentry-sdk==3.1.0"]
# ///
"""Reproduce the same-step retry case. Scripted local model, no credentials.

uv run repro.py
uv run repro.py --compare    # exercises a patch on a throwaway SDK copy
"""
from pathlib import Path
import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import types

os.environ.update(PYDANTIC_AI_NO_BANNER="1", PYDANTIC_AI_NO_VERSION_CHECK="1")
here = Path(__file__).resolve().parent
PREFIX = "pydantic_ai.previous_attempts."


def need(ok, why):
    if not ok:
        raise ValueError(why)


def apply_to_copy(dst):
    spec = importlib.util.find_spec("sentry_sdk")
    source = Path(spec.origin).resolve().parent
    pins = json.loads((here / "sources.json").read_bytes())
    need(pins["target"] == "sentry_sdk/integrations/pydantic_ai/spans/ai_client.py", "patch target")
    original = source.parent / pins["target"]
    need(hashlib.sha256(original.read_bytes()).hexdigest() == pins["before"], "expected pinned wheel")
    patch = here / "previous.patch"
    need(hashlib.sha256(patch.read_bytes()).hexdigest() == pins["patch"], "patch contents")
    shutil.copytree(source, dst / "sentry_sdk", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(dst), "apply", "--check", str(patch)], check=True)
    subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(dst), "apply", str(patch)], check=True)
    need(hashlib.sha256((dst / pins["target"]).read_bytes()).hexdigest() == pins["after"], "different result")


def no_network(*a, **kw):
    raise RuntimeError("A network connection is not part of this test")


async def exercise(patched):
    socket.socket.connect = socket.socket.connect_ex = socket.create_connection = no_network
    import sentry_sdk as sdk
    from pydantic_ai import Agent, ModelRetry
    from pydantic_ai.capabilities import AbstractCapability, ModelFallback, RetryOnModelErrors
    from pydantic_ai.messages import ModelResponse, TextPart
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai.usage import RequestUsage

    class Storage(sdk.transport.Transport):
        def __init__(self):
            super().__init__()
            self.spans = []

        def capture_envelope(self, envelope):
            for item in envelope.items:
                if item.type == "span":
                    self.spans.extend(json.loads(item.get_bytes())["items"])

    sink = Storage()
    sdk.init(dsn="https://abc@localhost/1", transport=sink, traces_sample_rate=1,
             auto_session_tracking=False, send_client_reports=False,
             data_collection={"gen_ai": {"inputs": False, "outputs": False}})

    def reject(r: ModelResponse) -> bool:
        return r.text == "First."

    class NewStep(AbstractCapability):
        async def after_model_request(self, ctx, *, request_context, response):
            if reject(response):
                raise ModelRetry("A new step with feedback.")
            return response

    examples = {}
    for mode in ("success", "retry", "fallback", "unavailable", "new-step"):
        seq = []

        async def reply(messages, info):
            first = not seq
            seq.append("first" if first else "second")
            usage = RequestUsage(input_tokens=11, output_tokens=3) if first else RequestUsage(
                input_tokens=17, output_tokens=5)
            if mode == "unavailable" and first:
                usage = RequestUsage(unmeasured_requests=1)
            return ModelResponse(parts=[TextPart("First." if first else "Second.")], usage=usage)

        if mode == "success":
            features = []
        elif mode == "new-step":
            features = [NewStep()]
        elif mode == "fallback":
            features = [ModelFallback(FunctionModel(reply, model_name="alternate"), fallback_on=reject)]
        else:
            features = [RetryOnModelErrors(retry_on=reject, max_attempts=2, initial_delay=0)]
        agent = Agent(FunctionModel(reply, model_name="first-model"), capabilities=features)
        with sdk.new_scope() as scope:
            scope.set_new_propagation_context()
            res = await agent.run("Try the test.")
        sdk.flush(timeout=4)
        answer = next(m for m in reversed(res.all_messages()) if isinstance(m, ModelResponse))
        prior = answer.failed_attempts or []
        u = res.usage
        chats = []
        for item in sink.spans:
            d = {k: v["value"] for k, v in item["attributes"].items()}
            if d.get("sentry.op") == "gen_ai.chat":
                need(not {"gen_ai.request.messages", "gen_ai.response.text"}.intersection(d), "content")
                fields = {k[len(PREFIX):]: v for k, v in d.items() if k.startswith(PREFIX)}
                chats.append([item["status"], d.get("gen_ai.usage.total_tokens"), fields])
        sink.spans.clear()
        record = dict(calls=len(seq), run=u.input_tokens+u.output_tokens, attempts=len(prior),
                      answer=res.output, chats=chats)
        examples[mode] = record
        if mode == "success":
            need(record["calls"] == 1 and chats == [["ok", 14, {}]], "ordinary request")
        elif mode == "new-step":
            need(chats == [["error", None, {}], ["ok", 22, {}]], "separate hook exception")
        else:
            need(len(seq) == 2 and record["answer"] == "Second." and len(prior) == 1, "return")
            need(len(chats) == 1 and chats[0][:2] == ["ok", 22], "native field")
            expected = {}
            if patched:
                if mode == "unavailable":
                    expected = {"count": 1, "unknown": 1}
                else:
                    expected = {"count": 1, "unknown": 0, "reported_tokens": 14}
            need(chats[0][2] == expected, (mode, chats, expected))
            if mode != "unavailable":
                need(record["run"] == 36, "framework run usage")
    if patched:
        from sentry_sdk.integrations.pydantic_ai.spans.ai_client import _set_previous_attempt_data
        record = {}
        target = types.SimpleNamespace(set_attribute=record.__setitem__)
        _set_previous_attempt_data(target, None)
        _set_previous_attempt_data(target, types.SimpleNamespace())
        _set_previous_attempt_data(target, types.SimpleNamespace(failed_attempts=[]))
        need(not record, "ordinary versions must retain identical data")
        _set_previous_attempt_data(target, types.SimpleNamespace(failed_attempts=[
            types.SimpleNamespace(usage=None),
            types.SimpleNamespace(usage=RequestUsage(input_tokens=7, output_tokens=2, cache_read_tokens=5)),
            types.SimpleNamespace(usage=types.SimpleNamespace(input_tokens=-1, output_tokens=7)),
            types.SimpleNamespace(usage=RequestUsage(input_tokens=12, output_tokens=6)),
        ]))
        need(record == {PREFIX+"count": 4, PREFIX+"unknown": 2, PREFIX+"reported_tokens": 27},
             "mixed attempts")
    return examples


def compare():
    with tempfile.TemporaryDirectory() as tmp:
        dst = Path(tmp)
        apply_to_copy(dst)
        results = []
        for modified in (False, True):
            cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve())]
            if modified:
                cmd += ["--copied"]
            results.append(json.loads(subprocess.check_output(cmd, cwd=dst)))
        baseline, candidate = results
        for key in baseline:
            a, b = baseline[key], candidate[key]
            need(len(a["chats"]) == len(b["chats"]), key)
            normalized = dict(b, chats=[v[:2]+[{}] for v in b["chats"]])
            need(a == normalized, "control changed " + key)
        return {"installed": baseline, "copy": candidate}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--copied", action="store_true", help=argparse.SUPPRESS)
    opt = parser.parse_args()
    if opt.copied:
        need((Path.cwd() / "sentry_sdk/__init__.py").is_file(), "temporary copy expected")
        sys.path.insert(0, str(Path.cwd()))
    print(json.dumps(compare() if opt.compare else asyncio.run(exercise(opt.copied)), indent=2))

