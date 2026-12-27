"""Fail the observation, not the application. Test without initializing a network client."""
import unittest,asyncio
from unittest.mock import patch
from types import SimpleNamespace
from output_check import OutputSteps,body

class Span:
    def __init__(self,where):self.where=where
    def __enter__(self):
        if self.where=='enter':raise RuntimeError('unavailable')
        return self
    def __exit__(self,*exc):
        if self.where=='exit':raise RuntimeError('unavailable')
    def set_attributes(self,values):
        if self.where=='write':raise RuntimeError('unavailable')

class Tests(unittest.TestCase):
    def test_observer_failures(self):
        for point in ['enter','write','exit']:
            calls=[]
            @body
            def mark(n):
                calls.append(n)
                return 42
            with patch('output_check.sentry_sdk.start_span',return_value=Span(point)):
                self.assertEqual(mark(77),42)
            self.assertEqual(calls,[77])
    def test_keep_original_error(self):
        calls=[]
        err=ValueError('real failure')
        @body
        async def action():
            calls.append(1)
            raise err
        with patch('output_check.sentry_sdk.start_span',return_value=Span('exit')):
            with self.assertRaises(ValueError)as cm:asyncio.run(action())
        self.assertIs(cm.exception,err);self.assertEqual(calls,[1])
    def test_passthrough(self):
        async def run():
            observer=OutputSteps()
            for has,tc,part in [(False,1,False),(True,None,False),(True,1,True),(True,1,False)]:
                events=[]
                async def step(value):
                    events.append(value)
                    return value
                with patch('output_check.sentry_sdk.start_span',side_effect=RuntimeError('unavailable'))as sp:
                    r=await observer.wrap_output_process(SimpleNamespace(partial_output=part,run_step=4),
                        output_context=SimpleNamespace(has_function=has,tool_call=tc),output='keep',handler=step)
                    self.assertEqual(r,'keep');self.assertEqual(events,['keep'])
                    self.assertEqual(sp.call_count,int(has and tc is not None and not part))
        asyncio.run(run())
if __name__=='__main__':unittest.main()
