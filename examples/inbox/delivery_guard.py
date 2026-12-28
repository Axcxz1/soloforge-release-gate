"""A receipt is a positive statement about a closed inbox. 0 means confirmed empty.
Incoming evidence is a projection from Sentry Explore. No database, producer
status, labels, answers, replay timings, or historical policy names required.
"""
from collections import defaultdict
def reconcile(ids, decisions, receipts):
    ids=list(ids)
    if len(ids)!=len(set(ids)):raise ValueError("A key must uniquely identify one completed job")
    valid=set(ids)
    def index(pairs):
        lookup=defaultdict(set)
        for k,v in pairs:
            if k not in valid:continue
            if type(v)!=int or v<0:v=None
            lookup[k].add(v)
        return lookup
    dec,ack=index(decisions),index(receipts)
    def single(values):
        if len(values)==1:return next(iter(values))
    result=[]
    for k in ids:
        a,b=single(dec[k]),single(ack[k])
        status="unknown" if a is None or b is None else "match" if a==b else "mismatch"
        result.append(dict(id=k,approved=a,received=b,status=status))
    return result
def self_test():
    def audit(x,y):return reconcile([1],[(1,r) for r in x],[(1,r)for r in y])[0]['status']
    for x,y,s in [([],[],'unknown'),([0],[],'unknown'),([],[0],'unknown'),([0],[0],'match'),([0],[2],'mismatch'),([2],[0],'mismatch'),([1],[1,1],'match'),([0,0],[1],'mismatch'),([1,2],[2],'unknown'),([1],[1,2],'unknown'),([None],[1],'unknown'),([False],[0],'unknown'),([-1],[1],'unknown')]:
        assert audit(x,y)==s
    assert reconcile([11,12],[(11,1)],[(12,1)])[0]['status']=='unknown'
    assert reconcile([11],[(11,1),(99,2)],[(11,1)])[0]['status']=='match'
if __name__=='__main__':self_test()

