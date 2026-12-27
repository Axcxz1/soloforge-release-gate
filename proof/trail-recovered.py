# Recovered inputs. Needs Python 3.12 and tabulate==0.10.0
# Compare with the same text rendered without a width. No constant expected string.
from tabulate import tabulate

examples = [['False', '8', 'yes'], ['False', '3', 'no']]
failures = 0
for text, width, parse in examples:
    args = dict(tablefmt='plain', disable_numparse=parse=='no')
    baseline = tabulate([[text]], **args)
    wrapped = tabulate([[text]], maxcolwidths=[int(width)], **args)
    different = ''.join(wrapped.splitlines()) != baseline
    print(repr(text), width, repr(baseline), repr(wrapped), 'FAIL' if different else 'OK')
    failures += int(different)
raise SystemExit(int(bool(failures)))
