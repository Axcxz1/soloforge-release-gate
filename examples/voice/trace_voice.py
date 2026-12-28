"""Minimal feasibility check. No media, network, external tools, or model API."""

import asyncio, json, time, sys
from pathlib import Path
import sentry_sdk as sdk


class Offline(sdk.transport.Transport):
    """Retain real SDK spans in memory. There is no network transport."""

    def __init__(self):
        super().__init__()
        self.rows = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "span":
                self.rows.extend(json.loads(item.get_bytes())["items"])


def local_sdk():
    output = Offline()

    def select(span, hint):
        safe = {
            k: span[k]
            for k in (
                "name",
                "trace_id",
                "span_id",
                "parent_span_id",
                "start_timestamp",
                "end_timestamp",
                "status",
                "is_segment",
            )
            if k in span
        }
        safe["attributes"] = {
            k: v
            for k, v in span["attributes"].items()
            if k.startswith(("check.", "voice.", "gate."))
            or k in ("sentry.op", "sentry.origin")
        }
        return safe

    sdk.init(
        dsn="https://abc@localhost/1",
        transport=output,
        default_integrations=False,
        auto_enabling_integrations=False,
        traces_sample_rate=1.0,
        auto_session_tracking=False,
        trace_propagation_targets=[],
        send_client_reports=False,
        before_send_span=select,
    )
    return output


def human(values):
    return [v for role, v in values if role in ("human", "user") and v in (A, B)]


def days(values):
    return " + ".join("Wed" if d == A else "Thu" for d in human(values)) or "None"


from langchain_core.callbacks import BaseCallbackHandler
from importlib.metadata import version
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.graph import START, END, MessagesState, StateGraph
from langgraph.checkpoint.memory import InMemorySaver
from livekit.agents import Agent, AgentSession
from livekit.agents import stt


class SyntheticRecognizer(stt.STT):
    def __init__(self):
        super().__init__(
            capabilities=stt.STTCapabilities(streaming=True, interim_results=True)
        )

    async def _recognize_impl(self, *args, **kwargs):
        raise AssertionError("Unexpected physical audio")


class SyntheticInput(Agent):
    def __init__(self):
        super().__init__(instructions="")
        self.events = asyncio.Queue()

    async def stt_node(self, audio, model_settings):
        while True:
            ev = await self.events.get()
            if ev is None:
                return
            yield ev

    def send(self, name, words=None):
        alts = (
            []
            if not words
            else [stt.SpeechData(language="en", text=words, confidence=1.0)]
        )
        self.events.put_nowait(
            stt.SpeechEvent(type=getattr(stt.SpeechEventType, name), alternatives=alts)
        )


from livekit.plugins.langchain import LLMAdapter

A = "I prefer Wednesday."
B = "I prefer Thursday."
Q = "What was my confirmed day?"


async def test(enabled, changed, memory, A, B, labels):
    def span(op, name, **tags):
        return sdk.start_span(
            name=name, attributes={"sentry.op": "voice." + op, **labels, **tags}
        )

    def inspect(step, items):
        with span(
            "observe",
            step + ": " + days(items),
            **{
                "voice.step": step,
                "voice.days": days(items),
                "check.day_count": len(human(items)),
            },
        ):
            pass

    history = []
    observed = []

    class InputWitness(BaseCallbackHandler):
        def on_chat_model_start(self, serialized, messages, **kwargs):
            observed.append([[m.type, m.content] for m in messages[0]])
            values = observed[-1]
            if values[-1][1] == Q:
                inspect("5 Next model input", values)
            else:
                with span(
                    "model",
                    "Scripted input: " + days(values),
                    **{"voice.days": days(values)},
                ):
                    pass

    cfg = {"configurable": {"thread_id": "local-trial"}}
    trace = []
    ts = time.perf_counter()

    def mark(name):
        trace.append([name, round(1000 * (time.perf_counter() - ts), 3)])

    async def reply(state: MessagesState):
        messages = state["messages"]
        history.append([[m.type, m.content] for m in messages])
        mark("graph input")
        current = messages[-1].content
        # The stub only echoes the current utterance. It never uses an older message.
        output = AIMessage(content="Read: " + current)
        llm = GenericFakeChatModel(messages=iter([output]))
        return {
            "messages": [
                await llm.ainvoke(messages, config={"callbacks": [InputWitness()]})
            ]
        }

    graph = (
        StateGraph(MessagesState)
        .add_node("reply", reply)
        .add_edge(START, "reply")
        .add_edge("reply", END)
        .compile(checkpointer=InMemorySaver() if memory else None)
    )
    adapter = LLMAdapter(graph, config=cfg)
    recognizer = SyntheticRecognizer()
    agent = SyntheticInput()
    handling = {"turn_detection": "stt"}
    if enabled is not None:
        handling["preemptive_generation"] = {"enabled": enabled}
    session = AgentSession(
        llm=adapter, stt=recognizer, vad=None, turn_handling=handling
    )
    ready = asyncio.Event()

    def settled(ev):
        if ev.item.type == "message" and ev.item.role == "assistant":
            ready.set()

    session.on("conversation_item_added", settled)
    await session.start(agent, record=False)
    try:
        pre = A if changed else B
        mark("provisional input")
        inspect("1 Tentative", [["user", pre]])
        inspect("2 Confirmed", [["user", B]])
        agent.send("START_OF_SPEECH")
        agent.send("PREFLIGHT_TRANSCRIPT", pre)
        mark("final input")
        agent.send("FINAL_TRANSCRIPT", B)
        agent.send("END_OF_SPEECH")
        await asyncio.wait_for(ready.wait(), 6)
        await asyncio.wait_for(session.wait_for_idle(), 5)
        mark("turn settled")
        session_before = [
            [m.role, m.text_content]
            for m in session.history.items
            if m.type == "message" and m.role in ("user", "assistant")
        ]
        inspect("3 Session", session_before)
        saved_before = (
            [
                [m.type, m.content]
                for m in (await graph.aget_state(cfg)).values.get("messages", [])
            ]
            if memory
            else None
        )
        if memory:
            inspect("4 Checkpoint", saved_before)
        sh = session.generate_reply(user_input=Q)
        await asyncio.wait_for(sh.wait_for_playout(), 5)
        visible = [
            [m.role, m.text_content]
            for m in session.history.items
            if m.type == "message" and m.role in ["user", "assistant"]
        ]
        committed = (
            [
                [m.type, m.content]
                for m in (await graph.aget_state(cfg)).values.get("messages", [])
            ]
            if memory
            else None
        )
        assert observed[-1][-1] == ["human", Q]
        fields = {
            "check.session": int(A in human(session_before)),
            "check.next": int(A in human(observed[-1])),
            "check.confirmed": int(B in human(observed[-1])),
            "check.calls": len(observed),
        }
        if memory:
            fields["check.saved"] = int(A in human(saved_before))
        with span("compare", "Compare the other day", **fields):
            pass
        return dict(
            session_before=session_before,
            saved_before=saved_before,
            measures=fields,
            control=[enabled, changed, memory],
            provisional=pre,
            confirmed=B,
            alternative=A,
            model_inputs=observed,
            visible=visible,
            graph_calls=history,
            checkpoint=committed,
            marks=trace,
        )
    finally:
        agent.events.put_nowait(None)
        await session.aclose()


async def main():
    collect = local_sdk()
    cases = []
    short = "--trial" in sys.argv
    write_private = "--keep-spans" in sys.argv
    names = ["1 Revised", "2 No preview", "3 Unchanged", "4 No memory"]
    plan = [
        (None, True, True),
        (False, True, True),
        (None, False, True),
        (None, True, False),
    ]
    for a, b in ((A, B), (B, A)):
        for sequence in (plan, plan[::-1]):
            for variant in sequence:
                if short and len(cases) >= 1:
                    continue
                n = 872401 + len(cases)
                labels = {
                    "gate.scenario": names[plan.index(variant)],
                    "check.sequence": n,
                    "voice.run": "weekday-28",
                    "voice.mode": "scripted",
                }
                with sdk.start_span(
                    name="Which day reached the next turn?",
                    attributes={"sentry.op": "voice.session", **labels},
                ):
                    c = await test(*variant, a, b, labels)
                sdk.flush(timeout=5)
                c["sequence"] = n
                c["case"] = labels["gate.scenario"]
                assert c["model_inputs"] == c["graph_calls"]
                assert c["visible"] == [
                    ["user", b],
                    ["assistant", "Read: " + b],
                    ["user", Q],
                    ["assistant", "Read: " + Q],
                ]
                c["obsolete_in_followup"] = any(
                    m[1] == a for m in c["model_inputs"][-1]
                )
                c["obsolete_in_snapshot"] = (
                    None
                    if not c["checkpoint"]
                    else any(m[1] == a for m in c["checkpoint"])
                )
                cases.append(c)
    sdk.flush(timeout=8)
    if write_private:
        p = Path(__file__).resolve().parent / (
            "trial-spans.json" if short else "captured-spans.json"
        )
        with p.open("x", encoding="utf-8") as f:
            json.dump(collect.rows, f)
    print(
        json.dumps(
            dict(
                span_count=len(collect.rows),
                versions={
                    p: version(p)
                    for p in (
                        "livekit-agents",
                        "livekit-plugins-langchain",
                        "langgraph",
                        "langchain-core",
                        "sentry-sdk",
                    )
                },
                cases=cases,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
