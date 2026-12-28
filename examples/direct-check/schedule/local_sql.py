"""Same storage routines as native/pickup_db.py. Omit telemetry for local replay."""
from pathlib import Path
import sqlite3,time
from contextlib import nullcontext
class Silent:
    @staticmethod
    def set_attributes(value):pass
    @staticmethod
    def start_span(**kwargs):return nullcontext(Silent)
sdk=Silent
POLICIES=('key','repair','draft','late')
def link(p,ro=False):
    u=p.resolve().as_uri()+('?mode=ro' if ro else '?mode=rw')
    return sqlite3.connect(u,uri=True,timeout=12)
def init(home):
    for path,ddl in [('source.db','CREATE TABLE jobs(policy TEXT PRIMARY KEY,candidate INTEGER NOT NULL,visible INTEGER NOT NULL)'),
       ('consumer.db','CREATE TABLE inbox(policy TEXT PRIMARY KEY,candidate INTEGER NOT NULL,ns INTEGER NOT NULL,turn INTEGER NOT NULL)')]:
        c=sqlite3.connect(home/path)
        with c:c.execute(ddl)
        c.close()
def change(home,n,final):
    db=link(home/'source.db')
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            if not final:
                db.execute("INSERT OR IGNORE INTO jobs VALUES ('key',?,1)",(n,))
                db.execute("INSERT OR IGNORE INTO jobs VALUES ('repair',?,1)",(n,))
                db.execute("INSERT OR REPLACE INTO jobs VALUES ('draft',?,0)",(n,))
            elif n:
                for k in ['repair','draft','late']:
                    db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,1)',(k,n))
            else:
                db.execute("DELETE FROM jobs WHERE policy IN ('repair','draft')")
    finally:db.close()
def inspect(home):
    # Independent connections. Freeze only after the worker's last acknowledged poll.
    source=link(home/'source.db',True);consumer=link(home/'consumer.db',True)
    try:
        rows=dict(source.execute('SELECT policy,candidate FROM jobs WHERE visible=1'))
        inbox={k:dict(candidate=v,ns=t,turn=i) for k,v,t,i in consumer.execute('SELECT * FROM inbox')}
        return dict(visible={k:rows.get(k,0)for k in POLICIES},taken={k:inbox.get(k,{}).get('candidate',0)for k in POLICIES},entries=inbox)
    finally:source.close();consumer.close()
def claim(home,count):
    # Serialize the visibility check with the producer. Only the worker opens its private receipt file for writes.
    c=link(home/'source.db')
    try:
        c.execute('ATTACH DATABASE ? AS child',((home/'consumer.db').resolve().as_uri()+'?mode=rw',))
        with c:
            c.execute('BEGIN IMMEDIATE')
            available=c.execute('SELECT policy,candidate FROM jobs WHERE visible=1 AND policy NOT IN (SELECT policy FROM child.inbox) ORDER BY policy').fetchall()
            with sdk.start_span(name='Take visible tickets',attributes={'sentry.op':'pickup.take','check.poll':count,'check.count':len(available)}) as s:
                v=dict(available)
                if v:
                    s.set_attributes({'check.'+k:v.get(k,0)for k in POLICIES})
                    c.executemany('INSERT INTO child.inbox VALUES (?,?,?,?)',[(k,n,time.monotonic_ns(),count)for k,n in available])
        return dict(available)
    finally:c.close()
def validate(row):
    n=row['approved'];first=row['events'][0];k=first['n']
    assert row['events'][-1]['kind']=='closed'
    assert all(v==n for name,v in row['visible'].items() if name!='key')
    assert row['visible']['key']==k
    assert row['taken']['draft']==row['taken']['late']==n and row['taken']['key']==k
    assert row['taken']['repair'] in (n,k)
    if row['schedule']=='before':assert row['taken']['repair']==k
    if row['schedule']=='after':assert row['taken']['repair']==n
    assert row['polls'][-1]['reason']=='drain'
    emitted=[(name,value)for r in row['polls']for name,value in r['entries'].items()]
    assert len(dict(emitted))==len(emitted) and dict(emitted)=={k:v for k,v in row['taken'].items() if v}
    assert all(row['polls'][v['turn']-1]['entries'][k]==v['candidate']for k,v in row['entries'].items())
