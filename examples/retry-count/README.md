# Count successful inference POSTs inside a chat

The transferable check is [green.py](green.py). It uses the Sentry Python SDK span callback. It reads the HTTP method, response status, endpoint path and relationships between spans. It keeps counters while the parent chat is open. **It cannot judge an answer.** A high count is a reason to compare the work that happened between requests.

## Reproduce with no credentials

With Python 3.11+ and [uv](https://docs.astral.sh/uv/), run these commands from this folder.

```sh
uv run quick.py
python test_green.py
```

The fixture uses two scripted model replies, an in-memory transport and no sockets. Expect one successful chat with `retry.returned=2`. The fixture receipts are 14 and 22, with 22 on the native chat. Installing packages may use the network.

## Use in a test project

```python
import os
import sentry_sdk
from green import SuccessfulPosts

counts = SuccessfulPosts()
sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    traces_sample_rate=1.0,
    before_send_span=counts,
    data_collection={
        "gen_ai": {"inputs": False, "outputs": False},
    },
)
```

Use this on a small controlled test with the appropriate permissions. Adapt sampling and retention for other environments. If you already use a callback, run the counter before your existing redaction policy and return the redacted result. The counter itself does not change your URL, conversation or other data collection settings.

In Sentry Explore select spans, then filter with

```text
span.op:gen_ai.chat span.status:ok tags[retry.returned,number]:>1
```

Group by an opaque per-run key. Open a sample and check the HTTP requests in the waterfall. A transport error followed by one successful retry can produce `retry.posts=2` with `retry.returned=1`. The latter counts only observed 2xx POST spans on the configured routes. The default suffixes are `/chat/completions`, `/responses`, `/messages`. For another deployment, pass its inference path to `SuccessfulPosts(paths=(... ,))`. Add only genuine transparent intermediate operations to `transparent`. Verify the integration produces the required spans before relying on any negative finding.

## What it does and misses

- The counter needs child spans before the chat closes, a common trace, and a supported path. It does not retain prompts, URLs or tokens. It never writes over a native usage field. Events arriving after the parent, uninstrumented clients, unknown routes or eviction from the bounded pending table can cause misses.
- Two successful HTTP returns can be distinct useful calls. An application could ask for a translation or a judge under the same chat. Different steps, including an output validator's correction, typically create separate chat spans and need a separate query.
- A 2xx status does not establish completion or usage. A stream can stop early, and a callback can fail before the HTTP integration sets its status. Check actual usage receipts before assigning any amount. [A numeric checker](../receipts/README.md) is available separately.
- For the published five-project experiment, we also ran 50 controlled cases with the Sentry SDK across the OpenAI, OpenAI Agents, LangChain and Pydantic AI integrations. The requests were synthetic. Four distinct-work controls also matched the filter and four unknown-route controls missed a repeated call. With four client callbacks that failed before status assignment, the service fixture recorded a completed return where the hook could not. See the full kit for those rows.
- The result guides investigation. Automatic rework or automatic approval would need different evidence.

The experiments used `sentry-sdk 3.1.0` and `pydantic-ai-slim 2.84.0`. The callback adds two numeric attributes only. In the case study the application separately adds a de-identified review key and role labels. Native agent, chat, tool and HTTP spans still come from the SDK integrations.

