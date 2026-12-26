# A Pydantic AI chat can finish after multiple measured returns

Local reproduction and a proposed change for discussion. I have not submitted it to Sentry.

## How to reproduce

Use Python 3.11+ and [uv](https://docs.astral.sh/uv/). After dependencies are installed the fixture uses an in-memory SDK transport and forbids socket connections. The responses are scripted. No key required.

```sh
uv run repro.py
uv run repro.py --compare
```

The first command tests the stock integration. The second needs Git available. It checks the source file digest from the pinned wheel, applies [previous.patch](previous.patch) to a temporary copy and checks the result. The installed SDK is left untouched. Run the two commands from this folder. The single repro file suffices for the first command.

## Observed path

On `sentry-sdk==3.1.0` and `pydantic-ai-slim==2.84.0`, enable Pydantic AI's `RetryOnModelErrors` with an explicit response predicate. I rejected the string "First." and accepted "Second." The provider fixtures reported 11 + 3 tokens, then 17 + 5. Pydantic AI recorded 36. One successful `gen_ai.chat` reported 22 and the answering `ModelResponse.failed_attempts` carried the prior 14. The same thing happened on a response-based fallback. The defaults do not judge the quality of answers. The predicate is part of the example.

The [integration hook](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/__init__.py#L54-L69) wraps a logical request. It can include several returns. On success, [the chat updater](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/spans/ai_client.py#L346-L358) uses the answering response's usage. [Pydantic AI records earlier attempts separately](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/messages.py#L7266-L7318).

A single chat's native usage can be correct for the answering model while its total undercounts the work required for the step. Fallback pricing can differ. Adding tokens to the last model's native fields would misattribute cost.

## Proposed behavior

Keep span topology, provider fields, return value and status. Expose three numeric attributes when the framework has a record of earlier attempts. The names are suggestions.

| Attribute suffix under `pydantic_ai.previous_attempts.` | Meaning |
| --- | --- |
| `count` | Number of earlier attempts on this response |
| `unknown` | Attempts with no usable token receipt, including all zero placeholders |
| `reported_tokens` | Sum of known input and output tokens on those earlier attempts, omitted when none supplied usable numbers |

This patch never records prompts, replies, exception text or provider identifiers from earlier attempts. Cached tokens are already included in input. A nonzero unknown count makes the sum partial. The numbers describe records on the response. Do not add them unconditionally to other spans, especially across a resumed step or a different SDK version.

## Boundaries

The comparison checks ordinary success, same-model retry, different-model fallback, missing usage and a separate-step retry. Earlier SDK shapes without the field and mixed known and missing receipts have additional controls.

If a response hook raises `ModelRetry` and starts another step, the first handler may never return a response to the Sentry integration. This suggestion cannot recover it. Moving the application check to output validation or observing the concrete model return addresses that separate path. Streaming, nested delegates and billing are outside this reproduction.

I verified the diff against the pinned wheel. I also checked it applies to [one later development snapshot](https://github.com/getsentry/sentry-python/blob/5b827c434e2076df28ef708c0ac14cbc8b63fad9/sentry_sdk/integrations/pydantic_ai/spans/ai_client.py). I ran the integration checks on the release only. See [Sentry's MIT license](SENTRY-LICENSE) for the context lines in the patch.

