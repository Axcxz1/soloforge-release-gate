"""Rebuild the visible Sentry aggregates offline from the public numerical projections."""
import re,json,collections,sys
from pathlib import Path

def require(value,why):
    if not value:raise ValueError(why)
def bare(field):
    tag=re.fullmatch(r'tags\[([a-z0-9._]+),number\]',field)
    return tag[1]if tag else field
def conditions(query):
    filters=[]
    for term in query.split():
        k,v=term.split(':',1)
        options=v.strip('[]').split(',')
        filters.append((bare(k),options))
    return filters
def accepts(data,name,values):
    if name=='span.duration':
        [limit]=values
        m=re.fullmatch(r'<([0-9.]+)ms',limit)
        require(m is not None,'unknown time filter')
        return data[name]<float(m[1])
    if len(values)==1 and values[0][:1]in ('<','>') and name.startswith('check.'):
        if name not in data:return False
        limit=int(values[0][1:])
        return data[name]<limit if values[0][0]=='<'else data[name]>limit
    return str(data.get(name)) in values
def match(table,rows):
    required=conditions(table['query'])
    selected=[]
    for row in rows:
        data=dict(row['fields'])
        data.update({'span.op':row['op'],'span.status':row['status']})
        if 'start' in row and 'end' in row:data['span.duration']=row['end']-row['start']
        if all(accepts(data,name,values)for name,values in required):selected.append(data)
    grouped=collections.defaultdict(list)
    for row in selected:
        grouped[tuple(str(row.get(bare(f),'(no value)'))for f in table['fields'])].append(row)
    def aggregate(group,field):
        if field=='count(span.duration)':return str(len(group))
        if field in ('min(span.duration)','max(span.duration)'):
            fn=min if field.startswith('min')else max
            return format(fn(v['span.duration'] for v in group),'.2f')+'ms'
        m=re.fullmatch(r'sum\((.*)\)',field)
        if not m:raise ValueError('Unknown aggregate '+field)
        tag=bare(m[1])
        entries=[v[tag]for v in group if tag in v]
        return str(sum(entries))if entries else '(no value)'
    full=[[*keys,*[aggregate(values,z)for z in table['metrics']]]for keys,values in grouped.items()]
    def normalize(v):
        return v.replace(',','') if re.fullmatch(r'\d{1,3}(?:,\d{3})+',v)else v
    actual=[[normalize(x)for x in row]for row in table['rows']]
    require(len(actual)>0 and sorted(full)==sorted(actual),table['query'])
    return dict(spans=len(selected),rows=len(actual),cells=sum(map(len,actual)))
