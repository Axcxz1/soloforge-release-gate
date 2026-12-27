# Was the answer key wrong?

[Run the browser lab](https://axcxz1.github.io/soloforge-release-gate/false.html) · [Download the full archive](https://axcxz1.github.io/soloforge-release-gate/false.zip) · [Prior plan](https://github.com/Axcxz1/soloforge-release-gate/commit/d24af415f2201c37e6ee8657db1fc11b4ccfd8e5)

## Reproduction

The source view on GitHub shows selected files. For all the original inputs, dependencies and trace projections, use the ZIP. From inside `false-lab` with Python 3.12, run

```sh
python check.py
python lab/watch.py live
python lab/watch.py challenge
python lag.py
```

The first command verifies the files, reruns the pinned Python interfaces in isolated interpreters, exercises the disputed inputs on both the release and the local patch, then rebuilds both alert tables. The slug adapter requires text-unidecode 1.3. Without it the program still verifies both sets of saved observations for this adapter and skips only its library executions. The two watch commands read saved Explore tables and print alerts and unknowns without seeing any receiver database. The last command performs a post hoc look at seven stored table snapshots, including a preliminary observation before the first scored export. These observation times are not broker latency. No login or API key is needed. Use `python check.py --receipts-only` to skip cross-library executions while still running the independent table check.

For complete source replay, install the optional dependencies in a dedicated directory. The model replies are already recorded.

```sh
python -m pip install --target modules -r requirements.txt
python check.py
python replay_agent.py
```

`replay_agent.py` uses the original typed calls with a Pydantic AI FunctionModel, verifies both prompt digests for every follow-up, executes the Python tool afresh and compares the final decision. It disables outbound connections. All times shown in the browser belong to the captured calls.

For the actual message broker exercise, install the official [NATS server](https://github.com/nats-io/nats-server/releases/tag/v2.15.4) and put its executable on PATH or set `NATS_SERVER_PATH` to the full executable path. Then run

```sh
python replay_bus.py
```

This starts one temporary JetStream server on 127.0.0.1 and a separate durable push subscriber, replays the 32 assigned failure schedules and checks committed records. It will deliberately exit and restart **its own** worker in two tests. It cleans up the temporary server. Inputs are numeric messages. No mail, real tickets or paid model calls are made. Timing, process IDs and stream counters may vary. The original server was v2.15.4. No server binaries are shipped.

The `lab` directory includes the original research programs. The offline commands above do not invoke the CLI. Launching the generators separately in live mode requires your own Codex subscription and fresh output directories.

## Reading the study

- `STUDY.txt` contains the hash published before trials. `lab/design.json` includes the allocation and frozen application hashes. `lab/pins.json` gives exact Git revisions and file digests. `trials.json` holds model-proposed inputs, predictions, runtime outputs, reviewer choice and receiver evidence. All evaluation uses typed inputs to pinned Python, never model-written code.
- Each author saw the earlier function and the bounded interface, including the answer representation. It had no fixed version, hidden examples or scored outcomes. The experimenter had previously inspected the historical changes. The chosen interfaces expose some promising dimensions. This is a transfer test on selected tasks. There is no guarantee of training-set novelty.
- The eight changes cover boltons (two changes), humanize (one), python-semver (two), python-slugify (one) and tabulate (two). They were the eight remaining pairs in a twenty-change archive outside the twelve cases in our previous author study. Two arms requested four examples each. There were 64 proposed input positions. Two examples exceeded the four-character separator input limit. The original result stands. In `expanded-guard.json` allowing the literal false as a typed value yielded TypeError on both builds for each previously excluded input.
- A strict witness must change behavior between builds and exactly predict the upstream repair. A separate reviewer saw the four results for only one anonymous version. Its selected row was admitted only for a valid, observed discrepancy. The repaired version was never a runtime filter. We used it later to score. The strict report column counts reports on the older build selecting such a witness. A report against the later build is labeled a false alarm under this historical convention even if the reference still has a bug.
- Coverage was 6/8 for ordinary instructions and 7/8 for paired examples. The strict final scores were 4/8 in each. Two reviewers nominated a length complaint for a legacy slug function that explicitly documents mapping separators after truncation. Their own observations matched the prediction and the host held the nominations. No historical score was rewritten.
- 251015 is the only suite with valid prediction disagreements on the repair. The repaired version was slot 1. Review 502030 picked example 3. With width 3, the caller saw `Tru` followed by `e` rather than `Fal` followed by `se`. The display adapter joins lines with a vertical bar. The new follow-up tool keeps raw line breaks.
- All four follow-ups in `disputes.json` were designed **after** this anomaly was noticed. The two disputed examples were independently presented on each of two unnamed builds. The reviewer could choose four controls. Both reports on the published package cite the same input with and without a width. Both decisions on the local patch were holds. These four cases involve a single underlying behavior.
- The source in `research/table/wheel` came from the official [0.10.0 wheel](https://pypi.org/project/tabulate/0.10.0/). We independently checked the released source with a separate installation. The test also runs the historical change and [upstream master at 268615a5](https://github.com/astanin/python-tabulate/tree/268615a5c27dc40e5c22454c07b44d5c50410da0). `research/table/suggestion.diff` is a local experiment. The 216 comparisons per version are twelve strings, three formats, three fitting widths and two parsing settings. They all concern the display contract. The 18 changes are repeated settings on one value. There is no priority claim or upstream submission.

## What the worker proves

A reviewer nominates 1–4 or holds (0). On the eager lane the first mismatch can reach the subscriber while review is ongoing. A later message updates the final record. On the held lane the subscriber only sees the decision. A row records the first actionable notice per job and lane. A terminal receipt exists even for a hold. It is emitted **after** the SQLite transaction exits successfully and before acknowledging JetStream. A separate read-only connection scores delivery against the final decision. Row identity matters, even if two examples expose the same defect.

For the 32 live decisions, the eager lane delivered a different row four times and sent four notices that should have been withheld. The held lane matched all 32. We also ran 32 scripted cases on a real broker, kept separate in `faults.json`. Of 95 delivery attempts, five rolled back and seven committed without an acknowledgment, including two worker exits. All twelve redeliveries were acknowledged with no duplicate inbox row. This is not a general exactly-once guarantee.

`lab/watch.py` uses only the registered IDs and two kinds of Sentry events. It groups `test.ruling` and terminal `broker.receipt` by sequence and lane. One distinct value on each side yields match or alert. Missing and conflicting values yield unknown. The same value repeated counts once. The local program reads the exported numeric projections. No hosted notification rule was installed. `early` and `tables` contain two reads of the same original event cohort. Each read consists of several Explore queries and is not an atomic snapshot.

| Source | Correct alerts | False alerts | Confirmed matches | Unknown (actual mismatches) |
| --- | ---: | ---: | ---: | ---: |
| Model runs, first read | 4 | 0 | 40 | 20 (4) |
| Model runs, later | 8 | 0 | 56 | 0 |
| Injected faults, first read | 10 | 0 | 35 | 19 (6) |
| Injected faults, later | 15 | 0 | 47 | 2 (1) |
| Injected faults, complete local span set | 16 | 0 | 48 | 0 |

Against the full local receipts, the naive rule “first discrepancy differs from approval” raised eight correct alerts and eight false ones across both live lanes. The final sender row missed all eight. The actual receipt signal needed both ends of the trace. Do not add these baselines or treat the two policies on a single job as independent trials.

## Provenance and limits

56 CLI model requests were instrumented in Sentry via Pydantic AI 2.84.0 and Sentry Python SDK 3.1.0. The requested model was gpt-6.3-astra high. CLI events did not always identify the serving model. Tags in Explore identify the adapter as codex-cli. The 715,443 usage tokens include CLI context. We also sent separate numeric spans for fault controls, local replication and alert analysis. One scenario name appeared as [Filtered] in Explore. The original project retained its data scrubbing. The delivered projections omit private trace IDs, account URLs, user paths, keys and raw transport headers. Of 1,436 local SDK spans, 1,434 were accounted for in the corresponding saved Explore groups. One live preview and one scripted final decision were absent. All 56 model calls were visible. An HTTP receipt alone cannot certify query visibility.

This work extends our earlier [SoloForge experiments](https://axcxz1.github.io/soloforge-release-gate/pickup.html). The distinction between a test attempted and a defect reported, and the prompt comparison, were inspired by [Squid Ink](https://github.com/asi-mir/squid-ink/tree/c932bd0879898010858ad979a76436b67b0b8f8b). No competitor code or execution logs are bundled. Each library’s source snapshot has its original license alongside it under `pins`. The separate renderer snapshots use the tabulate MIT license in `research/table/wheel/LICENSE`. The demo uses the existing Pyodide runtime. Codex assisted implementation, analysis and writing. Gemini reviewed the design and evidence.
