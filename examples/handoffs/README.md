# Eight wrong handoffs. Zero on the rerun. Eight in the replay.

[Try all eight cases](https://axcxz1.github.io/soloforge-release-gate/) · [Get the complete lab](https://axcxz1.github.io/soloforge-release-gate/handoffs.zip) · [See the two different outcomes behind one alert](https://axcxz1.github.io/soloforge-release-gate/complete.html)

A reviewer picks an anonymous patch. A worker owns the first ticket it collects. Correcting the queue does not update that receipt. We compared publishing the first proposal and correcting it at closure with waiting for the review to succeed. Each review fed both policies. Nothing was sent to an upstream project.

## Reproduce the result

Extract `handoffs.zip` and enter `handoffs`. Keep the smaller `direct-check.zip` inside it intact. Python 3.11+ and the standard library are enough for these commands.

```sh
python verify.py
python replay_policies.py
```

- `verify.py` counts from the Sentry tables, checks individual poll IDs against SDK timestamps and a separate worker journal, then checks the first receipts. Expect 253 − 153 = 100 and 164 − 164 = 0. Use `python verify.py --json` for details.
- `replay_policies.py` starts fresh local SQLite workers with the stored proposal sequences. It reads the original, digest-checked study archive. No credentials, network or live model are needed. The `tally` object should match [schedules.json](schedules.json). Each combination has a fixed order. The replays add no independent issues to the original sample.
- `python cloud.py` uses the five raw Explore tables needed for the counts without opening the SDK records, SQLite results or final outcome table. Its calculation relies on a protocol that `verify.py` checks against the archived events.
- `python inspect_interval.py direct-check.zip --full` reconstructs the detailed intervals and the original replay records. See [intervals.json](intervals.json). Times ending in `_ms` are milliseconds. A sequence number is a study label. No Sentry account, private project URL or real trace ID is required.

## Reading the Sentry exports

These are the visible table cells from Sentry Explore, captured on December 28, 2026 UTC. We kept the header, number formatting, public experiment filters and capture time. Each empty first cell is the UI's action column. Files omit the project address. The links below show the aggregate tables as rendered in Sentry. The plots on the website are local reconstructions.

| File | Scope | Group by | Values |
|---|---|---|---|
| [calls-original](cloud/calls-original.json) | `gen_ai.chat` for the original local reviewer | `check.sequence` | count and total tokens |
| [by-review](cloud/by-review.json) | `pickup.take` for the selected 16 reviews | `check.sequence` | count, minimum, maximum and sum of `check.poll` |
| [key-by-review](cloud/key-by-review.json) | same, with `check.key > 0` | `check.sequence` | count and sum of `check.poll` |
| [all-takes](cloud/all-takes.json) · [capture](https://axcxz1.github.io/soloforge-release-gate/proof/polls-all-takes.jpg) | all reads on this subset | `gate.scenario` | count |
| [first-seen](cloud/first-seen.json) · [capture](https://axcxz1.github.io/soloforge-release-gate/proof/polls-first-seen.jpg) | first markers on this subset | `gate.scenario` | count and sum of `check.poll` |
| [receipts](cloud/receipts.json) · [capture](https://axcxz1.github.io/soloforge-release-gate/proof/polls-receipts.jpg) | `pickup.read` at closure | `gate.scenario` | count and mismatch totals for both policies |

The first five tables do not use a correctness label. The last one is an application result checked against the independent records. An Explore chart may show only the top groups. The reader uses every row in the results table.

**Select by call count.** Of 20 original Qwen reviews, eight made three chat calls. The other ten nonempty first choices were eligible and two reviews abstained. Pair the eight original sequence numbers with their direct-check reruns by adding 100,000. The original experiment is `window-native` and the repeat is `window-direct`. In each pair the first two normalized requests, first nomination and final decision matched.

**Read the marker.** The worker checks every lane in one transaction. The `key` lane preserves the first proposed ID. It is a separate diagnostic lane, independent of whether the corrected or waiting path ultimately delivers a patch. The first positive `check.key` appears exactly once in each of these 16 reviews. The one-based `check.poll` on that row marks the first read that saw the candidate. The final read always runs at closure, even on a hold. See the [writer and reader](https://github.com/Axcxz1/soloforge-release-gate/blob/main/examples/direct-check/recording/pickup_db.py#L16-L56).

**Count the polls.** In these recordings, if there were N reads and the marker appeared on read K, the reads inside the gap were K through N−1. Include the first read and exclude the terminal drain. The number is N−K, including when K equals N. Subtracting the sums works because each run has exactly one marker.

For Seaborn #3069 the original marker was at read 15 of 26. Reads 15–25 give 11 polls, only the first of which delivered the wrong ID. In the rerun the first marker was on the last read, 16 of 16. The mark still shows the original candidate even if the corrected queue now has the other ID.

**Check the assumption.** A scheduled read between the final decision and closure could make this shortcut wrong in another run. Here we checked that each one-based sequence was complete and that the exact poll IDs matched across all four definitions.

1. Sentry SDK `pickup.take` spans fully inside the end of the first `pickup.stage` and the start of `pickup.decide`.
2. Any such span touching a wider range from the start of the first stage through the end of the decision.
3. Complete polling operations strictly between the two producer records on the worker's monotonic clock.
4. Poll operations touching those monotonic boundaries.

The SDK gap is an observable interval. Each database commit happens inside its enclosing span. The two clocks have different origins and precision, so we compare IDs without subtracting one clock from the other. The median gap was 24.86 s and 10.1 ms in the SDK, and 24.867 s and 16 ms in the monotonic records.

## What the experiment establishes

The eight third chats took 197.89 of the 199.34 seconds across the original eight gaps. Their polls totalled 100. The maximum gap in the repeat was 44.154 ms. No scheduled poll landed in those eight gaps. A clean run under one schedule cannot rule out an unsafe order.

| Recorded proposals | First read | Wrong early | Wrong after approval |
|---|---|---:|---:|
| Original including retry | After first write | 8/8 | 0/8 |
| Original including retry | Only at closure | 0/8 | 0/8 |
| Direct validation | After first write | 8/8 | 0/8 |
| Direct validation | Only at closure | 0/8 | 0/8 |

The ten eligible first choices gave zero wrong deliveries in each control. Two immediate holds had no write to replay. The 72 process executions use 18 recorded problems. They test ordering. They cannot give a real-world failure rate or guarantee behavior for multiple readers sharing a queue. The 100 polls include later checks after each worker had received a patch. There were eight wrong first receipts.

The [original plan](https://github.com/Axcxz1/soloforge-release-gate/commit/b21beb21400bbb2eaaee0a133f06ef2055f8260e) and [follow-up plan](https://github.com/Axcxz1/soloforge-release-gate/commit/de1a4880ce5d5fb6ffad4d56a1d467da06207f0c) preceded their own runs. The poll arithmetic and the additional two-by-two replay above are subsequent analyses of those same records. Five of the eight cases were already known risks. The rerun saved tokens with two known choices and binary archived reports. It kept all seven approvals previously recovered by retries. It did not reduce median total review time.

[Trace a small two-process example](https://github.com/Axcxz1/soloforge-release-gate/tree/main/examples/direct-check#trace-one-decision-yourself) · [Cross-check the first receipts](https://github.com/Axcxz1/soloforge-release-gate/tree/main/examples/complete/explore)

This is a teaching lab built on SoloForge. Codex assisted with engineering, tests and prose. Gemini helped with editing and independent review.
