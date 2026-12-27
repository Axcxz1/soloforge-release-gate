"""No network or model. The public API callback sees span dictionaries only."""
from pathlib import Path
import sys, unittest
from concurrent.futures import ThreadPoolExecutor
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home))
sys.path.insert(0,str(home.parent/'lab'))
from green import SuccessfulPosts


def span(op,sid,parent=None,trace="A",**extra):
    return {"trace_id":trace,"span_id":sid,"parent_span_id":parent,"status":"ok",
            "attributes":{"sentry.op":op,**extra}}


def response(sid,parent="chat",trace="A",status=200,route="/v1/chat/completions"):
    values={"http.request.method":"POST","http.response.status_code":status,
            "url.full":"https://example.invalid"+route}
    return span("http.client",sid,parent,trace,**values)


class Green(unittest.TestCase):
    def setUp(self):self.record=SuccessfulPosts()

    def counts(self, key="chat", trace="A"):
        r=span("gen_ai.chat",key,trace=trace)
        self.assertIs(self.record(r,{}),r)
        fields=r["attributes"]
        return fields.get("retry.posts"),fields.get("retry.returned")

    def test_once(self):
        self.record(response("A"))
        self.assertEqual(self.counts(),(1,1))
        self.assertEqual(self.counts(),(0,0))

    def test_response_error_then_success(self):
        for n,v in enumerate((503,200)):self.record(response(str(n),status=v))
        self.assertEqual(self.counts(),(2,1))

    def test_fallback(self):
        self.record(response("a",route="/v1/responses"))
        self.record(response("b",route="/v1/messages"))
        self.assertEqual(self.counts(),(2,2))

    def test_health_call(self):
        self.record(response("a",route="/v1/metrics"))
        self.record(response("b"))
        self.assertEqual(self.counts(),(1,1))

    def test_trace_isolation(self):
        self.record(response("a",trace="x"))
        self.record(response("b",trace="z"))
        self.assertEqual(self.counts(),(0,0))
        self.assertEqual(self.counts(trace="z"),(1,1))
        self.assertEqual(self.counts(trace="x"),(1,1))

    def test_two_children(self):
        self.record(response("a",parent="inner"))
        self.record(span("model.attempt","inner","chat"))
        self.record(response("b"))
        self.assertEqual(self.counts(),(2,2))

    def test_tool_boundary(self):
        self.record(response("a",parent="sub"))
        self.record(span("gen_ai.execute_tool","sub","chat"))
        self.record(response("b"))
        self.assertEqual(self.counts(),(1,1))

    def test_missing(self):
        for v in ({},{"attributes":{}}, {"attributes":{"sentry.op":"http.client"}},None):
            self.assertIs(v,self.record(v))
        self.assertEqual(self.counts(),(0,0))

    def test_malformed_route(self):
        s=response("a")
        s["attributes"]["url.full"]=False
        self.assertIs(s,self.record(s))
        self.assertEqual(self.counts(),(0,0))

    def test_custom_route(self):
        # A suffix not configured is a coverage gap. Count it only with an explicit mapping.
        self.record(response("a",route="/deployment/other"))
        self.assertEqual(self.counts(),(0,0))
        watch=SuccessfulPosts(paths=("/deployment/other",))
        watch(response("a",route="/deployment/other"))
        self.assertEqual(watch(span("gen_ai.chat","chat"))["attributes"]["retry.returned"],1)

    def test_parallel(self):
        def test(key):
            index=str(key)
            self.record(response("1",trace=index))
            self.record(response("2",trace=index))
            return self.counts(trace=index)
        with ThreadPoolExecutor(8) as pool:
            result=list(pool.map(test,range(100)))
        self.assertEqual(result,[(2,2)]*100)

    def test_late_child(self):
        self.assertEqual(self.counts(),(0,0))
        self.record(response("1"))
        # Already emitted span cannot be altered. Another trace stays isolated.
        self.assertEqual(self.counts(trace="other"),(0,0))

    def test_bound(self):
        watch=SuccessfulPosts(capacity=3)
        for i in range(18):watch(response("x",parent=str(i)))
        self.assertEqual(len(watch.pending),3)
        self.assertEqual(watch(span("gen_ai.chat","0"))["attributes"]["retry.returned"],0)
        self.assertEqual(watch(span("gen_ai.chat","17"))["attributes"]["retry.returned"],1)


if __name__=="__main__":unittest.main()

