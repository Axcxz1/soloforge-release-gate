# One accepted patch. One different row.

This directory is the source view. The [executable kit with its data](https://axcxz1.github.io/soloforge-release-gate/queue.zip) is in the repository root. Use the extracted kit for all commands below. From the repository root, a clean local start is

```sh
python -m zipfile -e queue.zip .
cd queue-demo
```

[View the interactive investigation](https://axcxz1.github.io/soloforge-release-gate/queue.html) · [Data sources, observation boundaries and controls](METHOD.md)

The model chose the item in the first position twice. The patches switched places between independent reviews. After evaluation the accepted patch was 2. Keeping only the first insert left patch 1 in the queue.

This experiment uses **a real review agent, a replay of its answers and a disposable queue**. The original agent could not submit code. No external service, repository or real work queue was changed by the experiment.

## Start here

Unpack the complete folder. The first three commands use only Python 3.11 or later. No network or account is needed.

```sh
python read_table.py
python check.py
python test_reader.py
python crash.py
```

To replay the Pydantic AI callbacks and inspect the actual SQLite rows, use [uv](https://docs.astral.sh/uv/). If packages aren't cached, the first setup downloads dependencies. The program itself disables network access. It uses a local in-memory Sentry transport. It never needs a DSN, model server or API key.

```sh
uv run replay.py
uv run replay.py --all
```

For the first example, read the three lines beginning `inside`, `key` and `after`. You should see `SQLite [1, 2]`, then `SQLite [1]`, then `SQLite [2]` for the reversed second opinion. The run also prints the unchanged-order control. The full option exercises 33 cases under both schedules and all three policies, once with and once without the output observations. It adds ten scripted queue controls and a separate set of single-run tests.

## What to look for in the trace

The original verification agent used an ordinary `open_case` tool and an output function named `test_pair`. The reviewer that compared the two patch excerpts used an output function named `decide`. A model tool call in the response is a proposal. Whether it results in work depends on the execution path.

[Pydantic AI 2.84.0](https://github.com/pydantic/pydantic-ai/blob/8876392c1b3e1273c4b419e5977ad89dcd98826d/pydantic_ai_slim/pydantic_ai/tool_manager.py#L1620-L1635) sends output tools through output hooks. [Sentry Python 3.1.0](https://github.com/getsentry/sentry-python/blob/c517f525acbfb3b0b283775dd9db41a959a1ba0a/sentry_sdk/integrations/pydantic_ai/__init__.py#L89-L110) observes ordinary tool execution. These are intentional boundaries. The experiment adds custom spans without changing the meaning of a built-in tool count.

- `output.process` wraps processing and validation of a tool-based function result. It may run before the actual function. It may fail after the function returns.
- `output.body` wraps the output function. It says nothing about a later validator, which attempt won or how many writes were performed.
- `queue.add` is recorded after a successful insert transaction. Its duration only measures the marker. The independent check opens a new SQLite connection and reads the contents of the database.
- `check.review` covers one task. `check.result` is the stable identity selected after validation. It is set by the application, not by the model or by the telemetry checker.

## Try the observations on a local agent

See `output_check.py`. Keep your existing instrumentation. For a named Python output function, add `OutputSteps()` to the agent's capabilities and apply `@body` to the function you pass to `ToolOutput`. See `pairs.py` and `lane.py` for complete examples. The observer records counts and status. It neither changes the retry policy nor guarantees that unrelated SDK integrations omit content. Partial streaming updates, other SDKs and tasks running concurrently on other machines may need different handling.

When the callback represents a nomination, keep the callback free of durable writes. Validate the nomination, then enqueue the accepted result. Make redelivery of the same approved request idempotent. A permanent key for one issue is only appropriate to this one-approval simulation. In a real release system, a new authorized revision needs its own identity. A conflict with a different payload deserves an explicit check. A database constraint alone cannot tell which version passed.

## Reconstruct the Explore query

Use one run and one policy at a time. The archived query for `key-all.json` is

```text
gate.scenario:output-pair gate.mode:replay
gate.variant:key check.order:second
span.op:[check.review,queue.add]
```

Group by numeric `check.job`. Show `count(spans)`, `sum(check.result)` and `sum(out.lane)`. For the two unique-key policies a complete case has one workflow root and zero or one insert marker. Only under that condition does a sum of the identity column describe a single ticket. The marker has no result field and the root has no ticket field. Identity codes are 0 for a hold, 1 for the first patch source, 2 for the second and 3 for one ticket proposing both. Under the unkeyed policy, aggregate 3 could also mean two separate writes. The script checks full records for that policy.

`read_table.py` reads the table names and column strings used in this archive. `python read_table.py key-all after-early after-all again-all` replays the observations without connecting to a tenant. Exported rows are usable even without the web page. Supply a complete, distinct job inventory, not just the IDs visible in a query.

**Check the detail before taking any action.** A Sentry aggregate can be an estimate. A write can commit before its span ends. Sampling, filtering or an interrupted process can hide evidence. A hold with a missing insert marker can look consistent. The checker only diagnoses the observations it is given. Check the actual store before repairing or retrying a job.

## Limits and provenance

Read `METHOD.md` for task selection, counters, negative controls, versions, source attribution and exact replay scope. Each source file in `records` is an exact excerpt of a previously published data archive. `SHA256SUMS` lists all files in this kit except itself. Hashes detect accidental differences. An offline archive cannot authenticate a Sentry account.

[Interactive demonstration](https://axcxz1.github.io/soloforge-release-gate/queue.html) · [Live verification example](https://axcxz1.github.io/soloforge-release-gate/order.html) · [Earlier experiments](https://axcxz1.github.io/soloforge-release-gate/results.html)
