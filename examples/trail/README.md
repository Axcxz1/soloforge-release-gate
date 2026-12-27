# Recover a regression test from a Sentry receipt

[Run in the browser](https://axcxz1.github.io/soloforge-release-gate/recover.html) · [Download the kit](https://axcxz1.github.io/soloforge-release-gate/trail.zip) · [Original model study and real broker](https://axcxz1.github.io/soloforge-release-gate/false.html)

## Start with no case ID

Unzip the full kit, enter `trace-lab` and use Python 3.12. The GitHub source view contains the key routines, the archive also contains the data and licensed sources.

```sh
python locate.py explore
python locate.py explore --ledger-only
python queue_cases.py .
python kit.py --write-test recovered.py
```

The last command creates a **new** file. The verifier runs both versions on all three sets of arguments. It needs no login, model or network. To see a failing regression test in a separate environment with `tabulate==0.10.0` installed, run `python recovered.py`. Failure on this version is the expected demonstration. The assertion compares rendered text with the unconstrained version after joining lines. It does not embed an expected word or execute model-generated source.

## What counts as evidence

The earlier live run tested eight historical changes in five Python libraries, using two prompts per change and two anonymous builds per prompt. The test agent had already uncovered a disagreement on the repaired build before this reconstruction. The author knew the incident. This follow-up asks how much a new process and a new agent can recover from the original telemetry and a detached, typed registry. It is a retrospective mechanism test, not an estimate of new-project discovery rates.

1. Start with a register of 32 IDs from the original run. It identifies expected reviews, with no results. In Sentry Explore filter `gate.scenario:cross-worker gate.mode:live span.op:test.ruling`. Export numeric sequence, job, slot, choice and requested. Zero is a real hold. Do not equate it with missing evidence.
2. Count unique build slots grouped by job and nominated example, excluding zero. The two slots are separate reviews of the **same test suite**, not two model families. The raw requested field gives two leads. At job 251010, the proposed output already matched what was observed. Both nominations conflicted with a [documented legacy rule](https://github.com/un33k/python-slugify/blob/fee5aa338d3bd7a9e36c269e33b496a7848edc44/slugify/slugify.py#L175). After the application evidence check, grouping by job and admitted choice leaves one double hit, 251015 and test 3. The aggregate tables are independently checked against the detailed rows.
3. Export `broker.receipt` events with `check.terminal=1`. Lane 1 is eager, lane 2 waits. Select numeric review ID and effect. The classifier reads these two tables and the decision table before any example values. It compares both lanes for every review. Duplicate copies of one value agree. Missing or conflicting values produce unknown. The clean runner gets only that program, those three exports and the ID register. A fresh working directory removes accidental context; it is not a claim of OS sandboxing.
4. Four alerts concern holds. Four concern a different row. Group the latter by suite, chosen index and first received index. There are three distinct substitutions. One appears on both builds. Now, and only now, open `inputs.json`. This contains all 64 input positions with adapter keys. It was stripped from the existing test registry for the reconstruction. No predictions, outcomes or votes are supplied there. The runner can recover specific examples because that separate registry exists. Trace IDs alone cannot reconstruct arbitrary lost text.
5. `audit/receipts.json` is a separate projection of final intent and the worker’s actual database, only used for scoring. All eight alerts match real discrepancies. With the receipt feed hidden the signed choice is still identifiable. All 64 delivery outcomes are unknown. Another independent event log with the same fields could support this check. The experiment uses real Sentry tables as the operational inputs, not an assertion that other systems cannot do it.

## Try to break it

`python kit.py` renames the entire suite and review ID spaces 128 times, shuffles rows and perturbs each of the 64 receipts through removal, duplication and conflict. This amounts to 192 controlled mutations of existing data. It verifies the run against Sentry’s distinct counts and the independent receiver. `explore/history.json` is the seven original observations. Later job-to-slot metadata is used solely to label the earlier review IDs. The release simulation would first queue the double hit at 20:06:16 UTC+8. The earlier 20:02:46 table already shows one of its two reviews. The new agent ran later against these stored observations. No background cloud alert was enabled.

## What the new agent did

Every nonempty substitution went to the same program. The two inputs were presented without old predictions, version labels, old code, review text or a verdict. The new model predicted both strings and supplied its own control, the tool ran all three examples on two anonymous implementations, and a second call chose a finding. Version order was randomized once per task. The order draw placed the received test second on all three initial runs. The three additional calls to the workflow swapped only the two inputs, retaining the implementation order. This check was added after seeing the initial order and the answers. The exposures are paired and not independent.

| API | Implementations | Outcome in both orders |
| --- | --- | --- |
| tabulate | 0.10.0 and the local one-line patch | Identified the public release and preferred the width-eight input from the worker. |
| python-semver | Pinned parent and fix | Identified the earlier comparison failure and preferred the worker’s input. |
| humanize | Pinned parent and fix | Chose a new control and criticized both. Its rounding expectations conflict with upstream examples. Treat this as disputed. |

The follow-up uses the installed-release source and an experimental local patch for tabulate, not the original two historical builds. The width test was already known. We make no priority claim or upstream-fix claim. One humanize forecast also used the micro sign where the library uses Greek mu. Keep that exact-string difference in the record.

Sentry shows six fresh agent flows, twelve model calls, six ordinary tools and two implementation executions per tool. The CLI requested gpt-6.3-astra high. Its replies did not always confirm the serving model. The Sentry adapter label is codex-cli. The 151,385 tokens include CLI context and come from an existing subscription. The per-case rows and projections are in `fresh`. All package verification is offline. Optional replay of Pydantic AI with stored replies:

```sh
python -m pip install --target modules sentry-sdk==3.1.0 pydantic-ai-slim==2.84.0
python replay_agent.py
```

The new workflows used the earlier [SoloForge input archive](https://axcxz1.github.io/soloforge-release-gate/false.zip). The repository includes a question inspired by [Squid Ink](https://github.com/asi-mir/squid-ink). Library sources and licenses for python-humanize, python-semver and tabulate are retained in `pins`. The tabulate change is local. Browser execution uses the previously bundled Pyodide runtime with notices. Codex assisted development, instrumentation and writing. Gemini reviewed the design.
