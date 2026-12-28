"""No upload in this module. Use a private in-memory SDK transport."""
import os,socket,json,hashlib
os.environ["PYDANTIC_AI_NO_BANNER"]="1"
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"]="1"
import sentry_sdk as sdk
from sentry_sdk.integrations.stdlib import StdlibIntegration
def decode(span):
    return {k:v['value'] for k,v in span['attributes'].items()}
def digest(obj):
    blob=obj if type(obj)==bytes else json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')
    return hashlib.sha256(blob).hexdigest()
def put(file,obj):
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text(json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':')),encoding='utf8')
def block(*args,**kwargs):
    raise RuntimeError("This replay never contacts a model or sends telemetry.")
def isolate():
    socket.socket.connect=socket.socket.connect_ex=socket.create_connection=block
class Collect(sdk.transport.Transport):
    def __init__(self):
        super().__init__();self.items=[];self.labels={};self.role=''
    def capture_envelope(self,envelope):
        for item in envelope.items:
            if item.type=='span':
                self.items.extend(json.loads(item.get_bytes())['items'])
def setup():
    sink=Collect()
    def clean(v,hint):
        d={k:val for k,val in v.items()if k in ('name','trace_id','span_id','parent_span_id','start_timestamp','end_timestamp','status','is_segment')}
        fields={k:val for k,val in v['attributes'].items()if k in ('sentry.op','sentry.origin','gen_ai.operation.name','gen_ai.agent.name','gen_ai.tool.name','gen_ai.provider.name','gen_ai.request.model','gen_ai.response.model','http.response.status_code') or k.startswith(('out.','gen_ai.usage.','check.'))}
        fields.update(sink.labels)
        if fields.get('sentry.op','').startswith('gen_ai.') and 'check.sequence' in fields:
            fields['gen_ai.conversation.id']='complete-'+str(fields['check.sequence'])
        d['attributes']=fields
        if fields.get('sentry.op')=='http.client':d['name']='Model request'
        return d
    sdk.init(dsn="https://abc@localhost/1",transport=sink,default_integrations=True,disabled_integrations=[StdlibIntegration()],
       traces_sample_rate=1,auto_session_tracking=False,trace_propagation_targets=[],send_client_reports=False,
       before_send_span=clean, data_collection={'gen_ai':{'inputs':False,'outputs':False},'user_info':False,'http_bodies':[],'stack_frame_variables':False,'frame_context_lines':0})
    return sink
def counts(frames):
    import collections
    return dict(collections.Counter(decode(x)['sentry.op']for x in frames))

