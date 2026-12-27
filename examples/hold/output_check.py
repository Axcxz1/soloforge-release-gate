"""Observe a Pydantic AI output function without changing validation or retries.

Use OutputSteps() as a capability and @body on a named output function.
No prompt, argument, answer, error text, call ID or provider setting is recorded here.
The rest of your SDK configuration still applies. Filter other fields separately.
"""
from contextlib import contextmanager, suppress
from functools import wraps
from inspect import iscoroutinefunction
import sys

import sentry_sdk
from pydantic_ai.capabilities import AbstractCapability


@contextmanager
def measure(op, name, **counts):
    handle = None
    entered = False
    try:
        handle = sentry_sdk.start_span(name=name, attributes={"sentry.op": op})
        span = handle.__enter__()
        entered = True
    except Exception:
        span = None
    error = (None, None, None)
    try:
        yield
    except BaseException:
        error = sys.exc_info()
        raise
    finally:
        if entered:
            with suppress(Exception):
                span.set_attributes({"out." + k: int(v) for k, v in counts.items()})
                span.set_attributes({"out.finished": int(error[0] is None)})
            with suppress(Exception):
                handle.__exit__(*error)


class OutputSteps(AbstractCapability):
    """Count output processing, including later validators, separately from execution."""

    async def wrap_output_process(self, ctx, *, output_context, output, handler):
        if (not output_context.has_function or output_context.tool_call is None
                or getattr(ctx, "partial_output", False)):
            return await handler(output)
        with measure("output.process", "Process final proposal", step=ctx.run_step):
            return await handler(output)


def body(fn):
    """Place this next to the actual callable. A returned value can still lose or be rejected."""
    if iscoroutinefunction(fn):
        @wraps(fn)
        async def invoke(*args, **kwargs):
            with measure("output.body", "Run output function"):
                return await fn(*args, **kwargs)
    else:
        @wraps(fn)
        def invoke(*args, **kwargs):
            with measure("output.body", "Run output function"):
                return fn(*args, **kwargs)
    return invoke
