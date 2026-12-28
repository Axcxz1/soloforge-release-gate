"""Optional Sentry hook. Supply an already-configured SDK and deduplicated final results.
This module never loads credentials, sends an email, or creates a monitor.
"""
def report(sdk, result, group, rule):
    if rule not in ('overwrite','defer','private'):raise ValueError(rule)
    seen=set()
    for row in result:
        if row['id']in seen:raise ValueError('One record per key and policy')
        seen.add(row['id'])
        status=row['status']
        if status not in {'match','mismatch','unknown'}:raise ValueError('unknown state')
        attributes={'sentry.op':'pickup.delivery_'+status,'check.key':row['id'],
            'check.set':group,'check.rule':rule,'check.delivery':status}
        if row['approved']is not None:attributes['check.approved']=row['approved']
        if row['received']is not None:attributes['check.received']=row['received']
        with sdk.start_span(name='Check durable pickup',attributes=attributes):
            pass

