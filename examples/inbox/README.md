# Could my AI find the wrong pickup?

A patch reviewer switched from A to B. Overwriting its ticket seemed to fix the queue. A worker could already have A.

[Compare two pickups in your browser](https://axcxz1.github.io/soloforge-release-gate/inbox.html) · [Get the complete lab](https://axcxz1.github.io/soloforge-release-gate/inbox.zip) · [Original trace](https://axcxz1.github.io/soloforge-release-gate/hold.html) · [Worker clock](https://axcxz1.github.io/soloforge-release-gate/pickup.html#worker)

## Reproduce without an account

Use the ZIP, which includes the experiment inputs and output. The repository excerpt holds the primary source files. From the extracted `inbox` directory, use Python 3.11+ with no installed packages.

```sh
python judge_receipts.py
python check.py --workers
```

The first script needs only `delivery_guard.py` and ten files under `cloud/`. They are two rosters and eight page captures. It cannot see the order of the two trials, the model replies or the ledger. It prints counts and an output hash. `decision-lock.json` records the actual files used in an isolated scoring directory. The authors already knew the cases. This isolation prevents accidental access to answers by the checker.

The second script checks archive integrity, verifies ordinary and ambiguous inputs, matches both exports to independently reopened databases, replays the agent's saved tool calls, then starts a new Python worker for each of 124 handoffs. For a short check, omit `--workers`. The tools and data are local. All tests use disposable files. Wall-clock timing, model requests, Sentry uploads and monitors are not repeated.

For an independent input check, put [live-review.zip](https://axcxz1.github.io/soloforge-release-gate/live-review.zip), [pickup.zip](https://axcxz1.github.io/soloforge-release-gate/pickup.zip) and [restart-lab.zip](https://axcxz1.github.io/soloforge-release-gate/restart-lab.zip) together and run `python verify_archives.py FOLDER_WITH_ZIPS`. This verifies the archived file hashes, agent and output statuses, first proposals, final choices, trace projections, and the Sentry poll export. The program never opens a live account.

## What was live

- **Patch review.** Local Qwen via Pydantic AI 2.84.0, instrumented with Sentry Python SDK 3.1.0. Each model saw a public issue title and two anonymized patch excerpts. Approval meant the selected patch passed archived SWE-bench checks. The model could hold or retry once after a rejection. No ticket went to an upstream project. [Source and method](../hold/METHOD.md).
- **Worker.** A second process polled every two seconds and drained once at the end. There were eight new reviews of four issues in two orders. Each decision fed all policies. Overwrite gave 8/8 correct final source queues and 6/8 correct pickups. Both errors were Astropy #14182. The review IDs were 166066 in one order and 166067 in the other. In the first order, number 2 is visible as A. In the second, number 2 is B. IDs identify the same physical patches across the two orders. [Receipt method](../pickup/README.md).
- **Investigator.** Four new sessions of a constrained Pydantic AI agent with an official Codex CLI adapter requesting `gpt-6.3-astra` at high effort. Each chose two numeric views, an optional third view, one job and two points to poll. It received two real SQL results and returned classifications for all eight historical reviews. The host offered four scheduling choices, implemented the SQL, restricted available tools and supplied a typed output schema. Generated text is never run as code. Each step started a fresh CLI request over the accumulated typed tool history. The CLI may not confirm its serving model. All 12 new calls appear under `codex-cli` in Sentry. Costs include CLI context on an existing subscription. The annotations and poll data are synthetic or numeric, with no original patch text or account identifiers.
- **Ablation.** We changed access to one stored feed. `resolution` comes from `pickup.decide` in the recorded SDK traces. `collection` is the recorded numeric Sentry Explore table for `pickup.take`. This is a local read-only query adapter to a frozen capture. The live investigator does not contact the production Sentry API to fetch rows. The worker view never includes correctness flags. No historical SQL results, roster mapping to the real project, past verdicts or model answers enter model prompts.
- **Two masks.** Feed off, on, then on and off with aliases, patch IDs and X/Y policies reversed. Alias 16 in 820101 maps to 166067, and 12 in 820102 maps to 166066. In the two hidden runs, aliases 14 and 15 both refer to 166041, a hold with no positive nomination. The same eight reviews were reused. The counts are descriptive. Two independent prompt outputs do not establish a general causal effect size.
- **Additional calls.** The simulation for an investigator uses the selected review's stored proposals. A replay can show that a bug is possible. It cannot prove which worker picked up an item in the original clock run. Each complete-feed agent found both real discrepancies, five matches and one unknown. Both no-feed runs declined to classify any of the eight. Each picked the same non-reproducing hold, in different masks. The tool intervention was selected before the optional third view returned. All four selected the first and closing polls.

| Decision on the eight live reviews | Caught | False alerts | Unknown |
| --- | ---: | ---: | ---: |
| Trust the final sender | 0 | 0 | 0 |
| Flag different pickup ticks | 2 | 1 | 1 |
| Flag every revision | 2 | 0 | 0 |
| Compare captured positive IDs | 2 | 0 | 1 |
| Each investigation with the feed | 2 | 0 | 1 |
| Each investigation without it | 0 | 0 | 8 |

The fixed join tied the model. The revision heuristic matched both errors on these eight but fails the same-input timing comparison below. A scripted test of every changed decision could also expose the race. There is no claim that the model beat an engineer or a fully specified search. Its observed contribution was choosing a concrete test, running it and proposing an intervention without seeing the historical verdicts. Use deterministic code for recurring checks.

## What the controlled experiment changes

A review makes zero, one or two nonzero nominations. An early queue exposes the first one, then overwrites or retracts on final approval or hold. A private queue exposes no draft. A late queue waits for the final decision. A receiver's first pickup is durable. It may be empty.

Each pair uses the same recorded decision and two new disposable SQLite processes. Only the polling point changes. One consumer polls just after the first positive nomination if any, the other after the final decision. Both drain at close. No new model answers are generated for these pairs. For each arm the child reads its own file after commit, then the parent opens both files independently. See `lab/intervene.py`, `lab/local_sql.py` and `replay.py`.

| Group | Reviews | SQL handoffs | Changed pairs | Distinct issues affected | Wrong pickups if deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| First set, 16 issues in two orders | 32 | 64 | 13 | 9 | 0 |
| Extension, other issues in one order | 30 | 60 | 10 | 10 | 0 |

The 30 extension reviews were previously archived. The new measurement applies the schedule pair to them, including two immediate holds. No new live-model rate follows. Both groups were selected for research. The full fixed selection includes known disagreements. `lock.json` records the pre-investigation input files and plan. It is a local consistency record, not proof of independent preregistration.

For each of the 13 + 10 split pairs, any deterministic classifier limited to the identical producer observation must give the same answer twice, and one is wrong. Even a perfect lookup over that view tops out at 51/64 and 50/60 on these schedules. Job keys, timestamps and schedule labels are excluded. The earlier policy comparison in [the alert replay](../restart/ALERT.md) is separate. That one moved writes, deliberately excluded commit markers and compared reduced graphs.

## Use the check in a different app

1. Register one unique opaque ID per job attempt. Use stable IDs for choices and an explicit value such as 0 for a **confirmed** empty inbox. Emit `pickup.order` with `check.key` and `check.value` for intent. Emit `pickup.received` for the consumer's readback after transaction commit. In this replay the parent records that returned value once the child has finished. `check.late` and `check.draft` are reference policies used for the experiment.
2. In Explore, group `gate.scenario:inbox-pair span.op:pickup.order` by numeric `check.key` and `check.value` with count. Filter each dataset separately with `tags[check.set,number]:1` or `:2`. Repeat for `pickup.received`, including the two control values. We saved two visible pages per table. Large jobs must verify query coverage and sampling.
3. [Reconcile](delivery_guard.py) the two independent lists per registered job. Equal duplicates collapse. Missing or contradictory values remain unknown, even for a hold. Use an isolated job key for each tenant, version and attempt. Re-query incomplete windows. Emit at most one terminal verdict per job and policy. A real service needs its own durable deduplication and a way to surface overdue unknowns.
4. [Report](notify.py) a measurement span with `sentry.op=pickup.delivery_mismatch` only on confirmed divergence. The local Python check joined the two numeric exports. It sent audit spans back to Sentry once per handoff for overwrite and defer. The Sentry Metric Monitor counted that operation over five minutes. Its medium threshold was above zero and its high threshold was above the 124 possible overwrite handoffs. No outbound notification action was added. The Issue evaluated to 23 and resolved when the window rolled past, before the demonstration monitor was disabled. Natural resolution says nothing about whether a code change shipped.

The cloud results can also be obtained from equivalent durable SQL receipts. Sentry links the otherwise separate observations, captures the model's choice of experiment and provides native monitoring. A successful SDK call alone does not demonstrate complete data. [Observed coverage](https://axcxz1.github.io/soloforge-release-gate/proof/inbox-by-set.jpg) · [Cloud comparison](https://axcxz1.github.io/soloforge-release-gate/proof/inbox-diagnostic.jpg) · [Issue condition and timeline](https://axcxz1.github.io/soloforge-release-gate/proof/inbox-life.jpg).

The original Qwen traces omit message bodies. In the four new investigator conversations we enabled the exact synthetic CLI inputs and typed outputs. The app used an in-memory SDK transport with a field allowlist and checked the span packets before forwarding them. No live-model spans were generated for the SQL-only replay. `lab/agent.py` and `lab/model.py` document the adapter. Use `check.py` to reproduce locally, as the explicit recording mode requires separate CLI access and consumes model quota. The ZIP contains neither a live publisher nor credentials. The public source excerpt intentionally omits the private relay. Only the read-only ZIP includes all data files.

SoloForge builds on the author's prior queue and tracing utilities. Public benchmark inputs and upstream credits are described in the original kits. SQL.js is served locally on the demo site under its included license. Codex assisted design, implementation, experiments, analysis and writing. Gemini helped with drafts and independent review. No endorsement from library maintainers or Sentry is implied.

