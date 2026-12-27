# Two commits, one reply

[Open the browser lab](https://axcxz1.github.io/soloforge-release-gate/restart.html) · [Download the complete supplement](https://axcxz1.github.io/soloforge-release-gate/restart-lab.zip)

This directory on GitHub is a source view. To run the controls, extract the supplement. Keep its folder structure intact. It includes the model observations used by the tests, without raw patches or service settings.

This extension tests the application after a prior write. It uses the same recorded model responses and the same local Pydantic AI implementation as the main study. There is no new live model call here. Only the 32 paired cases feed the process-exit exercise. The separate 30-case set is used for checking the observability result.

## A quick check

From the extracted `restart-lab/native` folder, use Python 3.11+ without optimization.

```sh
python audit_restart.py
python control_queue.py
uv run twins.py
uv run second_attempt.py
```

The first command recomputes the recorded comparisons with the standard library. The second exercises real SQLite files, including conflicting decisions, an unavailable receipt, a rollback and a claim that precedes recovery. The uv commands install pinned dependencies and use recorded responses with no model account. The second one deliberately ends **its own temporary child processes** after SQLite commit, before the application emits the confirmation marker. It never stops any user process or opens a user database.

For a full local reproduction, run `uv run second_attempt.py --all`. This creates 64 child processes, up to three at once, and up to four threads per queue for reconciliation. They use disposable files and can take a few minutes. Each child only runs the code in this kit. Its controlled exit code is 78 after a successful write. If a queue would not have received a write, the child completes normally. Closing the whole workload is unnecessary.

## 1. When two call graphs agree

`twins.py` is a reduced Pydantic AI reproduction. It reuses the recorded response bodies over an in-memory HTTP transport. It creates one database per variant, omits the extra commit markers and uses the same tool schemas, settings, error message and evaluator results. It never executes a patch. It compares three placements.

| Script label | Timing |
| --- | --- |
| `before` | Reject the invalid candidate inside the output function, before inserting. |
| `after` | Insert inside the output function. Validate its return value afterwards. This is the bug. |
| `late` | Validate the same return value. Insert only after the run returns an approval. |

Each placement runs once without the two custom wrappers and once with them. The replay compares trees of captured AI span names, operation types, status, parent edges and recorded allowlisted model, tool and usage fields. It excludes clocks, IDs and sibling ordering. The source files also retain the ordered model request hashes. Parent and child spans sometimes share a start time, so sorting a flat list by start time first gave a spurious difference. The tree is canonicalized by parent edges and field values. This is a comparison of a defined observation surface. It does not imply identical full traces.

Use `uv run twins.py --all` and `uv run twins.py --extension`. To check the actual normalized request bodies, first rebuild the original cards following the README in the [original evidence kit](https://axcxz1.github.io/soloforge-release-gate/live-review.zip). Supply `--source-directory ../cards` if the cards are inside the kit root. Without that flag the replay uses digests in place of public code and checks that the variants agree with one another.

With the original cards, all six variants matched each case's recorded request hashes. There are 462 comparisons in the paired set and 420 in the extension. They are deterministic replays, not additional live requests. The selected AI graph is identical for the three placements in all 32 paired cases. In 13 of those, the stored ticket differs. For the separate 30, the corresponding numbers are 30 and 10.

A failed `output.process` containing a successful `output.body` localizes a rejection after the function returned. It does not establish a bad write. The broken placement and the repaired late placement both show that sequence in the exact same 13 paired reviews. The early validation control shows the body itself failing instead. Remove the commit markers and even the two extra spans cannot distinguish the broken and repaired versions. That is why the full experiment has a post-commit marker and independent SQL readback.

## 2. When zero rows changed

`survive.py` replays either the original early-key workflow or the late-only fix. In the child it redirects the life of a temporary directory to a new empty directory owned by the parent. It intercepts the call to the observer immediately after the selected transaction commits and its connection closes. The process exits there. No read of an expected ticket is performed by that observer. It is a deliberate interruption in an isolated experiment. There is no claim about how often this happens in a deployed product.

The parent resubmits the independently recorded final approval against that **same physical file** and same job ID. It does not send a new model request. The earlier branch can be cut before any final approval, so the saved approval is supplied independently of the interrupted child. On a hold there is no new insert. `second_attempt.py` records whether the insert was ignored, then opens the file with a separate read-only connection and compares the actual ticket with the expected decision and the receipt.

| Local comparison | Cases | What a second insert says |
| --- | ---: | --- |
| Correct ticket already present | 45 | Ignored |
| Rejected ticket occupies the key | 9 | Ignored |
| No ticket, hold | 6 | Skipped |
| Rejected ticket, hold | 4 | Skipped |

There were 58 exits after commit and 6 normal exits with no write. The 54 approved resubmissions all changed zero rows. A system that always called this success would miss 9 wrong tickets. A system that always escalated would flag 45 correct ones. Reading the current row and checking the final decision distinguished them in this single-owner setup. Reading the receipt without the final decision did not. A receipt for the wrong candidate still agrees with the wrong row.

After the first direct retry, four local callers per file attempt to reconcile the same decision. All tickets in this particular comparison were still pending. Under a SQLite write transaction the checker verifies the current state and the matching receipt, and moves a rejected pending ticket to a history table before inserting an authorized replacement or recording a hold. The other callers see the resulting state. All 256 attempts caused 13 effective repairs and kept 13 prior rows in history.

This deliberately narrow repair assumes an authoritative, immutable decision, an explicitly rejected prior value, exclusive ownership and a local claim table consulted under the same lock. It does not choose between two valid revisions, overwrite a claimed ticket, establish an order between unrelated reviewers or undo an external side effect. The controls in `control_queue.py` test those cases independently. A system with several authoritative writers needs its own version and claim semantics.

## 3. What reached Sentry

The SQL comparison uses the SDK in the **parent** after the child terminates. It emits a single custom `handoff.recover` observation per file, with `gate.mode = replay` and `gate.scenario = restart`. Interrupted child traces were not reconstructed. No synthetic chat calls were uploaded. The SDK observer contributes diagnostics. It does not authorize or repair a write.

One HTTP request for review 62017, in the late-write arm, returned a connection error. I kept it unconfirmed and did not send it again. The local projection has all 64 cases. The complete Explore snapshot at the time of capture has the other 63, including all 18 records for the nine corrected answers and all 13 mismatches. The absent case was a correct ticket locally. I cannot determine the final fate of the transport from that single read. The kit preserves the partial earlier query and the separate query for that sequence.

Check `restart/tables/nine.json` and `restart/tables/disagreements.json`. The nine-recovery comparison filters only for those nine IDs, grouped by prior policy, retry effect and current ticket. Both arms say ignored. The mismatch table uses `check.delivery` in `wrong_patch` or `ticket_on_hold` and groups by retry effect, actual state and post-check state. These select different subsets. The complete local counts and the 63 visible cloud readbacks remain separate throughout.

## Applicability

A local SELECT was enough to see the conflict here. The trace answered a different question. It located the relationship between the rejected operation and a successful proposal that could already have committed, and connected that path to a family of failures. A row count, final answer, receipt or span status on its own did not answer both questions.
