"""Locate the next input that quotes an assistant turn absent as native output.

For one already authorized, ordered trace in the kit format. Local, read-only,
standard library. Positions only by default. This is a pointer into recorded
context, not a proof that the model authored an inserted message. Never use it
to restore data withheld by policy. Do not enable message capture for this.
"""
from pathlib import Path
import argparse,collections,copy,json,sys
here=Path(__file__).resolve().parent
if (here.parent/'lab/provider.json').is_file():
    root=here.parent/'lab'
    examples=here.parent/'proof'
else:
    root=examples=here
REQ='gen_ai.request.messages'
OUT='gen_ai.output.messages'
def chats(spans):
    return [s for s in spans if s['data'].get('sentry.op')=='gen_ai.chat']
def messages(data):
    try:
        m=data.get(REQ)
        if isinstance(m,str):m=json.loads(m)
        if isinstance(m,list) and m and all(isinstance(i,dict) for i in m):return m
    except (TypeError,ValueError):pass
    return None

def locate(ordered,i):
    """Use only adjacent native chats from one trace, no provider or custom attributes."""
    before=ordered[i];d=before['data']
    if d.get(OUT):return 'output-present',None
    if i+1>=len(ordered):return 'no-following-chat',None
    after=ordered[i+1]
    if before.get('parent') is None or before.get('parent')!=after.get('parent'):return 'other-parent',None
    stop=before.get('end_ms');start=after.get('start_ms')
    if stop is None or start is None or start<stop:return 'ambiguous-order',None
    left=messages(d);right=messages(after['data'])
    if not left or not right:return 'no-history',None
    if left!=right[:len(left)]:return 'different-history',None
    new=right[len(left):]
    if len(new)!=2 or [m.get('role')for m in new]!=['assistant','user']:return 'ambiguous-turns',None
    parts=new[0].get('content')
    if not (isinstance(parts,list) and len(parts)==1 and isinstance(parts[0],dict) and
            parts[0].get('type')=='text' and isinstance(parts[0].get('text'),str) and
            parts[0]['text'].strip() and not new[0].get('tool_calls')):
        return 'no-assistant-text',None
    if parts[0]['text'].strip().lower() in ('[filtered]','[redacted]','[removed]'):return 'no-assistant-text',None
    return 'later-input',len(left)

def excerpt(chat,index):
    return messages(chat['data'])[index]['content'][0]['text']
def trace_spans(row):
    """Restrict the lookup to a projection of native fields."""
    return [{k:s[k] for k in ('parent','start_ms','end_ms')} |
            {'data':{k:v for k,v in s['data'].items() if k in ('sentry.op',REQ,OUT)}}
            for s in row['spans'] if s['data'].get('sentry.op')=='gen_ai.chat']
def verify(cond,label):
    if not cond:raise ValueError(label)

def test_changes(real):
    c=trace_spans(real)
    verify(len(c)==3 and locate(c,1)[0]=='later-input','original')
    trials=[]
    def fixture(change,op,want):
        seq=copy.deepcopy(c)
        a=messages(seq[2]['data'])
        seq[2]['data'][REQ]=a
        op(seq,a)
        state,idx=locate(seq,1)
        verify(state==want,'fixture '+change)
        result={'case':change,'result':state}
        if idx is not None:
            result['matches_recorded_reply']=excerpt(seq[2],idx)==real['text'][1]
        trials.append(result)
    fixture('original',lambda s,a:None,'later-input')
    fixture('no next request',lambda s,a:s.pop(),'no-following-chat')
    fixture('unrelated trace parent',lambda s,a:s[2].update(parent=8),'other-parent')
    fixture('overlapping chats',lambda s,a:s[2].update(start_ms=s[1]['end_ms']-4),'ambiguous-order')
    fixture('capture off',lambda s,a:s[1]['data'].pop(REQ),'no-history')
    fixture('unreadable packet',lambda s,a:s[2]['data'].update({REQ:'['}),'no-history')
    fixture('trimmed history',lambda s,a:a.pop(0),'different-history')
    fixture('earlier correction',lambda s,a:a[0].update(content='different request'),'different-history')
    fixture('two assistant turns',lambda s,a:a.insert(-1,dict(a[-2])),'ambiguous-turns')
    fixture('tool feedback only',lambda s,a:a[-2].update(role='tool'),'ambiguous-turns')
    fixture('body filtered',lambda s,a:a[-2]['content'][0].update(text='[Filtered]'),'no-assistant-text')
    fixture('split message',lambda s,a:a[-2]['content'].append({'type':'text','text':'extra'}),'no-assistant-text')
    fixture('output actually present',lambda s,a:s[1]['data'].update({OUT:s[2]['data'][OUT]}),'output-present')
    # Without an independent receipt a plausible edit of the new turn is undetectable.
    fixture('application rewrites the inserted turn',lambda s,a:a[-2]['content'][0].update(text='C Keep only complete pairs.'),'later-input')
    verify(trials[-1]['matches_recorded_reply'] is False,'the counterexample must remain visible')
    return trials
def read(f):return json.loads(f.read_bytes())
def evaluate(folder=root):
    captures=read(folder/'provider.json')['rows']
    tally=collections.Counter();observations=[]
    for key,row in captures.items():
        seq=trace_spans(row)
        verify(len(seq)==len(row['text']),'reply order')
        for i,turn in enumerate(seq):
            kind,idx=locate(seq,i)
            tally[kind]+=1
            if kind!='later-input':continue
            # The external record is opened for verification only after choosing the position.
            quoted=excerpt(seq[i+1],idx)
            equal=quoted==row['text'][i]
            observations.append(dict(uid=int(key),missing_output_chat=i+1,next_chat=i+2,message=idx+1,exact=equal))
    q=captures['420002'];u=captures['420003']
    visible=read(examples/'conversation.json');found=read(examples/'input-next.json')
    shown=read(examples/'cloud-fields.json')
    for key,record in [('inside',q),('outside',u)]:
        fields=chats(record['spans'])[1]['data']
        for name in ['meter.total','gen_ai.usage.total_tokens','gen_ai.output.messages','gen_ai.usage.input_tokens','gen_ai.usage.output_tokens']:
            verify((name in shown[key])==(name in fields),'visible field presence differs')
        verify('gen_ai.input.messages'in shown[key] and REQ in fields,'input history')
    check=q['checks'][0]['feedback']
    question=next(m['content']for m in q['requests'][0]['messages']if m['role']=='user')
    verify(q['text']==u['text'] and q['requests']==u['requests'],'different live pair')
    verify(visible['inside']==[question,check,q['decision']],'conversation A')
    verify(visible['outside']==[question,q['text'][1],check,q['decision']],'conversation B')
    verify(found['excerpt']=='Assistant\n\n'+q['text'][1]+'\n\nUser\n\n'+check,'Agent Activity input')
    return dict(tallies=tally,positions=observations,equal=sum(s['exact'] for s in observations),
                live_cloud_ui='Q1 only, input and two conversations',fixtures=test_changes(q))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--uid',type=int,help='Show a selected synthetic capture')
    options=ap.parse_args()
    if options.uid is None:print(json.dumps(evaluate(),indent=2))
    else:
        row=read(root/'provider.json')['rows'].get(str(options.uid))
        if row is None:raise SystemExit('Use a capture number in evaluated.json')
        seq=trace_spans(row)
        for i in range(len(seq)):
            state,idx=locate(seq,i)
            print('Chat',i+1,state)
            if idx is not None:
                value=excerpt(seq[i+1],idx)
                print('  Next chat',i+2,'input, message',idx+1,'(one-based)')
                print('  Assistant text in context:',json.dumps(value,ensure_ascii=True))
                print('  Cross-check against recorded model reply:',value==row['text'][i])

