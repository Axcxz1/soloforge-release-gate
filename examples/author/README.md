# Did the agent submit the test it tried?

[Explore the pairs](https://axcxz1.github.io/soloforge-release-gate/author.html) · [Initial plan](https://axcxz1.github.io/soloforge-release-gate/proof/write-test.txt) · [Paired repeat](https://axcxz1.github.io/soloforge-release-gate/proof/word-order.txt)

## Check without running a model

From the extracted `author` folder, with Python 3.11 or newer, run

```sh
python check.py
```

The standard-library check reconstructs the input pairs from both messages, regrades saved outputs and checks six Sentry Explore tables. Input identity means exact equality of the two argument lists, in order. Changing an expectation while retaining the inputs is a different event. The local records include the short answers and actual returns. They omit service accounts, private conversations, machine paths and raw SDK identifiers.

## Execute an original example

The application never executes a model's proposed code. The model supplies strings to a fixed function adapter. A fresh process imports the library at a pinned public revision. The tests are ordinary library calls.

The following optional commands use uv. The first downloads only the pinned public source material needed for the humanize example and checks each required file against the study manifest. It does not run that code. Check the contents of `source` before the second command.

```sh
uv run execute.py --download
uv run execute.py
```

Use `--id 118007` for the negative fraction example (the default), `--id 118003` for rounding at an SI boundary, or `--all` with both commands for all 12. The app uses a temporary copy of only the selected library files, verifies their hashes, and checks old and corrected behavior. Historical revisions can depend on platform and Python packages. A download can fail independently of the offline consistency checks.

## Protocol and interpretation

The agent received the maintenance request, a bounded earlier implementation, and the type conventions of an adapter. It had to create a regression example and a second nearby example that retained its old behavior. It had no menu of finished patches, pass annotations or target implementation. The comparison used actual public revisions from `mahmoud/boltons`, `python-humanize/humanize`, `python-semver/python-semver` and `un33k/python-slugify`. I had studied these tasks before. A public model may already know an issue. There is no novelty or training-data claim.

The initial tool executed the draft on the old release. It returned the actual values, without showing the target. The final submission was executed on both revisions. It passed if its expected result failed on the old release but matched the corrected one, and the neighboring assertion matched both. A failure could also be an exception from an old API. The evaluator never treats a model's own explanation as ground truth. All 11 initial submissions passed without needing a validator retry. This experiment does not reproduce the early-insert failure in the main story. It tests whether the input inspected by a tool still identifies the submitted artifact.

A humanize number-formatting task was the pilot. It prompted the identity question. The other 11 form the reported group. 10 of their initial drafts passed and 11 final pairs passed. The original submission instruction repeated “Supply one new input list” after the old run. All eleven submissions changed their arguments. Their old probes cannot verify the new inputs. Rejecting changes outright would also have blocked eleven valid pairs.

| Condition | Same argument lists as first probe | Final pairs passing |
| --- | ---: | ---: |
| Original | 0/11 | 11/11 |
| Delete “new” in continuation | 11/11 | 11/11 |
| Explicitly allow reuse and correction | 11/11 | 11/11 |
| Repeat original | 0/11 | 11/11 |
| Repeat deletion | 8/11 | 11/11 |

The continuation studies used the original first draft and the actual old-version tool reply. Only the next model answer was newly generated. The first two changes were exploratory. Before repeating I committed the 11 IDs and both serialized prompt fingerprints. I alternated dispatch order, using three workers. I did not control provider-side sampling or completion order. The repeated result supplies an important exception to the first perfect contrast. It is not a fresh sample of issues. Neither variant improved final correctness in the repeated comparison. In the humanize example, preserving the arguments while revising the expected string allowed the original test to be useful. Merely checking the argument lists would miss that difference.

## What Sentry measured

The Pydantic AI FunctionModel used the Codex CLI configured for gpt-6.3-astra at high effort. The CLI responses did not independently confirm a serving model identifier. The tool call was real. A local adapter represented each constrained JSON reply as a typed Pydantic AI call. The 11 task runs used 22 model calls and 285,189 CLI tokens including framing. The pilot used another two calls and 25,837 tokens. Later continuations used 44 new model calls. The first replies inside these branches are reused prefixes. They do not count as extra calls.

`live.json` contains numerical projections of the original SDK events. `audit.json` contains one new independent result check per variant. The audit includes the 11 original submissions, 44 continuations and the pilot. The second-turn ablations were not sent as additional live agent traces. Filter `gate.mode:live gate.scenario:write-test` or `gate.mode:audit gate.scenario:test-identity`, then exclude 118001. Exact filters are saved in `tables`. The two operations overlap the same tasks. Do not combine them to estimate prevalence.

The `application`, `alternatives` and `repeat` directories preserve source files for inspection and fingerprint verification. Their live launchers require the original private study layout. The portable entry points are `check.py` and `execute.py`. The upstream libraries remain the work of their authors and are not included in this archive. The fixed callable adapters, browser display and experimental tooling were constructed with Codex assistance.
