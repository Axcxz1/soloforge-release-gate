"""A content-free Sentry review signal for Python SDK 3.1.

Use as before_send_span, before normal redaction. Emits two integer attributes
on gen_ai.chat. It never reads prompts, responses or tokens. No field says
a retry was wasteful. A count above one is a reason to look.
"""
from collections import OrderedDict
from threading import Lock
from urllib.parse import urlsplit


class SuccessfulPosts:
    def __init__(self, paths=("/chat/completions", "/responses", "/messages"),
                 transparent=("model.attempt",), capacity=8192):
        self.paths = tuple(paths)
        self.transparent = frozenset(transparent)
        self.capacity = max(int(capacity), 1)
        self.pending = OrderedDict()
        self.lock = Lock()

    def __call__(self, span, hint=None):
        try:
            data = span["attributes"]
            op = data.get("sentry.op")
            trace, sid = span["trace_id"], span["span_id"]
            if not trace or not sid:
                return span
            count = 0
            if op == "http.client":
                if data.get("http.request.method") != "POST":
                    return span
                url = data.get("url.full") or span.get("name", "").removeprefix("POST ")
                if not urlsplit(url).path.rstrip("/").endswith(self.paths):
                    return span
                code = data.get("http.response.status_code")
                count = int(type(code) is int and 200 <= code < 300)
            elif op != "gen_ai.chat" and op not in self.transparent:
                return span
            with self.lock:
                done, total = self.pending.pop((trace, sid), (0, 0))
                done += count
                total += int(op == "http.client")
                if op == "gen_ai.chat":
                    data["retry.returned"] = done
                    data["retry.posts"] = total
                elif total and span.get("parent_span_id"):
                    parent = (trace, span["parent_span_id"])
                    a, b = self.pending.pop(parent, (0, 0))
                    self.pending[parent] = (a + done, b + total)
                    if len(self.pending) > self.capacity:
                        self.pending.popitem(last=False)
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        return span

