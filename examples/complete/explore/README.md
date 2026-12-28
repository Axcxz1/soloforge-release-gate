# What would the Sentry data tell me without a verdict?

Run `python infer.py` with Python 3.11+. It needs only the six JSON files beside it. No model, SDK, patch code, answer flags or database required. This is a secondary analysis made after the original trial. The cases were known. The separate check prevents the program from inspecting the final scoring fields.

[See the two opening rows in Explore](https://axcxz1.github.io/soloforge-release-gate/proof/complete-pair.jpg). In order, the numeric columns are the approved patch, the first receipt on the early path and the first receipt on the delayed path. Seaborn shows 2 / 1 / 2 and SymPy shows 2 / 2 / 2. Each candidate ID is local to one review. We inspected counts in separate queries before reading a sum as an ID.

## Explore queries

Group each query below by the numeric field `check.sequence`. Add the same aggregation as the exported header. Run once with `gate.scenario:window-native` and once with `gate.scenario:window-cli`. All tables cover the same experiment. The saved files contain the actual cells from Sentry, without private URLs.

| File | Additional filter | Columns after session number |
| --- | --- | --- |
| order | `span.op:pickup.decide` | count of spans, sum of `check.choice` |
| repair | `span.op:pickup.take check.repair:>0` | count of spans, sum of `check.repair` and `check.poll` |
| late | `span.op:pickup.take check.late:>0` | count of spans, sum of `check.late` and `check.poll` |

An explicit approval value of zero means no ticket was authorized. Zero in an individual poll means no new receipt at that poll. It cannot establish an empty inbox. We accept exactly one positive receipt per policy, or report unknown. Missing approvals also stay unknown. If all records of a job vanish it cannot be discovered from these exports alone. The frozen roster supplies the denominator externally.

| Policy | Confirmed different | Confirmed equal | Unknown |
| --- | ---: | ---: | ---: |
| Early, then correct | 8 | 23 | 4 |
| Wait for approval | 0 | 30 | 5 |

The independent receipt files confirmed all nine unknowns were empty. They include a review that ended with no authorization but had already dispatched a patch on the early path. No inference is made from an absent span alone. No claim of vendor exclusivity follows. Another complete set of distributed receipts could support this join.
