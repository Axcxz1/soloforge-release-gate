"""Instrument an actual DB readback. Zero means the application withheld approval."""
from contextlib import nullcontext
def classify(approved,tickets,receipts):
    if approved is None or tickets is None or receipts is None:return 'unknown'
    if tickets!=receipts:return 'receipt_mismatch'
    if not approved:return 'ticket_on_hold' if tickets else 'empty_hold'
    if tickets==[approved]:return 'correct_patch'
    if not tickets:return 'missing_ticket'
    return 'wrong_patch' if approved not in tickets else 'extra_ticket'

def readback(approved,read_rows,policy,*,sdk=None):
    """Pass a callable that opens a new read connection and returns two lists.
    A read failure remains visible to the caller. Never submit another job here.
    """
    def observe():
        if sdk is None:return nullcontext()
        try:
            return sdk.start_span(name='Read queue and receipt',attributes={
                'sentry.op':'handoff.readback','check.policy':policy,'check.expected':approved})
        except Exception:return nullcontext()
    with observe()as span:
        try:
            tickets,receipts=read_rows()
            state=classify(approved,tickets,receipts)
            return tickets,receipts,state
        finally:
            if span is not None:
                try:span.set_attributes({'check.delivery':locals().get('state','unknown')})
                except Exception:pass

def selftest():
    scenarios=[(1,[1],[1],'correct_patch'),(1,[2],[2],'wrong_patch'),(2,[1,2],[1,2],'extra_ticket'),
      (0,[1],[1],'ticket_on_hold'),(0,[],[],'empty_hold'),(1,[],[],'missing_ticket'),
      (1,[1],[],'receipt_mismatch'),(None,[],[],'unknown'),(0,None,[],'unknown')]
    for v,r,q,want in scenarios:
        assert readback(v,lambda:(r,q),'case')[-1]==want
    print('Checked',len(scenarios),'delivery conditions.')
if __name__=='__main__':selftest()
