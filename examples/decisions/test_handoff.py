"""Synthetic controls. Nothing leaves the process."""
import unittest
from check_handoff import compare_return,observe
name='read_context'
def transcript(value='same',call_id='case'):
    return [{'role':'assistant','tool_calls':[{'id':'case','function':{'name':name}}]},
        {'role':'tool','tool_call_id':call_id,'content':value}]
class CheckLink(unittest.TestCase):
    def test_input_and_output(self):
        q=compare_return(name,'case','same',transcript())
        self.assertTrue(q['linked']and q['identical'])
    def test_same_length(self):
        q=compare_return(name,'case','same',transcript('twin'))
        self.assertEqual(q['sent_bytes'],q['returned_bytes'])
        self.assertTrue(q['linked']);self.assertFalse(q['identical'])
    def test_wrong_invocation(self):
        q=compare_return(name,'case','same',transcript(call_id='other'))
        self.assertEqual(q['linked'],0);self.assertNotIn('identical',q)
    def test_message_dropped(self):
        q=compare_return(name,'case','same',transcript()[:1])
        self.assertEqual(q['results'],0);self.assertNotIn('identical',q)
    def test_empty_observed(self):
        q=compare_return(name,'case','',transcript(''))
        self.assertTrue(q['identical']);self.assertEqual(q['sent_bytes'],0)
    def test_non_ascii(self):
        self.assertEqual(compare_return(name,'case','α',transcript('α'))['sent_bytes'],2)
    def test_duplicate(self):
        q=compare_return(name,'case','same',transcript()+transcript()[1:])
        self.assertEqual(q['results'],2);self.assertFalse(q['linked'])
    def test_missing_handler(self):
        observe(name,'case','same',transcript(),None)
        observe(name,'case',None,[],object())
if __name__=='__main__':unittest.main()
