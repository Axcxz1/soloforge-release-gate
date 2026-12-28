# The next reader was the model

[Inspect all 16 sessions](https://axcxz1.github.io/soloforge-release-gate/voice.html) · [One Sentry span tree](https://axcxz1.github.io/soloforge-release-gate/proof/voice-tree.jpg) · [All four groups](https://axcxz1.github.io/soloforge-release-gate/proof/voice-groups.jpg) · [Download](https://axcxz1.github.io/soloforge-release-gate/voice.zip)

With a revised transcript, LiveKit recorded only the final day. In four runs with default preemptive generation and a shared LangGraph checkpoint, both days reached the next model call. The same final day reached the model on all four runs with preemptive generation disabled, this time on its own.

## Start with the evidence

Run `python verify.py` with Python 3.11 or later from this directory. This path uses only the standard library. It checks the file inventory, the recorded session histories, the graph checkpoints, the message arrays entering the scripted chat model and the Sentry SDK span records. It compares these with 76 observations and four group totals read back from Sentry Explore. No credentials or network required.

For session 872401, compare these [five observations](https://axcxz1.github.io/soloforge-release-gate/proof/voice-day.jpg) with the [same inputs and preview disabled](https://axcxz1.github.io/soloforge-release-gate/proof/voice-no-preview.jpg). Use the last `model_inputs` entry in `sessions.json` to see the actual messages passed into the follow-up. The words inside assistant echoes do not count as separate preferences. Day labels in Explore represent the ordered human messages matching the two fixed preferences. The question itself contains neither day.

## Run the frameworks locally

Tested under Python 3.12.14 on Windows. Use a fresh environment. The packages include native dependencies and the initial install requires network access.

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe trace_voice.py > fresh.json
.venv\Scripts\python.exe verify.py fresh.json
```

For macOS or Linux, substitute `.venv/bin/python`. No live model, microphone, room connection, Sentry account or external action is needed. The recorder uses an in-memory SDK transport. Leave application tracing environment variables unset. The optional `--keep-spans` retains SDK identifiers on the machine and is unnecessary for verification. A new run is checked against its own inputs. It is never attributed to the cloud captures. Scheduler and model latency can change the result.

## How a day gets into memory

The [original report](https://github.com/livekit/agents/issues/5924) describes state changes during speculative generation. This is a separate controlled reproduction using public interfaces, not a production incident report. The framework code was unchanged. The five installed source files are compared with the [LiveKit Agents 1.9.7 source](https://github.com/livekit/agents/tree/44e070327a8064664f8abdfeb1150505781f44c7) in `verify-release.json`.

1. A synthetic `Agent.stt_node` emits speech start, provisional text, final text and speech end. Events enter the queue consecutively without a sleep or waiting for model completion. The [preflight callback](https://github.com/livekit/agents/blob/44e070327a8064664f8abdfeb1150505781f44c7/livekit-agents/livekit/agents/voice/audio_recognition.py#L1430-L1468) can [start a reply](https://github.com/livekit/agents/blob/44e070327a8064664f8abdfeb1150505781f44c7/livekit-agents/livekit/agents/voice/agent_activity.py#L3215-L3259) with scheduling deferred.
2. The [adapter](https://github.com/livekit/agents/blob/44e070327a8064664f8abdfeb1150505781f44c7/livekit-plugins/livekit-plugins-langchain/livekit/plugins/langchain/langgraph.py#L119-L141) streams a real LangGraph graph. A change can [invalidate that reply](https://github.com/livekit/agents/blob/44e070327a8064664f8abdfeb1150505781f44c7/livekit-agents/livekit/agents/voice/agent_activity.py#L3650-L3699). We read the in-memory checkpoint and session history after the turn settles, before the follow-up. We never write an early queue entry or edit the checkpoint ourselves.
3. The follow-up is identical across conditions. A LangChain `on_chat_model_start` callback independently records what entered `GenericFakeChatModel`. The scripted reply echoes the current input. It cannot measure whether a real model would act on a discarded day.

Preemptive generation defaults to on. This test explicitly configures STT turn detection, no VAD, and, where specified, an `InMemorySaver` using the same thread across turns. A fresh session and a new graph isolate each run. Both day assignments run in forward and reverse condition order. The four observations per condition are repetitions. The setup favors quick graph execution. It cannot estimate production rates or durability across process restarts.

## Read the Sentry data

The SDK recorded a single batch trace with 16 session segments and 132 manual spans. Each segment is labeled with a synthetic sequence number. `sdk.json` removes identifiers and uses milliseconds relative to each segment. The script captures spans locally. A separate publishing step sent only allowlisted manual fields with their original timestamps to the challenge project. Timings on the observation spans measure the probes, not model inference. No generated token usage was assigned to scripted calls.

| Export | How to read it |
|---|---|
| `cloud/voice-rows-1.json` and `voice-rows-2.json` | Group `voice.observe` by `check.sequence`, `voice.step` and `voice.days`. Each present combination has count 1. No checkpoint row is expected when memory is disabled. |
| `cloud/voice-day.json` and `voice-no-preview.json` | Two single-session selections, grouped by step and day. |
| `cloud/voice-groups.json` | One `voice.compare` per session. For each scenario, sum the indicators for the alternative date in the session, checkpoint and follow-up input. In the unchanged group the alternative date was never proposed. A missing memory measurement is unavailable, not zero. |
| `cloud/voice-tree.json` | Caption and duration text from the expanded first session in the Sentry trace. The leading 8 is its number of children. |

The experiment follows the public report. It does not establish a new upstream discovery, reproduce a specific customer's call or test a proposed upstream patch. Its sessions are separate from the patch-review sample.
