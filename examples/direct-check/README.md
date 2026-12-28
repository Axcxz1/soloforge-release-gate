# Remove a call, keep the approval boundary

[Try the incident](https://axcxz1.github.io/soloforge-release-gate/complete.html) · [Download the standalone package](https://axcxz1.github.io/soloforge-release-gate/direct-check.zip) · [Pre-run commitment](https://github.com/Axcxz1/soloforge-release-gate/commit/de1a4880ce5d5fb6ffad4d56a1d467da06207f0c) · [Validator change](plan/validator.diff) · [Original study](https://github.com/Axcxz1/soloforge-release-gate/tree/main/examples/complete)

## Two different fixes

The original AI reviewer gave the model a second nomination after its first choice failed. This use case has exactly two available patches and an existing binary test report for each. The validator can check the remaining candidate directly. If neither is eligible, or the model initially abstains, publish nothing. This change removes a model call. It does not by itself make early publication safe.

A separate change keeps proposals private until the entire review has succeeded. That change determines what a worker can claim.

### Verify all pairs

Extract the download, enter `direct-check`, and run these commands with Python 3.11+. No installation, external service or new model call is needed.

```sh
python verify.py
python force.py
```

The first script compares previous and new numeric Sentry SDK projections, per-turn usage counts, validation outcomes, consumer observations and readback records. It checks that two Sentry Explore exports agree with those totals. The second starts fresh SQLite workers to test the two polling orders on all eight original retry cases. Both paths are checked against the recorded controls. Arrival time is deliberately forced in these 16 controls. They are separate from the live trials and are not extra model reviews.

### Trace one decision yourself

Use Python 3.12 with `pydantic-ai-slim==2.84.0` and `sentry-sdk==3.1.0`. Run `python trace_demo.py` next to `output_check.py`. Both files are in the ZIP. It sends no data to the network. The local transport retains actual SDK spans in memory, and the tiny scripted token counts make it easy to check the source of each number. The live measurements used real calls and a separate, restricted uploader.

1. The AI agent reads once. Its ordinary tool and model spans come from the SDK integration.
2. The output function runs twice. Each `output.body` and `handoff.validate` shares a parent output step. In the first step the function returns successfully and the validator rejects it. The original reviewer asks again.
3. After a successful return the example writes the approved ID. A new Python process continues the trace and records its receipt. No rejected proposal is written.
4. Compare the parent numbers in the output. A child's end time may slightly exceed the recorded parent end on coarse clocks. For causal linkage use parent IDs, not strict timestamp containment.

For your own side effects, move the real write out of the output function. Do not treat a finished function, a green chat span, a nonpartial result or an absent error as publication authority. For an external irreversible action, also use a durable operation ID and reconcile with the receiving system.

## What changed in the live rerun

| Qwen on the same 20 issues | Original retry | Direct check |
| --- | ---: | ---: |
| Model calls | 48 | 40 |
| Reported tokens | 54,380 | 39,400 |
| Median agent time | 40.415 s | 40.890 s |
| Eligibility lookups | 26 | 26 |
| Approved / held | 17 / 3 | 17 / 3 |
| Early mismatches on regular polls | 8 | 0 |
| Mismatches after approval | 0 | 0 |

[Model totals in Sentry](https://axcxz1.github.io/soloforge-release-gate/proof/direct-cost.jpg) · [Receipt totals](https://axcxz1.github.io/soloforge-release-gate/proof/direct-outcomes.jpg) · [One pair](https://axcxz1.github.io/soloforge-release-gate/proof/direct-chat.jpg)

All 20 pairs matched on their first two normalized requests, first choice and final decision. We saved 14,980 tokens (about 27.5%) in aggregate. Third calls had accounted for 14,974. Other response lengths contributed the remaining six. Median time did not improve.

To reproduce the cloud tables, filter Explore to `gate.scenario:[window-native,window-direct]` within the experiment window and group by `gate.scenario`. On `span.op:gen_ai.chat` count spans and sum `gen_ai.usage.total_tokens`. On `span.op:pickup.read` count readbacks and sum the two mismatch indicators `check.taken_repair` and `check.taken_late`. For the Seaborn pair group chats by `gen_ai.conversation.id` and compare `complete-194002` with `complete-294002`. The cloud totals here include only the scheduled model runs.

**Change only the worker schedule.** On the eight cases that used to retry, let the worker check immediately after the first write. It takes the wrong item on all eight early paths. Wait until closure and that becomes zero. The approval-only path stays at zero under both schedules. These are controlled process interleavings with recorded proposals. They establish that the problem remains possible. They do not estimate its probability.

**A trap when reading traces.** In six direct reviews, sibling validation spans have identical start times. In [SymPy #15976](traces/294026.json) their projected order reverses the validation sequence. A sort by start time alone would put the winner first. `verify.py` compares the unordered spans with the ordered validator journal, checks parent and start ties when the order changes, and validates each outcome against its archived flag. Run `python test_order.py` to check both tied representations and five corrupted records.

The first study used 20 Qwen and 15 CLI reviews. Only the 20 Qwen jobs were repeated here. The cases are known, and the repeat was specified after inspecting the first study. Both versions used the same two-process local scheduling setting. The local OpenAI-compatible server may serialize inference. Generation lengths can vary even with identical requests and sampling settings. We compare normalized request hashes, replacing per-call IDs with stable aliases. Hashes indicate equality of those stored inputs but do not prove byte-identical model replies.

Use `plan/lock.json` and `plan/roster.json` to inspect the commitment. `recording/` holds the original source snapshot. Those files rely on the author's model, adapter and private materials and are not intended as a one-command server installer. `original/` and `traces/` contain one redacted pair per job. For the comparison the changed validator reports a negative candidate through `check.passed=0` rather than raising `ModelRetry`, so raw error counts are not interchangeable. `reports.json` contains archived SWE-bench flags and source digests. No candidate patch was executed.

## Limits

These comparisons use an offline eligibility rule. When another candidate requires deliberation or consent, or when its validity cannot be established directly, this shortcut does not follow. No timing threshold was tuned on the rerun. The original warning monitor had been disabled after its study. The new SDK spans were still ingested in Sentry. A clean clock-driven run never guarantees a safe schedule.

See [six raw cloud queries](https://github.com/Axcxz1/soloforge-release-gate/tree/main/examples/complete/explore) to reconstruct the original pickup discrepancies without application verdict fields. The original submission includes the model-selection comparison and complete results for both reviewers.