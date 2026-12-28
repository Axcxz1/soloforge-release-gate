"""Exercise the Explore recount against a correct and several broken exports."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cloud import ROOT, calculate, check

def change(file, field, value):
    data = json.loads(file.read_bytes())
    data['cells'][1][field] = value
    file.write_text(json.dumps(data), encoding='utf8')

def test():
    ref = calculate()
    check([a['gap_polls'] for a in ref.values()] == [100,0], 'Unexpected totals')
    trials = [('key-by-review', 2, '2'), ('key-by-review', 3, '0'),
              ('by-review',4,'5'), ('all-takes',2,'252'), ('first-seen',3,'154')]
    for table,slot,value in trials:
        with TemporaryDirectory() as d:
            p = Path(d)/'cloud'
            shutil.copytree(ROOT/'cloud',p)
            change(p/(table+'.json'),slot,value)
            try:
                calculate(p)
            except ValueError:
                continue
            raise AssertionError('Corrupt table passed: '+table)
    with TemporaryDirectory() as d:
        path=Path(d)/'cloud'
        shutil.copytree(ROOT/'cloud',path)
        for f in path.glob('*.json'):
            data=json.loads(f.read_bytes())
            h,*rest=data['cells']
            data['cells']=[h]+rest[::-1]
            f.write_text(json.dumps(data),encoding='utf8')
        check(calculate(path)==ref, 'Color or sort order changed result')
    print('Original and reversed rows agree. All five inconsistent inputs were detected.')

if __name__=='__main__':
    test()
