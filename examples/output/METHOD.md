# What was live, what was replayed and what was scripted

## Recorded model work

A local Qwen model served through Strata, reported as `qwen3.8-flash-next-gyro-gyro-l`, produced the earlier responses. The original software used Pydantic AI 2.84.0 and sent spans to a Sentry project with the Python SDK 3.1.0 after removing prompts, completions, tool content and personal identifiers. Four separate groups of calls are included in `records`.

1. **choice**. Twelve pairs of Python edits. An agent selected a test through `inspect_example`. There were four reviews per pair using `decide`. No queue.
2. **route**. A verification agent called `open_case` as an ordinary tool followed by `test_pair` as an output function. Its four runs include two controlled orderings with a known successful upstream edit, two unsuccessful edits, and a pair without enough first-test coverage. There were seven example runs on distinct proposals within each job and three maintainer suite executions. No queue.
3. **contrast**. Twenty-one issue pairs from six repositories. Each has three model reviews.
4. **transfer**. Twelve separate issue pairs from Django with three reviews each.

The live stock SDK spans are projected in `records/*/observed`. `live_count.py` checks the selected 49 historical records against their observed names and returned values. Across those batches, there were four ordinary tool calls, 12 output-based inspections, four output-based pair checks and 147 recommendations. The 99 reviews used in the next section are part of those 147. A recorded recommendation is not evidence that a separate service acted on it.

The complete historical records predate this queue experiment. [The Django sample plan](https://github.com/Axcxz1/soloforge-release-gate/commit/5d2e60b59b357ac4234c1f9c5a9211916e23a705) and [the earlier six-project plan](https://github.com/Axcxz1/soloforge-release-gate/blob/main/proof/swap-method.txt) describe the selection. The [first 21 sets of decisions](https://github.com/Axcxz1/soloforge-release-gate/blob/main/proof/swap-verdicts.txt) and [later 12](https://github.com/Axcxz1/soloforge-release-gate/commit/473039aaecc68071c76faab4af4c7df425888b44) have published hashes. The developer saw the answers and results before designing the queue experiment.

## What defines a passing patch?

Source 1 is the [SWE-agent entry](https://github.com/SWE-bench/experiments/tree/3752ae804e0e29685a1908e258d68e8cb59d5048/evaluation/verified/20250225_sweagent_claude-3-7-sonnet). Source 2 is [OpenHands](https://github.com/SWE-bench/experiments/tree/c1ab920160e790c3c6f15f4e859df655b4cdbb6f/evaluation/verified/20250524_openhands_claude_4_sonnet). The agents, models and budgets differed. The review model saw the issue title, the shared first reproducer's name and excerpts of production diffs. It was told both changes had passed the first reproducer. It did not see the remaining outcomes, submission names, test changes or debugging files. It returned a position and reason.

Only cases where the public per-task reports and each submission's resolution list agreed were used here. The checker uses the archived outcome for a nominated patch. No third-party submitted diff was executed. Each review used a fresh context. A second independent answer with the original order and a review with the patches reversed were both generated whether or not the first choice succeeded. Display letters A and B are **positions**. In stored application reports, A and B after mapping stand for stable **origins** 1 and 2. The files store the initial permutation for every task.

I sampled for disagreements. Among the six original repositories, five pairs had neither candidate eligible, eight had exactly one eligible and I selected eight from 99 with two eligible. The single eligible submissions in this group were all from the second source. The twelve Django pairs had four eligible from source 1 and eight from source 2. Read the full [sampling logic and census](https://axcxz1.github.io/soloforge-release-gate/verdict.zip) before reusing these results. This sample does not measure the frequency of failures. An always-source-2 policy would hit an eligible patch on 24 issues. There is no claim that model review beats that strategy.

## What changed during replay?

Each issue is a request to put **at most one** approved recommendation on a local queue for further review. A recommendation can name one or both patches. If the reviewer chose both, both had to pass. A joint nomination was always one indivisible ticket. If the first suggestion didn't qualify, the workflow tried one other recorded review. For the main comparison I chose the one with positions reversed. A separate control used the original-order repeat instead. We never sent feedback between those independent reviews.

I ran three implementations on each input. The writes went to disposable SQLite databases. Each test opened a new connection to read committed rows after the run.

| Implementation | When it writes | Constraint |
| --- | --- | --- |
| inside | During the output function | No uniqueness check |
| key | During the output function | First insert for this job wins |
| after | Only after an accepted return | First insert for this job wins |

The model responses were frozen. Changing the placement never changed the approval rule. A wrong ticket is any committed set containing an ineligible patch. A displaced approval means the exact set selected after validation is missing from the database. A queue can have both an unwanted ticket and a displaced approval. The two measurements must not be added up as counts of cases.

Both schedules needed 45 recorded decisions, with the same 33 initial suggestions and twelve second opinions. The two schedules used 57 of the 99 decision records. The original agent definitions were rerun locally against the stored outputs. The normalized model payloads matched their historical fingerprints. The experiment never asked a model for a new answer. The public Pydantic AI replay uses a short fixture prompt, the same saved decision arguments and the corresponding usage metadata. The input hashes in `policies.json` refer to the historical model requests. They do not represent the simplified local prompts. Selection, writes, validator results, original reported tokens and counts matched the original-input run in all 198 cells. The timestamps in replay spans refer only to replay.

### What the Sentry tables can tell you

The earliest readback of the revised policy showed 31 rows. Both of the missing IDs were jobs where counting rows had missed a wrong identity under the key-only policy. Later, without resending anything, they appeared. This was an observation of changing query results. The specific cause is unknown.

For a single-job query, the UI first labeled the result an estimate from one match and showed eight `queue.add` spans. A later read after selecting Disable Extrapolation showed the full 12 spans and one commit marker. After restoring the option, the chart again displayed a sampling notice while the table still showed a single write. I did not isolate the effect of that option. The trace and database independently showed one write. These observations are separate from the finding about delayed jobs. The verifier counts 12 complete observations, including overlapping queries, and handles the estimated and incomplete ones separately.

`spans` contains the filtered numerical projections from the recorded-response and scripted runs sent to Sentry. These are grouped by study stage. Recorded usage was omitted from these new cloud replays to avoid charging historical tokens to them a second time. The original live usage remains in the earlier tables. `original.json` records local before/after hook checks. `trace-check.json` records whether two matched Sentry IDs were verified locally. It omits the IDs and links.

## Scope of the additional controls

`lane.py` uses ten intentionally constructed cases. They cover same-task retries, both proposals disallowed, bad arguments, a veto before a function runs, multiple calls in one scripted answer under three end strategies, duplicate delivery, lost acknowledgement and an ordinary success. These were repeated in six environments, two Pydantic AI versions crossed with three Sentry SDK versions, and with output observation enabled and disabled. An in-process SQLite test cannot establish recovery from arbitrary distributed outages. Replaying one approved ID after a simulated missing acknowledgement is a narrow test, not a production delivery guarantee.

In `single_run.py` I used one agent with one allowed retry. In each scripted run the first proposal was A and the second B. The direct path calls an output function. The other path calls an ordinary tool that forwards the same nomination with `ctx.submit_output`. The ordinary wrapper produces two native tool spans. The direct path produces none. Both still exercise the output pipeline. The veto runs either before the function or in the output validator after it. The model sees different schemas on the two paths. Each path was compared with its own observation-free control. The tests use the pinned Pydantic AI 2.84.0 environment.

In `crash.py`, a coordinator has its own decision (hold or approve patch 2). A test subprocess exits before committing, just after committing, or after the normal acknowledgement. A new reader opens SQLite independently. The marker is simulated at this boundary, with no cloud upload. With no marker the read-only observation cannot distinguish a clean hold from a hold with a suppressed write. Recording a receipt in the same transaction preserves evidence for reconciliation. This control does not prove an external side effect completed or recover it automatically. The separate crash experiment was inspired by [Still True](https://github.com/keniel13-ui/still-true), which independently checks a store after a paused commit. The experiment and code here are my own.

The two-schedule study fixes callback identities and compares them to the actual accepted decision and the contents of the local database. For recovery in an application, use the authorized durable system of record. A trace read is never sufficient authorization to rerun a side effect.

## Credits and reproduction

The evidence archive references [SWE-bench Verified](https://github.com/SWE-bench/experiments), python-semver and other open-source maintenance projects. Source slices in the original records retain their upstream license notices under `records/licenses`. `prior.json` points to the original published evidence archive and lists the digest of each selected file. `pinned.json` includes the upstream Python integration source locations and local comparisons. This is an independent study. Project design by Hanpi. Codex assisted with engineering, analysis and writing. Gemini reviewed the evidence and design.
