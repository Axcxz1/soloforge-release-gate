# SoloForge · The write outside the tool list

[Try both pickups](https://axcxz1.github.io/soloforge-release-gate/complete.html) · [Download the numerical study](https://axcxz1.github.io/soloforge-release-gate/complete.zip) · [Plan before the calls](https://github.com/Axcxz1/soloforge-release-gate/commit/b21beb21400bbb2eaaee0a133f06ef2055f8260e) · [Read the worker](recording/pickup_db.py) · [See the real monitor](https://axcxz1.github.io/soloforge-release-gate/proof/complete-live-warning.jpg)

An AI reviewer's first answer failed validation. A second process picked it up while the model retried. The application corrected the queue but could not change the worker's first receipt.

## Reproduce in two minutes

Extract the ZIP. From the `complete` directory use Python 3.11+ to check every row. This reads local files only.

```sh
python verify.py
python verify.py --json
```

The first command checks the study plan, recording program hashes, local decisions, original per-call counts, Sentry projections and worker receipts. It recomputes the two selection baselines, the short-edit rule, the reviewer and the fallback. It also checks that the data copied from Sentry Explore match the underlying numeric spans. The final rows are compared to the worker's separate inbox on a newly opened SQL connection during the original trial. Offline verification uses the resulting records, without calling a new agent.

The repository has the same lab. The original recording paths are retained to verify hashes, including author-local dependencies. You do not need the original recording setup for the checks. For the small executable framework example, use a clean environment with Python 3.12.

```sh
python -m pip install pydantic-ai-slim==2.84.0 sentry-sdk==3.1.0
python control/paths.py
```

This runs a scripted model through the actual framework, SDK and SQLite. Every control is local. It compares a commit gated on `not ctx.partial_output` with a commit gated on a successful return. Test a normal answer and a validator rejection via `run`, `run_stream` with `get_output`, and streaming output iteration. Repeat with and without a custom span. On the rejection, ordinary mode writes A then B in the first lane, B only in the second. In both streaming paths the request raises after writing A in the first lane, while the second stays empty. This tests an application pattern. It does not indicate a defect in an upstream patch, the AI framework or Sentry.

To check the external benchmark labels independently, `python check_sources.py` makes read-only HTTPS requests to 40 public SWE-bench report files. `public-report-check.json` contains the recorded comparison. A missing file cannot be verified. No submitted patch is executed. [Benchmark archive](https://github.com/SWE-bench/experiments/tree/main/evaluation/verified) · [SWE-bench](https://www.swebench.com/).

## Reconstruct the receipts without access to local outcomes

From the same folder run `python explore/infer.py`. Only [six Sentry tables](explore/README.md) are read. The script finds eight mismatches. Of 70 potential receipts, it leaves nine unknown until a separate database check.

## What ran live

- Each review used real model calls and one independent consumer. The Qwen model ran locally with the native OpenAI-compatible chat client. The CLI arm used the previously studied Pydantic AI FunctionModel adapter. It requested gpt-6.3-astra at high effort but the service did not independently confirm the model identity. Tokens include CLI context. These are different interfaces, not a model leaderboard.
- In each isolated review the consumer wakes on its own two-second clock, plus a final drain. It reads all available lanes in the same SQL transaction and writes a different database. A primary key preserves each lane's first pickup. One connection cannot silently update another lane's receipt. A second read-only connection checks the persisted state. The two concurrent Qwen review processes had overlapping consumer spans. A shared model server may serialize inference.
- The `repair` lane exposes the first positive proposal and finally corrects or withdraws it. The `late` lane publishes only after a successful run. A private `draft` and first-key-only `key` lane are diagnostic controls. Only the first two are used in the article's main comparison. A final zero means nothing should have been published. An empty receipt requires a readback at closure.
- 11 questions are new to these reviewer runs. Each has opposite archived outcomes, chosen from two external sources before model calls. We already had records of those outcomes. Neither model saw the source names, outcome table or split criterion. Both saw the same seeded orientation. Across 20 distinct issues, we ran Qwen 20 times and the CLI reviewer 15 times. Three prior immediate approvals and one prior hold were controls for both models. Five prior-risk examples from five repositories were deliberately selected for Qwen only. No run was replaced for content. The units overlap and the study cannot estimate a field failure rate.
- A source 2 fallback on an initial abstention is an offline comparison at one report lookup per issue, not permission to publish. Check the default only if the agent initially abstained. Actual validation, repeated nominations and hold decisions are preserved unchanged. The Qwen arm reached 10 actual approvals on 11 new issues after retry, distinct from the 8 eligible choices under the one-lookup fallback. A simple second lookup is inexpensive in this archive. There is no measured saving in real test-suite time.

## How the warning worked

The sender passes a trace parent. The new process calls `continue_trace` before recording its own consumer span. Under its receipt transaction the worker checks whether a final publication is present. When a provisional patch was picked up it emits `pickup.provisional` immediately after commit. An outbox forwards the allowlisted SDK event to Sentry independently of the main trace. The main trace is forwarded after each review, omitting that already-sent span ID. A transport acknowledgment means the request was accepted, not that an Issue was already visible.

The monitor counts `span.op:pickup.provisional` above zero over five minutes. Sentry opened one medium-priority Issue at 02:22 UTC with an opening value of two, then resolved it at 02:35 UTC. The value two belongs to the opening evaluation. Nine claims were observed across the full trial. We disabled this temporary rule after resolution. There was no user-facing delivery. Quiet time by itself says nothing about whether the application is fixed.

The worker recorded the signal using state read in the same transaction, not a later verdict. An acquisition span starts before the local transaction finishes. The durable receipt is checked separately. Times drawn in the trace use the trace root as zero. Times in `receipt`, `writes` and `polls` use a monotonic clock after worker readiness and must not be subtracted from trace times. The 1.39 s difference in the successful SymPy pickup uses two timestamps on the same worker clock. The Seaborn 1.68 s difference uses two points on the SDK trace clock. The clock comparison depends on a single host and serial model calls.

## Reading the files

- `cloud/` holds three Explore tables read through the Sentry UI plus the Issue's condition text. In `readback.json` the last three columns count disagreements between approval and the final corrected queue, the worker's early-policy receipt and the worker's delayed-policy receipt. These columns are for scoring, not alert inputs.
- `traces/194002.json` and `traces/94008.json` are the two opening signals. The ZIP includes all 35 numeric records. Span IDs are replaced with parent indices. Local SQL records, wall-clock offsets, span projections and usage totals are kept separate. The demo uses stable numeric candidate IDs, not the displayed patch order.
- `traces/194028.json` shows both candidates rejected. The corrected queue was empty. The worker still had a patch.
- `verify.py` computes timing flags without consulting the approval or reading the independent inbox. It then scores those flags against actual records. Any positive pickup during a chat and any rejected proposal also matched all eight failures here. Neither simpler signal certifies a wrong receipt in general.
- `recording/` preserves the locked model, SDK and worker source. The lab omits machine configuration, original patch text, model explanations, destination and account identifiers. The public pre-run commitment includes an additional digest for the local allowlisting relay. This private uploader is not required for replication. No new cloud action is taken by the offline scripts.
- `history/` contains separate post-hoc checks for earlier runs. For these only, download [live-review.zip](https://axcxz1.github.io/soloforge-release-gate/live-review.zip) and [pickup.zip](https://axcxz1.github.io/soloforge-release-gate/pickup.zip) beside `verify.py`. Run `python history/controls.py live-review.zip pickup.zip` and `python history/reconsider.py live-review.zip`. A 50 µs tolerance also fixed the earlier timing misses. The optional `control/serial.py` is a tight-loop clock illustration. Timing results depend on the machine.

The challenge submission reuses SoloForge utilities. Codex helped implement, test and write the study. Gemini assisted with editing and independent review.