"""Reconcile a completed, sequential Pydantic AI run in Sentry Python SDK 3.1.

Call in your own surrounding trace. Only new response metadata is used.
The counter is a lead. Framework receipts distinguish a rejected response
from a second, different request. Missing receipts remain unknown.
"""


def summarize(result):
    from pydantic_ai.messages import ModelResponse

    responses = (m for m in result.new_messages() if isinstance(m, ModelResponse))
    for step, response in enumerate(responses, 1):
        count = 0
        unmeasured = 0
        known = 0
        attempts = getattr(response, "failed_attempts", None) or ()
        for attempt in attempts:
            if getattr(attempt, "outcome", None) != "rejected":
                continue
            count += 1
            u = getattr(attempt, "usage", None)
            a = getattr(u, "input_tokens", None)
            b = getattr(u, "output_tokens", None)
            if type(a) is int and type(b) is int and min(a, b) >= 0 and a + b > 0:
                known += a + b
            else:
                unmeasured += 1
        yield {
            "locate.step": step,
            "receipt.attempts": len(attempts),
            "receipt.rejected": count,
            "receipt.known_tokens": known,
            "receipt.unknown": unmeasured,
        }


def record(result):
    """Send short bookkeeping spans through your existing SDK configuration."""
    import sentry_sdk
    rows = list(summarize(result))
    for fields in rows:
        with sentry_sdk.start_span(
            name="Read step receipt",
            attributes={"sentry.op": "review.receipt", **fields},
        ):
            pass
    return rows

