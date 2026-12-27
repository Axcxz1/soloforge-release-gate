# SoloForge examples

**[Move the 9](decisions/README.md)** · Two small checks, their tests, and the instrumentation behind the current case.

## Earlier formatting study

[Read the case](https://axcxz1.github.io/soloforge-release-gate/review.html) · [Inspect a job](https://axcxz1.github.io/soloforge-release-gate/audit.html#inspect)

- [Rejected answers on the original native chat](second-answer/README.md) · Pydantic AI capability with scripted controls and a socket-free reproduction
- [Before-and-after test evidence](second-look/README.md) · local checks and an example Sentry span
- [Successful HTTP counts](retry-count/README.md) · a separate signal for triage
- [When another successful HTTP call is independent work](locate/README.md) · five paired controls

Earlier experiments remain independently reproducible.

---

# One green chat, two patches

Start with [the interactive case](https://axcxz1.github.io/soloforge-release-gate/retry.html), [the two Python fragments](../try/two_patches.py) or [the Sentry usage checks](receipts/README.md).

The agent's 53.30-second chat contained two successful calls. A retry of the same request introduced a runtime regression. Download [the source archive](../port.zip) for the worker receipts, comparative checks, agent definitions and limitations. The checker has a short [same-step reproduction](receipts/upstream/repro.py) with an optional local SDK proposal.

The earlier case below concerns a separate step after a thrown response-hook exception. It uses different tasks and a different mechanism.

---

# A retry that keeps its history

This folder accompanies [a local Python compatibility agent and its Sentry traces](https://axcxz1.github.io/soloforge-release-gate/placement.html). It shows why model attempts, chat spans and business verdicts can disagree.

## Minimal reproduction

With [uv](https://docs.astral.sh/uv/), run `uv run minimal.py`. Alternatively use a fresh Python 3.12 environment.

```sh
python -m pip install -r requirements.txt
python minimal.py
python last_turn.py
python native_retry.py
```

No hosted model, project DSN or external transmission is needed for these examples. Package installation normally uses the network. The example responses carry **scripted** usage. The SDK integrations and validator invocations are real. The example transport collects spans in memory.

| Script | Expectation on sentry-sdk 3.1.0 and Pydantic AI 2.84.0 |
| --- | --- |
| [minimal.py](minimal.py) | 14 + 22 units in the run. Asking for a correction inside the handler leaves the first chat's native total absent. Asking after it returns records both totals. |
| [last_turn.py](last_turn.py) | A terminal failure may have no later input to inspect. A red chat and a failed agent answer different questions. |
| [native_retry.py](native_retry.py) | Two built-in response policies try a replacement within a single logical chat. The chat is green and records 22. The framework total is 36. |

The first test also reproduced with Sentry 3.0.0 and 3.0.2 and Pydantic AI 2.80.0 in all six pairings. See [version results](versions.json).

## Follow the call

1. Pydantic AI [counts usage](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/_agent_graph.py#L5284-L5313) before the after-model hook.
2. [As documented](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/capabilities/abstract.py#L2116-L2135), `ModelRetry` keeps the rejected response in history to ask for a correction. `RetryModelRequest` instead asks for another attempt.
3. The [Sentry integration](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/__init__.py#L55-L70) waits for the handler to return. It updates [usage and output together](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/spans/ai_client.py#L345-L358). A raised exception skips the update. An internal replacement may return only the last response to the outer handler.

These facts concern a specific Python execution path. The provider's invoice, other integrations, different releases and the meaning you need for a logical operation are separate questions.

## What to change

If the check is about a final proposal, keep it in the output validator and track its business outcome. Both paths below leave the acceptance rule in your application. Do not move checks that need to run before the model output crosses a boundary.

```python
import sentry_sdk
from pydantic_ai import ModelRetry

@agent.output_validator
def validate(text: str) -> str:
    with sentry_sdk.start_span(
        name="Check proposal",
        attributes={"sentry.op": "compat.check"},
    ) as span:
        passed = check_on_worker(text)  # your application's own check
        span.set_attribute("lab.pass", int(passed))
    if not passed:
        raise ModelRetry("Try a different implementation.")
    return text
```

For totals on a successful run, first check `result.usage`. If you need to compare individual attempts, [attempt_meter.py](attempt_meter.py) can wrap a concrete Pydantic AI model. It adds its own counts and flags missing data. It does not store reply text or rewrite native fields. The integration's own content settings are separate. Message capture can stay off.

```python
import sentry_sdk
from pydantic_ai import Agent
from attempt_meter import MeasuredModel, annotate

# Add to your normal initialization. Keep the sampling and privacy policy you need.
sentry_sdk.init(
    before_send_span=annotate,
    data_collection={"gen_ai": {"inputs": False, "outputs": False}},
)
agent = Agent(MeasuredModel(configured_model))
```

If you already use a filtering callback, compose the hooks and preserve the filter. Start with a single wrapper per model. Compare `meter.total` and `gen_ai.usage.total_tokens` at the same chat level. If the model supplies no usage, the observer should not invent it. A retry in the HTTP transport is not necessarily another call to the model wrapper. See [the experiment guide](EXPERIMENTS.md) for negative cases and scope.

## Inspect recorded data

[Download the placement kit](https://axcxz1.github.io/soloforge-release-gate/placement.zip) for all 96 captured sequences, [follow.py](follow.py), original crops, the two validators, six version combinations and reproduction commands. In the extracted folder run `python follow.py --uid 420002`. The helper needs the data files from the kit. It only locates previously recorded synthetic text. An application can change a message before passing it back. Prompt history cannot independently establish who wrote it.

[The follow-up study](https://axcxz1.github.io/soloforge-release-gate/handoff.html) uses a separate open expression agent with message capture off. No third-party content, private trace IDs, account credentials or model weights are needed to reproduce the published records.
