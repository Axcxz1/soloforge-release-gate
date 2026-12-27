"""Add rejected response receipts to the original Sentry chat in Pydantic AI.

Tested with sentry-sdk 3.1.0 and pydantic-ai-slim 2.84.0. No request or
response text, endpoint matching, transport wrapper or SDK modification.
"""
import sentry_sdk
from pydantic_ai.capabilities import AbstractCapability, CapabilityOrdering


def receipt_fields(response, step):
    attempts = response.failed_attempts or ()
    rejected = [a for a in attempts if a.outcome == "rejected"]
    prior_in = prior_out = unknown = 0
    for item in rejected:
        i = getattr(item.usage, "input_tokens", None)
        o = getattr(item.usage, "output_tokens", None)
        if type(i) is int and type(o) is int and min(i, o) >= 0 and i + o:
            prior_in += i
            prior_out += o
        else:
            unknown += 1
    return {
        "recheck.step": step,
        "recheck.attempts": len(attempts),
        "recheck.rejected": len(rejected),
        "recheck.input_units": prior_in,
        "recheck.output_units": prior_out,
        "recheck.earlier": prior_in + prior_out,
        "recheck.unknown": unknown,
    }


class RejectedAnswers(AbstractCapability):
    def get_ordering(self):
        # Sentry registers its own wrapper when the agent is built.
        # Run inside it, while the answering chat is still current.
        return CapabilityOrdering(position="innermost")

    async def wrap_model_request(self, ctx, *, request_context, handler):
        response = await handler(request_context)
        try:
            span = sentry_sdk.get_current_span()
            if span is not None:
                attrs = span.get_attributes()
                if (attrs.get("sentry.op") == "gen_ai.chat"
                        and attrs.get("sentry.origin") == "auto.ai.pydantic_ai"):
                    span.set_attributes(receipt_fields(response, ctx.run_step))
        except Exception:
            # A telemetry problem must not reissue a successful model request.
            # Missing attributes are unavailable evidence, never a clean bill.
            pass
        return response

