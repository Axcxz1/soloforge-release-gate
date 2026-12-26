# SoloForge · One green chat, two patches

A Python coding agent repeated a request because an unrelated timer test failed. Its first patch rejected an invalid batch size. The retry silently accepted it.

[**Follow the Sentry trace**](https://axcxz1.github.io/soloforge-release-gate/retry.html) · [Run the two functions in your browser](https://axcxz1.github.io/soloforge-release-gate/retry.html#run) · [Watch the silent 1:42 walkthrough](https://axcxz1.github.io/soloforge-release-gate/retry.html#watch)

## Two minutes to reproduce

From a checkout, run the [two original Python fragments](try/two_patches.py) in a standard Python 3.11+ environment. The references to input and output tokens come from the recorded model run. This command makes no inference and no network request.

```sh
python try/two_patches.py
python examples/receipts/compare.py
python examples/receipts/test_audit.py
```

For `list(batched("x", 0, strict=True))` the first patch raises `ValueError` and the retry returns `[]`. On Python 3.13+ the first answer agrees with `itertools.batched`. The other checks are a separate set of HTTP fixtures that exercise four Sentry integrations. See [scope and caveats](examples/receipts/README.md).

## The evidence

- The [source and receipt archive](port.zip) contains the agent, tests, redacted traces, intervention code, caller controls and pinned library snapshots. Extract the ZIP and run `python verify_all.py` in the `port` folder. This command reconstructs the edits without executing generated functions. To run the selected cases use `python audit/appeal.py --here`. Read the included README first.
- [A small CI example](examples/receipts/usage_audit.py) compares numeric receipts and chat usage. [Controlled reproduction and local SDK diff](examples/receipts/upstream/REPORT.md) shows how a prior attempt could be surfaced separately. This proposal has not been submitted upstream. The [checker ZIP](canary.zip) includes the four-integration fixture suite.
- [The actual SDK observer](examples/attempt_meter.py) records usage at each model return. The checker's measurements and SDK-native fields stay separate.
- The lab used an open-weight model, Pydantic AI 2.84.0 and sentry-sdk 3.1.0. Message capture was off for package work. No vendor charge or release to users is claimed. Archived experiments on this site used different protocols and themes.

## How to read the numbers

One successful 53.30-second chat contained two model responses and one software check. The native chat field contained the answering 1,275 tokens. Another 1,198 were recorded on the earlier attempt. The extra call was the second one. Its 841 cached input tokens were already included.

The entire run used 4,142 tokens. A separate run checking the parent first used 2,861 and also held the release. The first model answers differed by six tokens. To isolate the decision, I ran the two policies on the same recorded first patch and worker receipts.

The hidden regression was found in a post-run comparison. Neither answer shipped. A controlled comparison with a separate timer repair would have cleared both under the earlier checks. A grid crossing size and strict mode rejected only the retry across the 11 distinct batching proposal texts tested. They are deliberately related diagnostics. They cannot estimate the frequency of this problem in the wild. Both focal type stubs also retained a tuple-length issue.

## Pinned before each editing study

[16 initial runs](proof/port-study.txt) · [8 built-in response retries](proof/green-study.txt) · [4 binding checks](proof/repair-study.txt) · [4 preservation checks](proof/preserve-study.txt)

The latter studies are follow-ups on prior observations. Captures, outcomes and limitations remain separate. [Earlier experiments](examples/README.md) include a distinct new-step retry case that left a reply in the next request.

## Credits

This is independent experimentation on [more-itertools](https://github.com/more-itertools/more-itertools), using the parents and tests of historical changes. Selected library files preserve the authors’ [MIT notice](try/more-itertools-LICENSE.txt). The opt-in browser runtime uses unmodified [Pyodide](https://pyodide.org/) 0.29.5 files with CPython 3.13.2. [Source and notices](try/NOTICE.txt). The proposed SDK diff includes [Sentry's license](examples/receipts/upstream/SENTRY-LICENSE).

An [earlier release project](https://github.com/Axcxz1/soloforge-dark-factory-v61) inspired the work. Codex assisted with the implementation and documentation. Gemini independently reviewed design and evidence.

