"""Verify the public receipts, SDK intervals and Sentry Explore reconstruction.
Run python verify.py from the extracted handoffs folder. Python 3.11+.
No network access, credentials or live model. Run without -O.
"""
from pathlib import Path
import hashlib
import json
import sys
import zipfile
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
from cloud import calculate, rows, check
from inspect_interval import examine

def read(name):
    return json.loads((root / name).read_bytes())

def verify():
    check(__debug__, 'Run Python without -O so the archive checks are active')
    path = root / 'direct-check.zip'
    check(hashlib.sha256(path.read_bytes()).hexdigest() == '499a0bb251a6793c4dba5bb4d55ef22d2c2202be2e2f7d44834b5c2b26b0eb9e',
          'Use the direct-check.zip included in the download')
    cloud = calculate()
    study = examine(path)
    receipts = rows(root / 'cloud', 'receipts', ['gate.scenario','count(spans)','sum(check.taken_repair)','sum(check.taken_late)'])
    chats = rows(root / 'cloud', 'calls-original', ['check.sequence','count(spans)','sum(gen_ai.usage.total_tokens)'])
    check(set(receipts) == set(cloud), 'Missing receipt group')
    with zipfile.ZipFile(path) as z:
        item = lambda key: json.loads(z.read('direct-check/' + key + '.json'))
        board = item('summary')
        for rec in study['pairs']:
            original = rec['original']['seq']
            old = item('original/' + str(original))
            check(chats[original] == [len(old['calls']), sum(q['total'] for q in old['calls'])], 'Chat selection mismatch')
        for scenario, arm in [('window-native','original'),('window-direct','traces')]:
            group = study['groups']['third_call'][arm]
            audits = {r[arm]['seq']:r[arm] for r in study['pairs'] if r['set']=='third_call'}
            check(set(audits) == {x['review'] for x in cloud[scenario]['pairs']}, 'Pair selection mismatch')
            for pair in cloud[scenario]['pairs']:
                seq = pair['review']
                r = audits[seq]
                events = item(arm + '/' + str(seq))
                history = events['polls']
                n = len(history)
                check(n == pair['reads'] and history[-1]['kind'] == 'drain', 'Not a final drain')
                check(all(p['kind']=='poll' for p in history[:-1]), 'Unexpected intermediate read')
                k = pair['first_seen']
                takes = [p for p in events['spans'] if p['op']=='pickup.take']
                check(sorted(p['fields']['check.poll'] for p in takes)==list(range(1,n+1)), 'Incomplete poll IDs')
                first_tags = [(p['fields']['check.poll'],p['fields']['check.key']) for p in takes if p['fields'].get('check.key',0)>0]
                check(first_tags == [(k,r['first'])], 'Marker does not identify first proposal')
                check(events['receipt']['key']['poll']==k and events['receipt']['key']['patch']==r['first'], 'Marker ledger disagrees')
                # Verify the interval identities, not just total counts. A poll
                # straddling a write or an extra scheduled read after the
                # decision would invalidate this shortcut on another dataset.
                expected = list(range(k,n))
                for key in ['sdk_polls','sdk_overlap','worker_polls','worker_touch']:
                    check(r[key] == expected, 'Timing boundary disagreement at ' + str(seq))
            check(group['sdk_polls']==group['worker_polls']==cloud[scenario]['gap_polls'], 'Unmatched totals')
            check(receipts[scenario]==[group['n'],group['wrong_early'],group['wrong_late']], 'Wrong-receipt count disagrees')
    check(study == read('intervals.json'), 'The stored span calculation changed')
    check(board['completed']==board['same_two_requests']==board['same_approval']==20, 'Study match changed')
    return dict(cloud=cloud, gap_comparison=study['groups']['third_call'], controlled=study['forced'],
                twenty_reviews_per_arm=board['whole'], paired=board['same_approval'])

if __name__ == '__main__':
    v=verify()
    if '--json' in sys.argv:
        print(json.dumps(v,indent=2))
    else:
        for name,r in v['cloud'].items():
            print(name, r['reads'], '-', r['sum_first'], '=', r['gap_polls'], 'polls in the gaps')
        for name,r in v['gap_comparison'].items():
            print(name, 'median gap', round(r['median_ms'], 3), 'ms,', r['wrong_early'],'wrong early,',r['wrong_late'],'wrong waiting')
        for name,r in v['controlled'].items():
            print('replay', name, r['wrong_early'], 'wrong early,',r['wrong_late'],'wrong waiting')
        print('All 16 poll ID sets match the SDK and the independent worker journals.')
