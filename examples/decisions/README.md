# Checking the checker

[Interactive example](https://axcxz1.github.io/soloforge-release-gate/digit.html) · [Download the full runnable kit](https://axcxz1.github.io/soloforge-release-gate/verdict.zip) · [What was frozen when](history.md)

Two examples here work with standard Python 3.11+. From this folder run `python test_handoff.py` and `python test_gate.py`.

- [check_handoff.py](check_handoff.py) links one returned string to the corresponding tool result in the next chat-completions request. Capture what the tool actually returned before serialization. Compare its UTF-8 bytes locally in the request hook. Only the sizes, counts and flags go on the span. The protocol can have tools with non-string content. Those need separate handling. A missing observation never retries the call.
- [test_handoff.py](test_handoff.py) includes two different results of the same size, missing calls and duplicates. A match means the bytes were sent, with no implication that the model used them correctly.
- [evidence_gate.py](evidence_gate.py) is a small example of binding checks to proposed edits. Test a tie, no eligible edit and a positive control with [test_gate.py](test_gate.py). The functions called by the gate must use immutable inputs and must not depend on display labels.

The next two files are research records. They show context and depend on the full project. To run a self-contained version, use `uv run --no-project replay_agent.py` inside the extracted kit instead.

- [observations.py](observations.py#L81-L93) is the captured agent driver from `correction/lab/session.py`. The output validator starts a Sentry span, evaluates an edit, and attaches the results. The driver relies on a separate instrumented local harness. Blank test fields mean the proposed edit never ran.
- [permissions.patch](permissions.patch) is the exact one-lookup change applied to that harness. It concerns the pinned library and an already reviewed call. It does not make running arbitrary edits safe.

## Where to check a claim

| Question | Public Sentry capture | Inside the evidence kit |
| --- | --- | --- |
| Which checks were short? | [All groups](../../proof/line-time.jpg) · [Timing only](../../proof/fast-only.jpg) | `helper/tables` |
| Which trials did I review? | [Nine results](../../proof/investigate.jpg) | `decision/measured.json` |
| Which rule helped? | [Four policies](../../proof/policy-matrix.jpg) | `decision/lab/rule.py` and `check_policy.py` |
| What did the live tool do? | [Native timeline](../../proof/tool-activity.jpg) · [Waterfall](../../proof/tool-waterfall.jpg) | `correction/live` |
| What survived serialization? | [Separate SDK replay](../../proof/handoff-bytes.jpg) | `handoff` and `replay_agent.py` |

The live calls took place on a local model server. The Python SDK recorded spans locally and a filtered transport sent numerical observations to Sentry. The screenshots are crops of Sentry. The demo’s timing chart uses the corresponding local projections. The kit recomputes 1,198 cells across 46 archived tables, including replays. It cannot independently authenticate a hosted service.
