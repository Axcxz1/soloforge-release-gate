# SoloForge · Eight wrong handoffs. Zero on the rerun. Eight in the replay.

[Choose when the worker reads](https://axcxz1.github.io/soloforge-release-gate/) · [Recount the Sentry spans](https://axcxz1.github.io/soloforge-release-gate/#cloud) · [Download the lab](https://axcxz1.github.io/soloforge-release-gate/handoffs.zip) · [Inspect the verification code](examples/handoffs)

A local worker took a rejected patch ID in eight of 20 reviews. Direct validation saved 27.5% of model tokens and kept every decision. The early queue had zero wrong pickups on the same 20 issues. On a controlled replay of only the eight retry cases, reading immediately after the first write brought all eight mistakes back. Waiting for approval prevented every wrong handoff observed in the study.

Across those eight cases I counted **100 worker polls between the first write and final decision, then zero**. An independent worker log and six Sentry Explore tables let you check the count and compare the original receipts. These experiments used selected archived SWE-bench reports and local test queues. The replay tests an order of events. It cannot estimate a production failure rate.

Extract the lab, enter `handoffs` and run the commands below with Python 3.11 or later. No credentials, downloads or model calls are needed after extraction.

```sh
python verify.py
python replay_policies.py
```

### What to inspect next

- [The first two pickups in the real Sentry warning](https://axcxz1.github.io/soloforge-release-gate/complete.html). Only one worker made a mistake.
- [All 35 reviews and the original monitor](examples/complete) · [Download the first study](https://axcxz1.github.io/soloforge-release-gate/complete.zip).
- [The 20 paired model reviews, schedules and the two-process SDK example](examples/direct-check) · [Repeat study archive](https://axcxz1.github.io/soloforge-release-gate/direct-check.zip).
- [Try one check per issue](https://axcxz1.github.io/soloforge-release-gate/complete.html#reviewer). Compare the reviewers with fixed choices on eleven new issues.

---

## Earlier investigation · The wrong pickup

[Reveal the receipts](https://axcxz1.github.io/soloforge-release-gate/inbox.html) · [Download the offline lab](https://axcxz1.github.io/soloforge-release-gate/inbox.zip) · [Methods and source](examples/inbox/README.md) · [Sentry Issue](https://axcxz1.github.io/soloforge-release-gate/proof/inbox-life.jpg)

One approval. Two identical final queues. Two workers that kept different patches. Toggle the evidence the investigator gets, run the SQLite comparison and verify how a Sentry monitor opened one warning for 23 wrong pickups.

## Earlier investigation · From a receipt to a failing test

[Try it](https://axcxz1.github.io/soloforge-release-gate/recover.html) · [48-second walkthrough](https://axcxz1.github.io/soloforge-release-gate/trail.mp4) · [Download the kit](https://axcxz1.github.io/soloforge-release-gate/trail.zip) · [Read the method](examples/trail/README.md)

A reviewer signed test 3. The worker took test 1. A standalone program can find that discrepancy using numeric Sentry Explore exports before opening a separate input catalog. You can run the recovered cases locally against real Python code.

## Earlier investigation · The false alarm

[Run the released Python code](https://axcxz1.github.io/soloforge-release-gate/false.html) · [Replay the agent](https://axcxz1.github.io/soloforge-release-gate/false.html#recheck) · [Verify an alert](https://axcxz1.github.io/soloforge-release-gate/false.html#alerts) · [Source and study design](examples/false-lab/README.md) · [Download the complete lab](https://axcxz1.github.io/soloforge-release-gate/false.zip)

The test writer found a disagreement on the version I trusted. A separate, blinded check reproduced it on the published release. The same example also exposed a delivery problem. The worker had acknowledged a different example before the reviewer chose its evidence.

## Earlier study · The wrong patch

[New worker and test-design lab](https://axcxz1.github.io/soloforge-release-gate/pickup.html) · [Eight live pickups and the anonymous test inputs](examples/pickup/README.md) · [Download the standalone verifier](https://axcxz1.github.io/soloforge-release-gate/pickup.zip)

**[Try it in the browser](https://axcxz1.github.io/soloforge-release-gate/hold.html)** · [Watch the 2:19 film](https://axcxz1.github.io/soloforge-release-gate/hold.mp4) · [Compare real Sentry readbacks](https://axcxz1.github.io/soloforge-release-gate/hold.html#receipts) · [Get the evidence](https://axcxz1.github.io/soloforge-release-gate/live-review.zip)

A reviewer picked A, got a rejection and switched to B. One unique key kept A in SQLite. A successful agent run can still leave its rejected answer in the queue.

I used a local Qwen model with native function calls, Pydantic AI and Sentry Agent Tracing. The agent read public code excerpts. A validator checked each nomination against its archived SWE-bench result. I ran three isolated queue policies inside each live review. No submitted patch was executed and no ticket went to a maintainer.

1. [Move the write](https://axcxz1.github.io/soloforge-release-gate/hold.html#ticket) and see which patch survives.
2. [Follow the call](https://axcxz1.github.io/soloforge-release-gate/hold.html#source) from the AI timeline to the output function in the full waterfall.
3. [Reopen the queues](https://axcxz1.github.io/soloforge-release-gate/hold.html#runs) for 32 reviews of 16 issues. The early key left 9 wrong patches and 4 tickets on holds. The late queue delivered all 27 approvals and left all 5 holds empty.
4. [Compare a simpler rule](https://axcxz1.github.io/soloforge-release-gate/hold.html#cost). Dropping the model retry reproduced every decision on that sample. With a fixed source order, checking the other option when needed found one more approval with the same 44 reads.
5. [Check a separate set of 30 tasks](https://axcxz1.github.io/soloforge-release-gate/hold.html#later). The last 18 were a test of a secondary prediction. All 30 stay visible, including the stronger fixed-source result.

### When there is no list of possible answers

[Inspect the test author](https://axcxz1.github.io/soloforge-release-gate/author.html) · [Download the runnable cases](https://axcxz1.github.io/soloforge-release-gate/author.zip) · [Method and conditions](examples/author/README.md)

A second agent wrote regression examples and neighboring controls against 11 previously studied Python fixes. It changed the inputs between inspection and submission in all 11. I replayed the same first drafts with a new model call and deleted one adjective. Three submissions still changed inputs. All passed. The useful check is to execute the exact proposal being delivered.

### Test the warning rule

[Try the lost confirmation](https://axcxz1.github.io/soloforge-release-gate/restart.html) · [Review the independent SDK comparison](examples/restart/ALERT.md) · [Download the fault controls](https://axcxz1.github.io/soloforge-release-gate/restart-lab.zip)

The same 13 reviews were flagged before and after the fix. They were all wrong in the early queue and all correct in the late queue. A separate read of actual tickets distinguishes the outcomes. The [new film](https://axcxz1.github.io/soloforge-release-gate/hold.mp4) shows this comparison. The [earlier version](https://axcxz1.github.io/soloforge-release-gate/hold-first.mp4) and [earlier captions](https://axcxz1.github.io/soloforge-release-gate/hold-first.vtt) remain available.

## Run the handoff locally

From the repository root, with Python 3.11 or newer, run

```sh
python -m zipfile -e live-review.zip .
cd live-review
python verify_all.py
cd native
python detect.py
uv run recheck.py
```

The Python checks use the standard library. The final replay uses uv to install pinned dependencies. No model or Sentry login is needed. The [source guide](examples/hold/README.md) explains the scripts and [method notes](examples/hold/METHOD.md) describe assumptions and failure cases.

![Sentry Explore for 64 database rechecks. Early insertion leaves 13 incorrect deliveries. Late insertion preserves all 32 decisions.](proof/hold-receipts.jpg)

## Earlier studies

The earlier [queue replay](https://axcxz1.github.io/soloforge-release-gate/queue.html) helped motivate the live review. Other examples below use different workloads. Their numbers stay separate.

### Move the 9

A repair passed seven upstream tests. Moving one digit exposed a regression. The agent had also proposed a working fix, but my checker refused to test it.

**[Try it in the browser](https://axcxz1.github.io/soloforge-release-gate/digit.html)** · [Watch the two-minute walkthrough](https://axcxz1.github.io/soloforge-release-gate/digit.html#watch) · [Inspect the Sentry observations](https://axcxz1.github.io/soloforge-release-gate/digit.html#timing) · [Download the evidence kit](https://axcxz1.github.io/soloforge-release-gate/verdict.zip)

1. Change `dev9` to `9dev`. Compare the returned build with the original library.
2. Find the four quick checks. Use the trial numbers to distinguish an empty test result from a failing test.
3. [Toggle two rules](https://axcxz1.github.io/soloforge-release-gate/digit.html#policy). Count all 16 requests or the seven distinct answer texts.
4. [Follow one agent call](https://axcxz1.github.io/soloforge-release-gate/digit.html#live). Read the tool result and compare each model response with the behavior checks.

The demonstration uses one real [python-semver maintenance change](https://github.com/python-semver/python-semver/commit/ea2524a51767cefab58a9b3bb6bcf38e5cdc7d54). The 2,340 short builds and 256 longer ones are targeted synthetic checks. The rules are retrospective and no patch was merged. The initial context comparison used one model call per run. The subsequent three agent runs each required a single tool call and a second model turn. Those are different experiments.

## Run it from the kit

In the extracted `verdict` folder, with Python 3.11 or later, you can run

```sh
python check.py
python move9.py 9dev
python test_handoff.py
python test_gate.py
```

To run the read-only tool and validators through Pydantic AI with the six stored model responses, use `uv run --no-project replay_agent.py`. Package installation needs network access on a cold machine. The replay itself blocks network calls. No model or Sentry credentials are required. It compares the normalized outbound requests and exercises real library and test code. The source, pinned dependency versions, recorded evidence and upstream licenses are in the kit.

[Original instrumentation and small reusable checks](examples/decisions) · [Public experiment fingerprints](examples/decisions/history.md) · [Python fixture](try/build_lab.py) · [Upstream license](try/semver-LICENSE.txt) · [Browser runtime notices](try/NOTICE.txt)

[Review the wider experiments](https://axcxz1.github.io/soloforge-release-gate/results.html) to see how a different checker changed the apparent winner of a prompt comparison, including an unchanged comparison and an independent archive. Keep denominators separate. [The two original failed proposals](https://axcxz1.github.io/soloforge-release-gate/order.html) show what happened before the retry.

## Earlier investigation · Was the retry worth it?

A coding agent spent 10.87 seconds answering the same request again. The staging rule that sent it back ran for 1.75 milliseconds. Once both Python patches were allowed into an isolated copy, both passed the same 76 tests.

**[Insert one digit and see which patch changes units](https://axcxz1.github.io/soloforge-release-gate/review.html)** · [Watch the 1:52 silent film](https://axcxz1.github.io/soloforge-release-gate/review.html#watch) · [Inspect real receipts](https://axcxz1.github.io/soloforge-release-gate/audit.html?job=764018#inspect)

## Take the check with you

[`second_answer.py`](examples/second-answer/second_answer.py) is a small Pydantic AI capability. It reads prior response metadata on the way out of a model request, while the native Sentry chat is still open. Use it beside your existing capabilities. It adds separate counts, keeps native usage intact and leaves your retry policy alone.

```python
from second_answer import RejectedAnswers

agent = Agent(model, capabilities=[*existing_capabilities, RejectedAnswers()])
```

[Installation and scope](examples/second-answer) · [Compare the test outcomes that changed](examples/second-look) · [Why a second HTTP call alone is ambiguous](examples/locate)

## Start with a number

Python 3.11+ works for the following commands from a checkout. They run fixed snapshots of the two answers on the actual library code. Review the fixtures first. No project login, new inference or network requests.

```sh
python try/filesize_lab.py 999900
python try/intword_lab.py
```

The [interactive page](https://axcxz1.github.io/soloforge-release-gate/review.html#run) runs the formatting examples in a local browser worker. The first download of the Python runtime is about 12 MB. [Python source](try/filesize_lab.py) · [humanize license](try/humanize-LICENCE.txt) · [Pyodide notices](try/NOTICE.txt).

## Reproduce the evidence

Download and extract any kit. Run its first command in the extracted folder. The initial checks use the Python standard library. They inspect the artifacts without executing submitted edits. Deeper worker tests and offline framework replays are documented inside.

| Kit | Starting command | Contains |
| --- | --- | --- |
| [answer.zip](answer.zip) | `python check.py` | Observer, paired live review, independent client records, synthetic controls and comparisons with Sentry tables |
| [reviews.zip](reviews.zip) | `python check_kit.py` | 16 fresh historical tasks in eight repositories, 32 live jobs, separate four-case calibration and post-score format checks |
| [retries.zip](retries.zip) | `python check_kit.py` | Earlier 36 runs on 12 other changes, framework receipts and 50 transport controls |

[Fresh plan](proof/review-plan.txt) · [Eight cases returned by Explore](proof/review-queue.txt) · [Digests before target grading](proof/review-sealed.txt) · [Previous plan](proof/cross-study.txt) · [Previous review queue](proof/selected-retries.txt)

## What the traces establish

* In one live coding job the native last chat showed 771 tokens. A separately counted 868 belonged to an earlier rejected response. The client received both. The second answer preserved a formatting property that the existing tests missed.
* With intentional rejection enabled only in the middle of a separate review, the capability identified the correct step. The reviewer then recommended the patch contradicted by its own evidence. Returning the comparison directly removed one narration request on the matched input. The same measured verdict also held in a live control with no induced rejection.
* Two main coding and review collections covered 68 live jobs, 200 successful chats and 216 model returns. The different feedback policies tied on the fresh target checks. The exact conditions and limitations are reported on the [evidence page](https://axcxz1.github.io/soloforge-release-gate/audit.html).

This is an independent study of historical changes. No patches were merged or submitted upstream. Source, prompts and generated code in the public fixtures are distinct from the numerical data sent to Sentry. The experiment used local GYRO-L inference, Pydantic AI 2.84.0 and sentry-sdk 3.1.0. There was no model API invoice. The examples are not a claim of natural failure prevalence.

## Sources and earlier work

The main formatting case uses [humanize](https://github.com/python-humanize/humanize/commit/823ad6096e1e5ba82ea876ce761fc2efebd76157). Selected library files, revision digests, license texts and source acknowledgments are included in the kits. See the [adapter notes](examples/second-answer) for links to the Sentry and Pydantic AI source. [Pyodide](https://pyodide.org/) runs the opt-in Python checks. My [earlier release project](https://github.com/Axcxz1/soloforge-dark-factory-v61) inspired SoloForge. Codex helped with implementation, verification and writing. Gemini independently reviewed design and evidence.

[Earlier studies and source examples](examples/README.md) include a [timer-triggered regression](https://axcxz1.github.io/soloforge-release-gate/retry.html) and [a separate worker handoff problem](https://axcxz1.github.io/soloforge-release-gate/placement.html). The [original decision lab](https://axcxz1.github.io/soloforge-release-gate/archive-start.html) is still available. These use different protocols and denominators.
