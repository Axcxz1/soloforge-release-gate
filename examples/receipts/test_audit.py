"""Local checks for uncertain measurements, mixed inputs and silent cancellation."""
import asyncio
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj

home = Path(__file__).resolve().parent
sys.path.insert(0, str(home))
from usage_audit import Window
from compare import compare


def span(total=None, i=None, o=None):
    d = {"sentry.op": "gen_ai.chat"}
    for name, x in zip(("input", "output", "total"), (i, o, total)):
        if x is not None:
            d["gen_ai.usage." + name + "_tokens"] = x
    return {"attributes": {k: {"value": v} for k, v in d.items()}}


class Check(unittest.TestCase):
    def test_complete(self):
        w = Window()
        w.chat(span(9, 8, 1))
        w.usage(Obj(input_tokens=8, output_tokens=1, cache_read_tokens=6))
        self.assertEqual(w.verdict()["result"], "equal")
        self.assertEqual(w.verdict()["provider_sum"], 9)

    def test_combined(self):
        w = Window()
        w.usage({"prompt_tokens": 11, "completion_tokens": 3})
        w.usage({"total_tokens": 22})
        w.chat(span(22))
        self.assertEqual((w.verdict()["responses"], w.verdict()["chats"]), (2, 1))
        self.assertEqual(w.verdict()["delta"], 14)

    def test_duplicate(self):
        w = Window()
        w.usage({"total_tokens": 22})
        w.chat(span(22))
        w.chat(span(22))
        self.assertEqual(w.verdict()["result"], "over")
        self.assertEqual(w.verdict()["delta"], -22)

    def test_insufficient(self):
        for v in (None, {}, {"total_tokens": 0}, {"total_tokens": -1}, {"total_tokens": True},
                  {"input_tokens": 5}, {"total_tokens": 5, "input_tokens": 2, "output_tokens": 4}):
            w = Window()
            w.chat(span(4))
            w.usage(v)
            self.assertFalse(w.verdict()["alarm"])
            self.assertEqual(w.verdict()["result"], "unknown")

    def test_bad_native(self):
        for s in (span(-1), span(True), span(None, 4), span(10, 4, 5)):
            w = Window()
            w.usage({"total_tokens": 10})
            w.chat(s)
            self.assertEqual(w.verdict()["result"], "unknown")

    def test_missing(self):
        w = Window()
        self.assertEqual(w.verdict()["result"], "no_receipt")
        w.usage({"total_tokens": 14})
        w.chat({"sentry.op": "http.client"})
        self.assertEqual(w.verdict()["result"], "no_chat")
        w.chat(span())
        self.assertEqual(w.verdict()["result"], "short")
        self.assertEqual(w.verdict()["no_fields"], 1)
        w.partial()
        self.assertEqual(w.verdict()["result"], "unknown")

    def test_isolation(self):
        a, b = Window(), Window()
        a.usage({"total_tokens": 7})
        b.chat(span(7))
        self.assertEqual(a.verdict()["result"], "no_chat")
        self.assertEqual(b.verdict()["result"], "no_receipt")

    def test_cancellation(self):
        class Request:
            method = "POST"
            url = Obj(path="/v1/chat/completions")

        class Response:
            request = Request()
            status_code = 200
            headers = {"content-type": "application/json"}
            async def aread(self):
                raise asyncio.CancelledError()

        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(Window().buffered_chat(Response()))

    def test_sse_not_drained(self):
        class Response:
            request = Obj(method="POST", url=Obj(path="/v1/chat/completions"))
            status_code = 200
            headers = {"content-type": "text/event-stream"}
            async def aread(self):
                raise AssertionError("Should not be read")

        w = Window()
        asyncio.run(w.buffered_chat(Response()))
        self.assertEqual(w.verdict()["result"], "unknown")

    def test_fixture_mutations(self):
        for kind in ("lost", "duplicate", "different", "numeric", "effect"):
            report = json.loads((home / "fixtures.json").read_bytes())
            rows = report["rows"]
            if kind == "lost":
                rows.pop()
            elif kind == "duplicate":
                rows[1] = rows[0]
            elif kind == "different":
                rows[0]["chats"][0]["total"] += 1
            elif kind == "numeric":
                rows[-1]["provider"][0] = 0
            else:
                rows[-1]["changed"] = ["answer"]
            with self.assertRaises(ValueError):
                compare(report)


if __name__ == "__main__":
    unittest.main()

