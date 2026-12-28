from direct import MODEL
import copy
def normalize(packet):
    obj=copy.deepcopy(packet);names={}
    for message in obj['messages']:
        for c in message.get('tool_calls',[]):
            names[c['id']]='call_'+str(len(names)+1);c['id']=names[c['id']]
        if 'tool_call_id' in message:message['tool_call_id']=names[message['tool_call_id']]
    return obj
def scripted(n,text,ops,a=11,b=3,c=0,stop=None):
    msg={'role':'assistant','content':text}
    if ops:msg['tool_calls']=[dict(type='function',function=x,id='demo_'+str(n)+'_'+str(i))for i,x in enumerate(ops)]
    choice=dict(index=0,message=msg,finish_reason=stop or ('tool_calls'if ops else'stop'))
    return dict(id='receipt-'+str(n),object='chat.completion',created=1700000000,model=MODEL,choices=[choice],usage=dict(prompt_tokens=a,completion_tokens=b,total_tokens=a+b,prompt_tokens_details={'cached_tokens':c}))
