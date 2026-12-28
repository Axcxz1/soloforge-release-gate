"""Reconstruct the poll counts from five numeric Sentry Explore tables.

No service, database, token or model access. Run python cloud.py in the lab.
The only non-cloud input is the declared rule for pairing the two review IDs.
This routine is specific to the first-marker and terminal-drain protocol.
"""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent

def number(value):
    if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)', value):
        raise ValueError("Missing or non-integer cell")
    return int(value.replace(',', ''))

def check(test, message):
    if not test:
        raise ValueError(message)

def rows(folder, name, columns):
    doc = json.loads((folder / (name + '.json')).read_bytes())
    header, *data = doc['cells']
    check(header == ['', *columns], name + ': unexpected columns')
    answer = {}
    for row in data:
        check(len(row) == len(header) and row[0] == '', name + ': malformed row')
        key = number(row[1]) if header[1] == 'check.sequence' else row[1]
        check(key not in answer, name + ': duplicate group')
        answer[key] = list(map(number, row[2:]))
    return answer

def calculate(folder=ROOT / 'cloud'):
    calls = rows(folder, 'calls-original', ['check.sequence', 'count(spans)', 'sum(gen_ai.usage.total_tokens)'])
    check(len(calls) == 20 and all(a in (2, 3) for a, b in calls.values()), 'Review set changed')
    case_ids = sorted(i for i, (n, _) in calls.items() if n == 3)
    check(len(case_ids) == 8, 'Expected eight original three-chat reviews')
    all_polls = rows(folder, 'by-review', ['check.sequence', 'count(spans)', 'min(check.poll)', 'max(check.poll)', 'sum(check.poll)'])
    first = rows(folder, 'key-by-review', ['check.sequence', 'count(spans)', 'sum(check.poll)'])
    totals = rows(folder, 'all-takes', ['gate.scenario', 'count(spans)'])
    markers = rows(folder, 'first-seen', ['gate.scenario', 'count(spans)', 'sum(check.poll)'])
    # In this dataset a repeated review uses the original sequence plus 100000.
    expected = set(case_ids) | {i + 100000 for i in case_ids}
    check(set(all_polls) == set(first) == expected, 'Incomplete pair or missing marker')
    groups = {'window-native':0, 'window-direct':100000}
    check(set(totals) == set(markers) == set(groups), 'Missing experiment arm')
    result = {}
    for group, offset in groups.items():
        pairs = []
        for base in case_ids:
            seq = base + offset
            n, lo, hi, total = all_polls[seq]
            count, seen = first[seq]
            check(n >= 1 and lo == 1 and hi == n and total == n*(n+1)//2, 'Check poll rollup for ' + str(seq))
            check(count == 1 and 1 <= seen <= n, 'Ambiguous first marker for ' + str(seq))
            # One-based and inclusive at first visibility. Always exclude the
            # final read at closure. verify.py tests these assumptions per run.
            pairs.append(dict(review=seq, reads=n, first_seen=seen, gap_polls=n-seen))
        n = sum(x['reads'] for x in pairs)
        k = sum(x['first_seen'] for x in pairs)
        check([n] == totals[group] and [len(pairs), k] == markers[group], 'Aggregate disagreement')
        result[group] = dict(reads=n, sum_first=k, gap_polls=n-k, pairs=pairs)
    return result

if __name__ == '__main__':
    print(json.dumps(calculate(), indent=2))
