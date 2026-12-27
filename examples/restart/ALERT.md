# When an alert survives the fix

A final output function succeeded inside a failed validation step. Did that mean the function had committed a rejected ticket?

[Original investigation](https://axcxz1.github.io/soloforge-release-gate/hold.html) · [Compare the code paths](https://axcxz1.github.io/soloforge-release-gate/restart.html#twins) · [Complete Sentry table](https://axcxz1.github.io/soloforge-release-gate/proof/hold-alert-all.jpg) · [Recorded projections](rule-check.json)

I use the nested failure as a reason to inspect a possible side effect. I use a marker after commit to locate the write. I only count a wrong ticket once I compare the approved ID to the actual row. A missing marker leaves the outcome unknown. See the [readback example](../hold/receipt.py) for a single-owner staging queue.

## Reproduce the test

Extract [restart-lab.zip](https://axcxz1.github.io/soloforge-release-gate/restart-lab.zip). Put [alert_check.py](alert_check.py) beside the extracted `restart-lab` folder and run

```sh
uv run alert_check.py
```

The script installs pinned dependencies, disables outbound connections and uses the recorded responses in a mock HTTP transport. By default it replaces the source text with digests. For the normalized live-request comparison, follow the [main kit](https://axcxz1.github.io/soloforge-release-gate/live-review.zip) to rebuild the original public inputs and add `--source-directory cards`. Each execution makes fresh SQLite files.

## What was captured

The original workload consisted of 32 live reviews. For this separate experiment the SDK captured 64 fresh executions, each with a new propagation context. I alternated which version ran first. The model replies were the same. Each run matched the normalized request hashes from the live application when using the original inputs. I tested a candidate alert offline. No notification rule was installed. Only the resulting 64 comparisons were sent to Sentry under a dedicated replay tag. Replayed chats were excluded.

Each `raw_sha256` is the digest of an independent SDK capture. Each `graph` is the digest of its reduced tree. The trees include names, operation types, status, parent relationships and retained model, tool and usage fields. They exclude clocks, random IDs and sibling order. The reduced reproduction omits the commit markers of the original workflow to isolate two custom output spans. Digests are consistency checks. They cannot establish independent measurement by themselves. Run the script to collect new trees.

- `check.rule` is computed solely from the nested status pattern, without consulting the queue.
- `check.delivery` compares the approved patch to the row independently read by a second database connection, without consulting the rule.
- `check.policy` identifies whether the insert ran before validation or after approval.

In Sentry Explore use

```text
gate.scenario:rule-check gate.mode:replay span.op:handoff.alert_test
```

Group by `check.policy`, `check.rule` and `check.delivery`. Count the spans. Add `check.rule:flag` for the [two flagged groups](https://axcxz1.github.io/soloforge-release-gate/proof/hold-alert-flagged.jpg).

With early insertion all 13 flags corresponded to wrong tickets. With late insertion the same 13 flags corresponded to correct outcomes. In both versions all 19 unflagged reviews matched their queue. The [single Astropy review](https://axcxz1.github.io/soloforge-release-gate/proof/hold-alert-astropy.jpg) shows how one identical warning led to opposite outcomes.

The interrupted-worker study is separate. Its 63 visible readbacks and one unconfirmed transmission are not counted here.
