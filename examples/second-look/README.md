# Decide which edit to inspect

Run `python second_look.py` on Python 3.11 or newer. No dependencies, account or inference. Pair 2 fixes a red test and breaks a green one. The total number of failures stays the same. Pair 5 loses a test result, so it needs investigation before you can trust the comparison.

This is a small extraction of the check used in the [paired experiment](https://axcxz1.github.io/soloforge-release-gate/audit.html#field). The exact research implementation lives in `lab/gate.py` in [the evidence kit](https://axcxz1.github.io/soloforge-release-gate/reviews.zip). The reusable version accepts additional checks and explicitly distinguishes a missing result from a failure. It keeps the names in memory for the human or local agent reviewing the change. Only counts, flags and an enumerated reason go to the telemetry fields.

## Try it on your own agent

1. Pick the test files that describe existing behavior. Run **the same files** on the same worker setup, once on the untouched code and once after staging the edit. Compare outcomes by stable node ID. Leave new acceptance tests aside for the final assessment.
2. Save one or more pairs following [examples.json](examples.json). Use `passed`, `failed`, `error` or `skipped`. Set `complete` to false for an interrupted worker or a change in the test definitions, collection rules or environment.
3. Run `python second_look.py your-data.json` or call `classify` from an existing check. Run `python test_second_look.py` to inspect twelve small controls.

Inside a traced agent with an already configured Sentry Python SDK 3.1 installation, wrap the staging check. `run_existing_checks`, `prior` and `edit` below stand for your own CI integration and inputs.

```python
import sentry_sdk
from second_look import classify

with sentry_sdk.start_span(
    name="Check candidate against prior passes",
    attributes={"sentry.op": "repair.assess", "gate.pair": 17},
) as span:
    current = run_existing_checks(edit)
    result = classify(prior, current.events,
                      examples_ok=current.examples_ok,
                      staged=current.staged,
                      complete=current.complete)
    span.set_attributes(result.fields(index=1))
```

In Explore select spans and look for first proposals with passing examples that lose prior checks.

```text
span.op:repair.assess repair.reason:prior tags[repair.index,number]:1
```

Group by your own anonymous run key in a bounded time window. Open a sample. Inspect the actual changed contract locally, including whether the requested behavior intentionally retires the old test. Keep the original draft and require independent acceptance checks. The flag does not choose a winner and does not deploy anything.

If you also want to find the model requests inside an otherwise green chat, use the [separate request counter](https://github.com/Axcxz1/soloforge-release-gate/tree/main/examples/retry-count). Either check can run by itself.

## Limits

This helper does not configure Sentry, change sampling, compare source revisions or disable any telemetry already enabled in your project. Its field dictionary contains no test names, source code or local variable contents. Review the rest of your own integration separately. Tests that never ran cannot protect you, a changed old check can be legitimate, and a previously broken test can conceal a new problem.

