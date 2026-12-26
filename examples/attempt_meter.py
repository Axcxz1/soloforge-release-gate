"""Opt-in Pydantic AI model accounting for Sentry. Post-study edition.

Only measures usage exposed by the configured model. It never reads text for
classification, changes a return value, or mutates native gen_ai fields. Put
the wrapper immediately around each concrete model. Use one layer per request.
Sentry's own input and output settings remain independent from this component.
"""
from __future__ import annotations
import sys
from contextlib import asynccontextmanager,contextmanager
from threading import RLock

import sentry_sdk
from pydantic_ai.models.wrapper import WrapperModel

_lock = RLock()


def _valid(value):
    return type(value) is int and value >= 0


def _capture(response_usage):
    if response_usage is None or getattr(response_usage, "unmeasured_requests", 0):
        return {}
    i = getattr(response_usage, "input_tokens", None)
    o = getattr(response_usage, "output_tokens", None)
    if not (_valid(i) and _valid(o)) or i + o == 0:
        return {}
    usage = {"meter.input": i, "meter.output": o, "meter.total": i + o}
    cached = getattr(response_usage, "cache_read_tokens", None)
    if _valid(cached):
        usage["meter.cached"] = cached
    return usage


def _add(parent, increments):
    # No provider work or awaiting under the lock. Read at completion, so
    # interleaved calls do not overwrite one another with earlier snapshots.
    with _lock:
        old = parent.get_attributes()
        values = {name: (old[name] if _valid(old.get(name)) else 0) + n
                  for name, n in increments.items()}
        parent.set_attributes(values)
        return values


@contextmanager
def _measure(transport):
    # Sibling tasks can inherit one mutable Sentry scope. Fork it for this
    # attempt so the child span cannot become the next task's parent.
    with sentry_sdk.new_scope():
        with _record(transport) as fields:
            yield fields


@contextmanager
def _record(transport):
    chat = scope = attempt = None
    counts = {}
    try:
        current = sentry_sdk.get_current_span()
        if current is not None:
            direct = current.get_attributes().get("sentry.op") == "gen_ai.chat"
            if direct:
                chat = current
                counts["meter.number"] = _add(chat, {"meter.count": 1})["meter.count"]
            manager = sentry_sdk.start_span(
                name="One model attempt",
                attributes={"sentry.op": "model.attempt", "meter.transport": transport,
                            "meter.attached": int(direct), **counts})
            attempt = manager.__enter__()
            scope = manager
    except Exception:
        pass

    receipt = {}
    try:
        yield receipt
    finally:
        original = sys.exc_info()
        try:
            fields = _capture(receipt.get("usage"))
            state = receipt.get("state", "exception")
            if state == "returned" and not fields:
                state = "unknown"
            if attempt is not None:
                attempt.set_attributes({"meter.state": state, **fields})
            if chat is not None:
                _add(chat, {**fields, "meter.unknown": int(not fields), "meter.finished": 1})
        except Exception:
            pass
        finally:
            if scope is not None:
                try:
                    scope.__exit__(*original)
                except Exception:
                    pass


class MeasuredModel(WrapperModel):
    async def request(self, messages, model_settings, model_request_parameters):
        with _measure("buffered") as receipt:
            reply = await self.wrapped.request(messages, model_settings, model_request_parameters)
            receipt.update(state="returned", usage=reply.usage)
            return reply

    @asynccontextmanager
    async def request_stream(self, messages, model_settings, model_request_parameters, run_context=None):
        with _measure("stream") as receipt:
            async with self.wrapped.request_stream(
                messages, model_settings, model_request_parameters, run_context
            ) as stream:
                try:
                    yield stream
                finally:
                    try:
                        if not stream.cancelled and stream.get().state == "complete":
                            receipt.update(state="returned", usage=stream.usage)
                        else:
                            receipt["state"] = "partial"
                    except Exception:
                        receipt["state"] = "partial"


def annotate(span, hint=None):
    """Use as a before_send_span hook, preserving any other privacy filters."""
    try:
        d = span["attributes"]
        if d.get("sentry.op") != "gen_ai.chat" or not d.get("meter.count"):
            return span
        native = d.get("gen_ai.usage.total_tokens")
        n_in, n_out = d.get("gen_ai.usage.input_tokens"), d.get("gen_ai.usage.output_tokens")
        d["meter.native_present"] = int(_valid(native))
        observed = d.get("meter.total")
        if _valid(n_in) and _valid(n_out):
            comparable = n_in + n_out
            if native is not None and native != comparable:
                d["meter.result"] = "different_basis"
                return span
        elif n_in is not None or n_out is not None:
            d["meter.result"] = "incomplete_fields"
            return span
        elif _valid(native):
            comparable = native
        elif native is None:
            comparable = 0  # Absent contribution to the displayed sum, not a free response.
        else:
            d["meter.result"] = "uncomparable"
            return span

        incomplete = (d.get("meter.unknown", 0) or d.get("meter.finished") != d["meter.count"])
        if incomplete or not _valid(observed):
            d["meter.result"] = "incomplete"
            if _valid(observed) and observed > comparable:
                d["meter.minimum_delta"] = observed - comparable
                d["meter.result"] = "incomplete_with_gap"
            return span
        if native is None and (_valid(n_in) or _valid(n_out)):
            d["meter.result"] = "incomplete_fields"
            return span
        d["meter.delta"] = observed - comparable
        d["meter.result"] = ("omitted" if native is None else
                             "equal" if observed == comparable else
                             "partial" if observed > comparable else "excess")
    except Exception:
        pass
    return span
