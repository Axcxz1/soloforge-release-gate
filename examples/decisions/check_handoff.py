"""OpenAI chat-completions string tools. Diagnostic only. Never emit the call ID or text.
Pass the tool value you observed, not a value read from the next request.
Only exact, single tool results qualify. Absence and mismatch are different.
"""
def compare_return(name, call_id, returned, messages):
    if type(returned) is not str or not name or not call_id:
        return {'supported': 0}
    raw=returned.encode('utf8')
    calls=[(i, c.get('function',{}).get('name')) for i,m in enumerate(messages)
        if m.get('role')=='assistant' for c in (m.get('tool_calls')or[]) if c.get('id')==call_id]
    results=[(i,m.get('content'))for i,m in enumerate(messages)if
        m.get('role')=='tool' and m.get('tool_call_id')==call_id]
    fields={'supported':1,'returned_bytes':len(raw),'calls':len(calls),'results':len(results)}
    linked=len(calls)==len(results)==1 and calls[0][1]==name and results[0][0]>calls[0][0]
    fields['linked']=int(linked)
    if linked and type(results[0][1])is str:
        serialized=results[0][1].encode('utf8')
        fields.update(sent_bytes=len(serialized),identical=int(serialized==raw))
    return fields

def observe(name,call_id,returned,messages,span):
    """A missing context signal must never retry a working call."""
    try:
        if span is None:return
        info=compare_return(name,call_id,returned,messages)
        span.set_attributes({'toolcheck.'+k:v for k,v in info.items()})
    except Exception:
        return

