"""Regression tests for tied timestamps and real record corruption."""
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as v

def checked(data):
    regular=v.get
    with patch.object(v,'get',side_effect=lambda key:data if key=='traces/294026.json' else regular(key)):
        return v.run(294026)
def reject(data):
    try:checked(data)
    except AssertionError:return
    raise ValueError('Inconsistent record accepted')

if __name__=='__main__':
    known=v.get('traces/294026.json')
    assert checked(known)['reversed_projection']
    copy=deepcopy(known)
    where=[i for i,e in enumerate(copy['spans'])if e['op']=='handoff.validate']
    for t in copy['spans']:assert t['parent'] not in where
    a,b=where
    copy['spans'][a],copy['spans'][b]=copy['spans'][b],copy['spans'][a]
    assert not checked(copy)['reversed_projection']
    bad=deepcopy(known)
    bad['validator_journal'].reverse()
    for i,vv in enumerate(bad['validator_journal']):vv['index']=i
    reject(bad)
    bad=deepcopy(known);bad['spans'][a]['fields']['check.picked']=3-bad['spans'][a]['fields']['check.picked'];reject(bad)
    bad=deepcopy(known);bad['spans'][a]['fields']['check.passed']=1-bad['spans'][a]['fields']['check.passed'];reject(bad)
    bad=deepcopy(known);bad['spans'][a]['start']+=0.005;reject(bad)
    bad=deepcopy(known);bad['inbox']['late']=0;reject(bad)
    print('Pass. Two tied renderings, five corruptions detected.')
