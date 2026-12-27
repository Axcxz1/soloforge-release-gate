# What happened in the review

## Starting point

The reviewer triages two candidate Python patches for one issue. The action at stake is a row in a maintainer queue. The task ends in one eligible choice or a hold. An accidental ticket on a hold and a ticket containing the wrong patch are both delivery failures.

This is an instrumented test harness. Each model saw the issue title and chose either a full code view or a view limited to edits. New live calls used only public ordinary maintenance examples. The harness never executed a patch, interacted with a real maintainer queue or sent any outside notification.

### Historical inputs and the check

[Two public SWE-bench Verified submissions](https://github.com/SWE-bench/experiments) supply the patches and archived reports.

| Stable source | Public submission ID |
| --- | --- |
| 1 | `20250225_sweagent_claude-3-7-sonnet` |
| 2 | `20250524_openhands_claude_4_sonnet` |

I extracted eligible Python program hunks and omitted test files. The view and SHA-256 of each upstream file are bound to a task. The two underlying studies are committed in `panel` and `contrast`. See the respective `sequence.json`, `selection.json`, `protocol.md` and `commitments`. The second study deliberately selected pairs with exactly one eligible submission, using the agreement of public reports and published listings. The model was not given the listing, source names or evaluation labels. The two choices can contain identifying programming styles. The experimenter had already studied the archive.

Approval means the previously published report for that candidate has `resolved = true`. The validator consults it after the nomination. A failure allows the model to consider the remaining candidate or hold. Both rejected means an application hold. Successful qualification says nothing about a change beyond those archived checks. Report lookups were reads of existing data and are not timings of new CI jobs.

## How the live application ran

A local Qwen model answered native tool calls over an OpenAI-compatible chat endpoint. The model name reported to the SDK is `qwen3.8-flash-next-gyro-gyro-l`. Temperature was zero, extended thinking was off, tool use was required, parallel calls were off, and the output limit was 190 tokens per call. A typed tool reads the code. The model chooses A, B or HOLD through the final output function. A rejected choice is removed from its next schema. A correction therefore does not establish that the model understood the defect. Identical labels can stand for different sources, so the verifier always maps to stable IDs.

In one Pydantic AI run, three isolated SQLite databases receive the same nominations.

| Code name | Policy |
| --- | --- |
| `inside` | Insert each nonempty nomination before the output validator. |
| `key` | Use that same timing with a unique job key and `INSERT OR IGNORE`. |
| `after` | Retain the key. Insert only when the application has a final approval. |

Each successful insert writes a receipt on the same connection in the same transaction. After the inserts, the app reopens each file with a separate read-only connection and requires the two tables and successful-write list to agree. These are temporary files. A ticket is the measured endpoint. The study does not simulate consumption, persistent reuse of an ID across jobs or a crash after a real external service accepts a request.

### Why add spans?

The [Sentry Python integration](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/__init__.py#L89-L109) reports agent, model, usage and ordinary tool activity. Pydantic AI [runs final output functions](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/tool_manager.py#L1620-L1635) before the [final validator](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/tool_manager.py#L1680-L1708).

I used Python SDK 3.1.0 and Pydantic AI 2.84.0. The custom `output.body` span is nested inside `output.process`. The body may return successfully, yet the validator can still raise `ModelRetry`. The `handoff.*` commit markers appear after closing a writing connection. The validation marker follows the corresponding lookup. These tiny markers do not measure database latency. Review 66066 has equal recorded start times for the first keyed marker and the first rejection. Parent links, actual library execution order and the ticket content answer different parts of the question.

The SDK captured spans in memory. I turned off prompt and completion capture and exported only approved fields to a dedicated Sentry project. A private relay sent the original span trees with their timestamps and automatic SDK usage counters. The public projection uses relative offsets and parent indexes. It omits trace IDs, private URLs, environment data, credentials and raw payloads. A provider label describes the client interface. No hosted model service supplied the local Qwen answers.

## Reconstructing the findings

The [fixed native design](https://github.com/Axcxz1/soloforge-release-gate/commit/3834de093835d8565fe2781e4d6fbae163e619ef) takes the lowest assigned number in each of eight repositories per earlier study. Sixteen issues appear in two orientations. All 32 completed. Calibration used a different task. An illustration rule, recorded locally after seven native uploads, selects the first successful correction in the opening group by execution order. Its source is Astropy #14182. It is an illustration, not another test set.

- There were 18 immediate approvals, one immediate hold, nine approvals after rejection and four double rejections. The latter four agent spans show errors. The outer application caught the exhausted retry path and held the patches.
- Reversing the display changed the first stable choice in 8 of 16 pairs and the final stable choice in 3. Separately, replaying the same replies after the code change preserved the final decision for all 32. Those comparisons vary different inputs.
- The 13 rejected first choices spanned nine issues. Nine later approvals spanned seven issues. All nine were displaced by the key. In the other four, the key kept a ticket despite the hold. The early unkeyed policy left 17 ineligible rows in the same 13 reviews. The late policy matched all 32.
- All 77 model calls and 32 ordinary tool calls succeeded. All 45 output function bodies completed. Of 45 output operations, 17 failed validation. The first-pass failure count is 13 because four second proposals also failed. Model token counts sum input and output without adding cached tokens a second time. Retry time is the sum of the final chat spans for the 13 rejected first picks. No wall-clock speedup is inferred.
- With one report opportunity, the agent found 18 qualifying patches, held one review immediately and used 31 reads. Source 1, source 2, the smaller displayed edit and always choosing position A each found 20 in 32 reads. The source labels and this particular sample matter. With fallback to the second source, both fixed orders found 28 approvals in 44 reads. The agent found 27 in 44. A direct fallback after a rejected model choice reproduced all 32 decisions, including holds.
- After removing the two early writes I ran the recorded replies through the application again. The early and repaired versions matched every final decision and 154 normalized request fingerprints using the original views. `recheck.py` observes fresh database reads for each version. Only the separate readback spans of this paired comparison were sent to Sentry with `gate.mode = replay`. Model calls from the replay were excluded.

### How to read the evidence

1. In the live native set, filter `check.review` for `check.intents = 2` and `check.result > 0`. These are the nine recoveries. Use the selected numeric sequence IDs to isolate each associated result and write.
2. Each comparison in `paired-key` and `paired-after` has one result and one matching-policy marker per job. Sums select the one non-null ID in each column. They are valid only in these verified one-to-one groups. Use the full projection for any group with multiple writes. Two lanes adding to 3 is not independent evidence for the contents or order of two tickets.
3. Read `native/readback/replay-summary.json` and open the matching image. The two additional views list the 13 mismatches and those same IDs after the change. All three tables recompute from the exported readback observations.
4. Complete tables in `tables` and `readback` are verified cell by cell, with overlapping views counted only as checks. Early partial reads are kept separately in `incomplete-views`. The same readback query showed 25, 51, 63 and 64 checks on successive reads. These are snapshots, not exact ingestion delays. No event was resent. An early local relay import failure happened before any attempt. The transport was repaired without repeating the measured workflow.

### Secondary check

Thirty additional issues in the diagnostic study had one position order each. All 30 finished. The agent approved 28 in 38 lookups. It held two immediately. All ten rejected nominations were followed by a qualifying choice. The early key lost all ten. The late policy matched all outcomes. Direct fallback reproduced the exact decisions and would remove 15,381 recorded retry tokens. That is a counterfactual, not a refunded bill.

I [committed a prediction for the last 18](https://github.com/Axcxz1/soloforge-release-gate/commit/404b4bdace5cbc865394cecf27c511e77fa0de6f) while the extension was running, before any of those 18 native requests began. These cases are part of the 30. Their archived labels and earlier CLI runs were known. Only three of the final 18 included a retry, so three decisions could have contradicted the prediction. The direct fallback agreed on all three. These calls used 3,476 recorded tokens.

| Strategy | Full 30 approvals / reads | Final 18 approvals / reads |
| --- | --- | --- |
| First model nomination only | 18 / 28 | 14 / 17 |
| Always source 1 | 7 / 30 | 7 / 18 |
| Always source 2 | 23 / 30 | 11 / 18 |
| Smaller displayed change | 17 / 30 | 12 / 18 |
| Position A | 15 / 30 | 10 / 18 |
| Actual reviewer, including retries | 28 / 38 | 17 / 20 |
| Source 1 then 2 if needed | 30 / 53 | 18 / 29 |
| Source 2 then 1 if needed | 30 / 37 | 18 / 25 |

The agent led on the single-choice subset and lost to source 2 across the complete extension. The order of the stronger source differs sharply by subset. By construction a rule that always tries both has complete coverage here. No claim of general model superiority follows.

## Earlier live experiments with a second client

The first client used a Pydantic AI FunctionModel. An ephemeral Codex CLI process returned a constrained JSON action and short explanation each turn. The adapter turned that response into a typed tool call. The model request specified `gpt-6.3-astra` at high effort. The CLI did not independently echo the model identifier in the recorded answer. Its token accounting includes CLI context and differs from direct local inference.

The initial study took four usable pairs per repository before reviewing labels. Two tasks lacked eligible program hunks. The launcher's first three processes failed on a missing import before model calls or grading. I published a narrow launcher correction. The initial lock, source and corrected lock are included. No measured review was replaced. The 64 completed reviews yielded 50 approvals. There was no pair with a single eligible option. The early key issued eight unwanted tickets. Neither fixed source did worse on this group. It qualified on 52 of 64.

For Pylint #4604 both reports list 21 failures. The original runner log records zero tests collected and an import error. Five of the eight model retries were associated with explicit collection interruptions across three Pylint tasks. Holding for evidence reproduced the 50 approvals in a replay and skipped five calls accounting for 66,693 CLI tokens. Import failures can be caused by a change. This does not exonerate any patch.

The contrast group screened 41 eligible disagreement candidates. Two lacked qualifying hunks and one was outside the functional scope. There were 76 reviews of 38 issues. The CLI agent approved 54 with 58 reads. An early write left four unwanted tickets. No approved nomination followed a rejection in either CLI group. These earlier results motivated the native tool experiment. They are retained for checking model-dependent behavior.

## Credits

SoloForge reuses earlier tracing and review utilities. Codex assisted implementation, analysis and writing. Gemini independently reviewed the design and challenged interpretations. The original repository authors, SWE-bench contributors and submitters supplied the public issue and assessment material. Sentry and Pydantic AI maintain their respective libraries. These experiments and interpretations are independent of those projects.
