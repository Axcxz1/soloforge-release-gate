"""The measurement must not affect the request or read its text."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from second_answer import receipt_fields,RejectedAnswers


class Fake:
    def __init__(self,op='gen_ai.chat',origin='auto.ai.pydantic_ai'):
        self.fields={'sentry.op':op,'sentry.origin':origin,'gen_ai.usage.total_tokens':10}
    def get_attributes(self):return self.fields
    def set_attributes(self,v):self.fields.update(v)


class NoText:
    failed_attempts=[NS(outcome="rejected",usage=NS(input_tokens=23,output_tokens=7))]
    @property
    def text(self):raise AssertionError('Do not read text')


class ReceiptTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(receipt_fields(NoText(),1),
            {"recheck.step":1,"recheck.attempts":1,"recheck.rejected":1,
             "recheck.earlier":30,"recheck.input_units":23,"recheck.output_units":7,"recheck.unknown":0})

    def test_unavailable(self):
        for u in (None,NS(input_tokens=0,output_tokens=0),NS(input_tokens=None,output_tokens=4),NS(input_tokens=-3,output_tokens=4)):
            fields=receipt_fields(NS(failed_attempts=[NS(outcome="rejected",usage=u)]),4)
            self.assertEqual((fields['recheck.unknown'],fields['recheck.earlier']),(1,0))

    def test_other_outcome(self):
        old=NS(outcome="error",usage=NS(input_tokens=33,output_tokens=17))
        fields=receipt_fields(NS(failed_attempts=[old]),1)
        self.assertEqual((fields['recheck.attempts'],fields['recheck.rejected'],fields['recheck.earlier']),(1,0,0))

    def test_many(self):
        fields=receipt_fields(NS(failed_attempts=NoText.failed_attempts*3),4)
        self.assertEqual((fields['recheck.rejected'],fields['recheck.earlier']),(3,90))

    def test_empty(self):
        for x in (None,[]):
            self.assertEqual(receipt_fields(NS(failed_attempts=x),1)['recheck.rejected'],0)

    def exercise(self,span,response):
        calls=[]
        async def main():
            q=object()
            async def h(req):
                calls.append(req)
                self.assertIs(req,q)
                return response
            with patch('second_answer.sentry_sdk.get_current_span',return_value=span):
                received=await RejectedAnswers().wrap_model_request(NS(run_step=2),request_context=q,handler=h)
                self.assertIs(received,response)
        asyncio.run(main())
        self.assertEqual(len(calls),1)

    def test_chat(self):
        span=Fake()
        self.exercise(span,NoText())
        self.assertEqual((span.fields['gen_ai.usage.total_tokens'],span.fields['recheck.earlier']),(10,30))

    def test_outside(self):
        for s in (None,Fake('http.client'),Fake(origin='manual')):
            self.exercise(s,NoText())
            if s:self.assertNotIn("recheck.step",s.fields)

    def test_unknown_response(self):
        z=Fake(); self.exercise(z,object())
        self.assertNotIn('recheck.rejected',z.fields)

    def test_bad_telemetry(self):
        def broken(x):raise RuntimeError('synthetic exporter error')
        z=Fake();z.set_attributes=broken
        self.exercise(z,NoText())

    def test_exceptions_propagate(self):
        async def fail(request):raise LookupError("application failure")
        with self.assertRaises(LookupError):
            asyncio.run(RejectedAnswers().wrap_model_request(NS(run_step=1),request_context=None,handler=fail))

    def test_cancellation(self):
        async def cancelled(request):raise asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(RejectedAnswers().wrap_model_request(NS(run_step=1),request_context=None,handler=cancelled))

class ProjectionTests(unittest.TestCase):
    def test_only_compare_the_target_operations(self):
        from equal_totals import compare_paths,evidence
        def frame(name,kind,parent=None):
            return dict(span_id=name,parent_span_id=parent,status="ok",
                        attributes={"sentry.op":{"value":kind}})
        root=frame("root","gen_ai.invoke_agent")
        chat=frame("chat","gen_ai.chat","root")
        post=frame("call","http.client","chat")
        tool=frame("read","gen_ai.execute_tool","root")
        capture=[root,chat,post,tool]
        noise=frame("probe","subprocess","root")
        extra=capture+[noise]
        compare_paths(capture,extra)
        self.assertEqual(evidence(extra)[1]["subprocess"],1)
        for lost in (post,chat,tool):
            with self.assertRaises(ValueError):
                compare_paths(capture,[x for x in extra if x!=lost])
        with self.assertRaises(ValueError):
            compare_paths(capture,[root,chat,tool,dict(post,parent_span_id="root")])
        with self.assertRaises(ValueError):
            compare_paths(capture,[root,chat,post,dict(tool,status="error")])


if __name__=="__main__":unittest.main()

