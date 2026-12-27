# Two checks for an AI reviewer

[Interactive lab](https://axcxz1.github.io/soloforge-release-gate/pickup.html) · [Main review](https://axcxz1.github.io/soloforge-release-gate/hold.html) · [Plan committed before the new calls](https://github.com/Axcxz1/soloforge-release-gate/commit/e9bbfab89fff44fac767e970475e5ee6eb2566be)

## Reproduce locally

Extract [pickup.zip](https://axcxz1.github.io/soloforge-release-gate/pickup.zip). In its `pickup` directory, use Python 3.11 or later. No service login, model, package install or network is needed for these checks.

```sh
python check.py
python check.py --all
```

Both commands actually execute the typed examples on the two submitted functions and the upstream version. They verify six captured Explore tables against the 16 redacted SDK trees, recompute the inputs from the models’ answers, and compare each approval to the worker's first pickup. By default the script creates new SQLite files and a separate process for the two pickup orders on 66066. The second command repeats that part for the complete set of 64 controlled replays. The fresh SQL run verifies content and order. It does not attempt to reproduce wall-clock delays.

The original frozen timing source is in [live-review.zip](https://axcxz1.github.io/soloforge-release-gate/live-review.zip). To independently recompute the gap, pass its local path to `python timing.py path/to/live-review.zip`. The timing study selected only `paired` observations. The other 30 reviews are excluded. A marker after a commit is not a measurement of SQL duration.

## First pickup

Each model answer flows into four local policies in the same experiment. The markers for the earlier three queues are retained as separate diagnostic controls. A visibility decision and the worker's read are serialized on the source file. Only the worker writes to its separate, attached receipt file. A unique key there keeps the first pickup. It never edits that record. A separate read-only connection checks both files. The application's own final decision is the authority for the delivery check. It may itself be imperfect.

- `key` keeps the first visible nomination.
- `repair` exposes that same nomination, then overwrites it with the approved ticket or withdraws it on a hold.
- `draft` stores a private candidate, then publishes only the approved content.
- `late` first inserts the ticket after approval.
- `before` and `after` are deliberately ordered schedules on 32 prior reviews, one execution per order. Original recorded answers, normalized requests and validators agree across the two. There were 13 wrong early pickups with later correction and none with pickup after correction. This is a mechanism test.
- `clock` covers eight new local Qwen reviews, four public issues with both position orders. A fresh process polls every two seconds and drains once at the end. Both wrong pickups belong to the same Astropy issue. The other six runs include five immediate approvals and a hold. No ticket leaves the test databases. No production-frequency claim follows.

In `queue.json` times are milliseconds since the main process observed the worker’s ready-to-run handshake, measured with the host monotonic clock. The first-pickup timestamp is recorded inside the transaction. A tick is one poll including the final drain. Sleep and scheduling introduce jitter. Positions A and B swap. The labels array maps stable numeric candidates 1 and 2 to those display positions. The en dash represents no decision or no ticket. Check mismatches use 1 for a difference. On a pickup event 0 means the worker took nothing new under that policy.

For the new Astropy run 166066 the two physical choices map to B and A respectively. Poll 15 took candidate 2 in the repair queue. The final decision was 1. Poll 23 picked up candidate 1 for draft and late. A changed row is insufficient evidence of what the recipient saw. The trace clock includes process startup and its origin differs from the worker clock. See the [recorded table](https://axcxz1.github.io/soloforge-release-gate/proof/pickup-active.jpg).

`native/` preserves the core application, worker and transaction code, the Pydantic AI and Sentry instrumentation and the model adapter. `local_sql.py` extracts those same SQL paths with silent span contexts for the standard-library reproduction. Model invocations, SDK exports and browser reads are captured observations. The kit contains projections, not account access, conversation transcripts or raw provider settings.

## Agent-designed tests

The model received two anonymous Python endings, shared function logic, an interface, a maintenance objective and a four-input budget. The reference and the previous failure example were withheld. See `cases.py` for the exact interface, `study/trial.py` and `study/provider.py` for the supervised calls and `models.json` for requested inputs, predictions, short test properties, response digests and numeric usage. The letter codes are scoring labels, hidden from the model. All execution is limited to fixed source files. The model returns typed data only.

F and R are the [two recorded edits](https://axcxz1.github.io/soloforge-release-gate/review.html). The first was originally rejected for its import. In an isolated follow-up it also passed the 76 selected destination checks. X and Y are constructed controls, removing the import from the flawed approach and adding one to the correct approach. FR and YX contain one faulty ending, RY contains two correct endings and XF contains two flawed endings. The eight presentations include each reverse order. The researcher knew the case. This is one contract under controlled variations.

Each condition has four paired inputs. A witness requires an exact upstream forecast before execution and at least one conflicting candidate. A candidate disagreeing with a bad forecast while matching upstream is counted as a false flag. The first probe is shared by the interactive and masked continuations. The first probe and its returned values feed the interactive second call. In the masked continuation the actual values are replaced with null, and a fresh model invocation proposes three further examples. A separate one-shot model proposes four examples at once. These three paths share data. They are not 96 independent experiments.

All three paths predicted 32 out of 32 exact strings. For all six presentations with a defect, all three exposed it on the first example. They did not flag either correct pairing. The programmatic grid with prior knowledge reached the defect on its third input. Reordering that grid could change this result. The simple power grid got zero. On the original pair, 187 of 256 fixed random samples from a chosen boundary grid exposed the discrepancy. Exactly 63 hit on input one. The same draws and bug appear across presentations. `check.py` reports the repeated total, 1122 out of 1536. These programs have no own string prediction and use the same upstream check for exposure.

The staged CLI runs requested gpt-6.3-astra high. The Pydantic AI FunctionModel is labeled codex-cli in Sentry. The CLI does not confirm the actual serving model in every reply. Sentry contains the eight interactive runs, 16 chat calls including the shared probes. The eight masked and eight batch calls are measured separately. CLI input includes operating context. Token counts are provider usage, not dollar charges.

## Sources and credits

- [python-humanize/humanize parent](https://github.com/python-humanize/humanize/tree/7574e0cc377d80db0d2756fc2c5e0b8799a6f8b4) and [upstream change](https://github.com/python-humanize/humanize/commit/823ad6096e1e5ba82ea876ce761fc2efebd76157), MIT. See `humanize-LICENCE.txt` and the source digests in `filesize_lab.py`.
- [Earlier public records, providers and archived SWE-bench checks](https://axcxz1.github.io/soloforge-release-gate/hold.html#method). We reused the earlier SoloForge fixtures and tracing helpers.
- Sentry Python 3.1.0, Pydantic AI 2.84.0 and a local Qwen model via OpenAI-compatible transport. Only numeric measurements and allowlisted operation names went to the dedicated Sentry project. The browser uses the site's bundled [Pyodide runtime](https://axcxz1.github.io/soloforge-release-gate/try/NOTICE.txt).
- Codex assisted development, experiments, analysis and writing. Gemini reviewed the design and evidence. The data cannot authenticate the private project independently of its owner.

