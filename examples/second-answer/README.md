# See rejected answers on a native Sentry chat

An application can reject a successful model response and ask again inside the same logical request. That request can still end successfully. This small Pydantic AI capability adds separate counts to the Sentry chat that contains the rejection. The native usage fields are untouched. Nothing here reads text, retries requests or changes billing.

## Try the example

Use Python 3.11+, `uv` and the files in this directory. The initial environment setup may download packages. The test itself uses in-memory HTTP and Sentry transports.

```sh
uv run quick.py
```

The five samples have the same totals. Expect rejected responses in **A step 2, B step 3 and C step 1**. D and E contain other work. The HTTP counter flags all five. The Pydantic AI receipts distinguish them. This example uses scripted replies and the actual tool loop.

The check compares the agent, chat, tool, model HTTP and review events and their parent relationships. Windows can emit additional subprocess events on first use. Their counts are printed separately. Run `python test_counter.py` to exercise missing calls, moved children and failing tools as well as the extra-event case.

## Add it to an agent

Copy [second_answer.py](second_answer.py) beside your application. Keep your current Sentry configuration and sampling policy. Initialize the Sentry SDK before constructing your agent. Preserve your existing capabilities.

```python
from pydantic_ai import Agent
from second_answer import RejectedAnswers

agent = Agent(model, capabilities=[*existing_capabilities, RejectedAnswers()])
```

The capability does **not** enable retries. If you are testing it, use a run in which your application has explicitly configured a response-rejecting policy such as `RetryOnModelErrors`. Confirm the expected fields on an ordinary neighboring step as well. In Sentry Explore, select spans and enter:

```text
span.op:gen_ai.chat tags[recheck.rejected,number]:>0
```

Open a sample and inspect the chat. In a controlled trial use a short time window and a non-personal per-job field. Check whether a chart is an estimate. Verify group membership before choosing individual jobs.

| Field | Meaning |
| --- | --- |
| `recheck.step` | Framework step in this agent run |
| `recheck.attempts` | Earlier attempt records, including other outcomes |
| `recheck.rejected` | Earlier records explicitly marked rejected |
| `recheck.input_units`, `recheck.output_units` | Measured prompt and output tokens on those rejected responses |
| `recheck.earlier` | Sum of the preceding two columns, including any cached input once |
| `recheck.unknown` | Rejected responses with unavailable, invalid or all-zero usage |

The fields are separate from the answering model's native usage. In a one-provider run with comparable counts, no missing receipts and no other outcome types, the native sum plus `recheck.earlier` should reconcile to the client. Never assign an earlier model's price to another model. Cached inputs can have different rates.

## Why this hook

In the [Sentry Python integration](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/__init__.py#L54-L69) a chat wraps a logical request. The [updater](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/spans/ai_client.py#L346-L358) reads usage from the returned response. Pydantic AI preserves [earlier attempts](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/messages.py#L7266-L7318). The innermost capability reads that metadata after the handler returns, while the original Sentry span is still active. Only a matching Pydantic AI chat gets these fields.

The code was tested with `sentry-sdk 3.1.0` and `pydantic-ai-slim 2.84.0` on ordinary, non-streaming local model calls. Distributed executions, other integrations, terminal failures without a response and further SDK versions may need different instrumentation. Check field presence. Missing fields are unknown, never evidence of zero calls. The code does not change payload redaction. Check privacy in the rest of your integration separately.

For a no-dependency audit, download [answer.zip](https://axcxz1.github.io/soloforge-release-gate/answer.zip), extract the `answer` folder and run `python check.py`. The SDK experiment and public examples do not submit changes to the framework or maintainers.

