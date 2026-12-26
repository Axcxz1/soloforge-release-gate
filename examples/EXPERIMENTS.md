# Which event did the trace measure?

## Reconstruct the decision

Open `placement.html`. The first example is Q1. The separate live traces are 420002 (inside) and 420003 (outside). You can also run the commands below from this directory. The first three use only the standard library.

```sh
python follow.py --uid 420002
python follow.py
python causal.py
# After installing requirements.txt
python last_turn.py
python replay.py --uid 420002
```

The step through the trace is easiest to see in `proof/placement-found.jpg`. Chat 2's native output is blank. In chat 3, open the input and look at assistant message 4, immediately above the automatic test feedback. It says “B itertools.batched is available in Python 3.12 and correctly handles incomplete tuples by default”. That explains the choice. The sample used Python 3.12. The scheduled check on Python 3.11 then raised AttributeError. The agent switched to list slicing, which passed all four checks.

The application captured these messages only for this synthetic experiment. The ZIP contains the two observed Conversations excerpts as `conversation.json` and the input excerpt in `input-next.json`. The excerpts are ordered as rendered. For execution order, consult the waterfall. The system labels the automatic feedback “User”. Nobody typed a correction. The two original live conversations were checked on the Sentry website. `cloud-fields.json` lists selected attribute names in the individual Q1 span panels in Explore. The inside trace lacks both the reply text field and all three token total, input and output fields. Each appears on the outside trace. The service displays the request history as `gen_ai.input.messages`. The Python event in the kit calls it `gen_ai.request.messages`. Across the full population the checks below use the captured span records. They do not claim that every conversation was individually inspected in the UI.

`follow.py` is a post-study diagnostic. It compares only adjacent chat histories in the same ordered trace with a common parent and non-overlapping times. It requires the next history to begin with the entire earlier history, then add one assistant text and a user message. It points to a location. Only then does it check against the separately stored response. With 202 present outputs and 11 missing native outputs, all 11 references matched their independent model replies. These are not 11 additional model runs.

Try the scripted counterexamples at the end of `follow.json`. A missing next request, trimmed prefix, other parent, ambiguous turns and missing capture can make the check impossible. One fixture rewrites just the newly inserted text. The structure still matches but the independent response disagrees. **Never treat prompt history as independent proof of what a model said.** This helper looks at synthetic data already authorized for collection. Keep capture off for private content.

`last_turn.py` deliberately exhausts the correction budget of an in-memory model. With validation inside, both rejected replies lack a native output and token total. There is no following chat for the last one. With validation outside, the same run still fails, yet both replies have their usage fields. A separate ValueError case ends after the first answer. The fixture totals are illustrative. These terminal cases are excluded from the live population.

## Compare the same work

The three token counts for Q1 are 575, 382 and 583. Chat 2 used 361 input tokens and 21 output tokens. Chat 3 reported 381 cached input tokens, already included in its total. Both complete records report 1,540 tokens at the model server and the Pydantic AI run. The following sums include only `gen_ai.chat` spans to avoid counting parents and children twice.

| Measured quantity | Inside request handler | Output validator |
| --- | ---: | ---: |
| Live reviews | 48 | 48 |
| First recommendations that passed | 37 | 38 |
| Real failures followed by a pass | 11 | 10 |
| Accepted against four checks | 48 | 48 |
| Error-status chats | 11 | 0 |
| Failed root spans | 0 | 0 |
| HTTP 200 responses | 107 | 106 |
| Chat spans | 107 | 106 |
| Native chat sum | 49,420 | 53,259 |
| Model usage reported on the wire | 53,901 | 53,259 |
| Native gap | 4,481 | 0 |
| Review median, seconds | 20.22 | 19.48 |
| Review p95, seconds | 30.13 | 31.97 |

**Different generations.** At first glance the inside group appears 3,839 tokens lower. It actually consumed 642 more reported tokens. That reversal can change which design looks preferable. The two live halves generated different work. Across 48 case pairs the normalized outgoing requests matched in 38. In 21 the requests, replies, test outcomes and input/output totals matched. Of these 19 also matched on cache counts. Five of those 19 contained a rejected choice. Q1 was selected from the observed results for legibility. The selector prefers a matched three-call case with a real correction. This selection is illustrative, separate from the prespecified full analysis.

**Fixed generations.** Feed all 96 saved sequences to both placements using Pydantic AI and the Python SDK. Native totals are 98,507 inside and 107,160 outside. The difference is 8,653 on this common workload. It includes the effects of putting the previously outside records through the inside path. Do not add the 4,481 observed in the live data. Each playback also ran without the observer. All 384 tests retained their normalized requests, response packets, tool results, check messages, usage and final decisions. Capture of message bodies in Sentry was off for this comparison. No fresh model inference occurred. The treatment applies to this specific validation path. Moving a safety check that must intercept a response before delivery might be inappropriate in another application.

**Business outcome.** 21 rejected first suggestions required a real correction. Their 21 additional responses, including inputs, used 12,898 tokens. They were useful. In 14 cases the original suggestion passed all four cases under the sample version and failed on the destination. The remaining seven failed both. In 27 of the 48 scheduled moves the first suggestion passed on both versions. A move alone should not trigger a rejection. The application trusts the actual test result. The model chooses among three implementations. Trying all three on the destination is a simple deterministic alternative when that is cheap. The menu study demonstrates attribution. The separate handoff study tests open-ended generation.

**Time.** The client timer starts immediately before opening the model client and ends after the answer, including local tests. It excludes loading weights, later telemetry delivery and replay. We did not isolate the machine for latency benchmarking. Parent links put all 59 inside checks under chats, and zero of 58 outside. This changes which application work a reader will attribute to the model. Some parent and child timestamps overlap their nominal edges by up to 1.316 ms. Use parent links for the structure. Do not subtract the child durations from model latency or infer a speedup.

## Reconcile cloud evidence

`cloud.json` contains 15 grouped tables as displayed in Sentry Explore. `check_cloud.py` recomputes expected group membership, status and numbers from the 1,215 transmitted span records. It checks 837 cells, including results for each of the 96 reviews. An aggregate displayed as “(no value)” is kept separate from a measured zero. Some tables cover the same spans. The outgoing envelopes and comparisons to their public projections were checked privately. Raw IDs, DSNs and private URLs are omitted. This is a first-party readback with screenshots, not an independent audit by the vendor.

For a similar project, group `span.op:gen_ai.chat` by validation policy and `span.status`. Compare `sum(gen_ai.usage.total_tokens)` with the sum of `meter.total` on the same chats. Check coverage and unit consistency before doing arithmetic. Group `compat.check` separately by trial number and pass status. Open a trace and find the model, tool, HTTP response and application check. Native statuses answer a different question from successful verification of a proposal.

A red chat flagged all 11 numerical gaps in these live runs, just as well as the observer. The native error status alone gives no amount and misses the ten rejected suggestions after validation moved outside. A different shortcut, multiple HTTP children in a chat, caught 47 of 47 gaps on the earlier study but zero of these 11. In 49 scripted controls the total was knowable in 40. Multiple requests caught 9 of 19 discrepancies and added two false alarms. The wrapper reconciled those 19 and left nine unknown cases incomplete. A 500 before inference followed by a 200 is one reason counting HTTP calls can mislead. These tests use fixtures, not a production estimate of recall or precision.

## What the code can reproduce

- `verify.py` checks original measurements, decisions, the plan and stored playback results. `causal.py` recomputes the matched subset and attribution from the ordered span trees.
- `minimal.py` works without the worker, hosted API, observer or study data. `versions.json` records six combinations of Sentry Python 3.0.0, 3.0.2, 3.1.0 with Pydantic AI 2.80.0 and 2.84.0 using the same fixture.
- `desk.py`, `reconcile.py` and the other pre-run files match the published fingerprints. `attempt_meter.py` contains a later revision tested separately. The SDK is unmodified. See the README for scope and concurrent calls.
- `placement.html` reads embedded results. The original live Sentry crops are in `proof/`. All timestamps and counts describe a controlled local experiment on a single model profile. They cannot establish a provider invoice, the completeness of private telemetry in other projects, reliability after arbitrary deployment changes or general model quality.

## Why would anyone validate in a request hook?

Pydantic AI [documents this precise use of ModelRetry](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/capabilities/abstract.py#L2116-L2135). It appends the first reply to history so the model can inspect it. This is why a later input can contain the earlier text. These observations do not justify moving controls that must run before the response is exposed.

There is a second, distinct path. Run `python native_retry.py`. With two responses from a FunctionModel, built-in [RetryOnModelErrors](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/capabilities/retry_on_model_errors.py#L240-L270) and [ModelFallback](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/capabilities/model_fallback.py#L405-L435) each choose a replacement for an unsatisfactory response. They stay inside one logical chat. Both examples have exactly one green chat with 22 native units, two attempts (14 and 22), a framework total of 36 and no rejected answer in the next input. The independent observer finds the 14-unit difference without recording the text. The experiment uses a scripted response predicate and fresh in-memory results, not two live language models. The two mechanisms must not be pooled.

For a successful run where you only need an application total, read `result.usage`. A separate attempt measure is useful for attribution across calls and for failures without a result. Keep the application check in its own span so actions remain visible even if messages are disabled.
