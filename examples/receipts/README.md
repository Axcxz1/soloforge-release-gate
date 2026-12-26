# Check the receipts

**One question for a tracing test. Did the usage reported on the chat spans cover the completed model calls in this test?** The checker needs only token counts. It doesn't classify your prompts, change a Sentry field, or decide whether to accept a model answer.

```sh
python usage_audit.py case.json
python compare.py
python test_audit.py
```

The first command uses a tiny example. Two provider receipts total 36 tokens. A successful chat reports 22. In CI, add `--assert-balanced`. Exit codes are 0 for equal, 1 for a numeric difference and 2 for an inconclusive check. Treat the last two as separate investigations. The second command reconstructs every flag from the included [34 fixture windows](fixtures.json). The last runs defensive and ordinary-use tests. These commands need only Python 3.11+.

## Connect one isolated test

Start one `Window` per test. Use full sampling and an in-memory Sentry transport for CI. The [integration test](trials.py) shows four actual Python integrations with message capture off. Collect all spans after flushing, and compare equal scopes.

```python
from usage_audit import Window

w = Window()
for response in completed_model_calls:
    w.usage(response.usage)
for span in sentry_span_items:
    w.chat(span)
result = w.verdict()
```

`completed_model_calls` means returns counted at the client boundary **before** application checks and retries. An already collapsed agent result may omit individual returns. `sentry_span_items` means raw span dictionaries or flat attributes from that test, without duplicate deliveries. For cross-model fallback, check the accounting basis before combining tokens. A difference is reason to inspect, never a bill.

For a dedicated OpenAI-style buffered test client you can instead construct the transport with `event_hooks={"response": [w.buffered_chat]}` before other response callbacks. This hook reads only JSON replies at POST paths ending in `/chat/completions`. It parses the response into memory, retains numeric metadata and lets the client consume the cached bytes. Use synthetic data for such tests. For sensitive content, pass typed usage metadata and no body. Do not use both methods for one response. Event streams are skipped, recorded as unknown and never drained. Call `partial()` for interrupted measurements.

### Visible and invisible failures

The HTTP fixtures use a mock endpoint inside four integrations. Their labelled totals are independent of the observer. All examples compare the same fixture with and without the response hook. The SDK and frameworks are real. The model responses are scripted. This suite tests behavior, not prevalence.

| Signal | Detected out of 8 known differences | Alerts on 14 equal sums | Alerts on 8 cases with no completed answer | Alerts on 4 returns with unknown usage |
| --- | ---: | ---: | ---: | ---: |
| At least one red chat | 6 | 0 | 7 | 0 |
| More HTTP responses than chats | 2 | 4 | 0 | 0 |
| Compare known receipts | 8 | 0 | 0 | 0 |

The receipt test has an extra input, an independently observed count. It abstains when the count is unknown. Four positives deliberately reject a returned answer from an application HTTP callback. Two more are Pydantic AI response-hook exceptions. Two use an explicit response predicate with built-in retry or fallback. Those last two return green chats. A 503 followed by one good answer needs two HTTP responses and only one usage receipt. The provider can still have its own costs outside what the client got back.

A missing native usage field contributes nothing to the displayed sum. That is different from observing a free response. If a whole window has no chat spans, check instrumentation or sampling first. If the provider omitted usage, don't trust estimates or zero placeholders. Totals can also cancel out if one span double-counts and another omits the same amount. Inspect per-call receipts to localize or disprove such cases. Use one accounting basis throughout.

### Recreate the integration controls

From this directory, use a clean Python 3.12 environment. The normal package install may need a network connection. The tests prohibit socket connections and the model client uses a local mock transport.

```sh
python -m pip install -r requirements.txt
python trials.py --save replay.json
python compare.py replay.json
```

Use [the standalone reproduction](upstream/REPORT.md) for a much smaller same-step retry example. It includes a suggested local change to expose the earlier attempts of the answering response without assigning their usage to the final model.

The SDK labels, fixture rows and exact version pins are provided for reproduction. Keep service credentials, raw conversations and production identifiers out of shared fixtures.

