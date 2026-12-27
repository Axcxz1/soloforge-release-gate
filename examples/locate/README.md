# Three identical summaries can hide different locations

Run `uv run where.py` with [green.py](green.py) and [receipts.py](receipts.py) present. To install the dependencies in a separate environment instead, see `replay-requirements.txt` in the evidence download.

The responses, usage numbers and rejection decisions in this control are scripted. Pydantic AI actually runs the two tools and the decision loop. The Python SDK records the real spans. The experiment code uses an in-memory HTTP transport and disables sockets. There is no live model, application traffic or provider bill. The accompanying Sentry screenshots are a one-time upload of the sanitized SDK projection, marked `gate.mode:control`.

## Why the table alone cannot tell you what happened

Each run has three successful chats reporting 50 tokens apiece. Each chat is part of the same tool sequence. The mock server sees four successful requests for a total of 200 tokens.

| Sample | Job totals | Step with two matching HTTP calls | Locally recorded reason |
| --- | --- | --- | --- |
| A | 3 chats / 4 POSTs | 2 | Rejected test selection |
| B | 3 chats / 4 POSTs | 3 | Rejected final answer |
| C | 3 chats / 4 POSTs | 1 | Rejected read request |
| D | 3 chats / 4 POSTs | 1 | Separate request in an HTTP response hook |
| E | 3 chats / 4 POSTs | 1 | Separate request within a model wrapper |

Grouping HTTP spans under the corresponding chat locates two calls in each case. Looking only at direct children skips the nested request in D. C and E even share the same direct-child counts. The callback observes requests, not intent. The second call in D and E serves another purpose.

## Verify a rejection before attributing work

`receipts.record(result)` emits a separate `review.receipt` for each new Pydantic AI response, within the surrounding trace. It checks `failed_attempts` for an explicit rejected response. It neither exports content nor writes over the answering model's native fields. In this sequential example, the order of the completed chat spans matches the order of the new responses. Keep concurrent runs distinct. Parallel or nested chats require an explicit linkage instead of this ordinal.

```python
import sentry_sdk
from receipts import record

with sentry_sdk.start_span(name="Review a change"):
    result = await agent.run(request)
    record(result)
```

Look for `span.op:review.receipt tags[receipt.rejected,number]:>0`. Group by run and `locate.step`. Under the tested configuration there are three positive rows. A missing record cannot establish absence. Failed or interrupted runs may never produce a result. Unknown or all-zero token fields are recorded separately. Measure failed transport attempts and independent services on their own.

The original 36 model jobs were deliberately configured to retry only at final answer time for the same-step condition. A rule that always picked the last chat on those eight flagged jobs would also have found all eight. The five additional fixtures test the ambiguity of that shortcut. Do not use them to estimate real rates.

This reader example uses Python SDK 3.1.0 and Pydantic AI 2.84.0. Check the callback with your own SDK versions and sampling rules. A missing child, unsupported path or dropped span can lead to an incomplete count.

