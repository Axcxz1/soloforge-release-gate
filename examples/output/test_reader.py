"""No network, database or model. Missing trace evidence never issues another command."""
import unittest
from read_table import audit

class View(unittest.TestCase):
    def read(self,*lines,jobs=(17,)):
        return list(audit(dict(columns=['check.job','count(spans)','sum(check.result)','sum(out.lane)'],rows=list(lines)),jobs))
    def test_one_right(self):
        [r]=self.read([17,2,2,2]);self.assertEqual(r.state,'consistent')
    def test_one_wrong(self):
        [r]=self.read([17,2,2,1]);self.assertEqual(r.reason,'different patch')
    def test_two_different_wrong(self):
        [r]=self.read([17,2,2,3]);self.assertEqual(r.reason,'different patch')
    def test_hold(self):
        [r]=self.read(['17','1','0','(no value)']);self.assertEqual(r.state,'consistent')
    def test_wrong_hold(self):
        [r]=self.read([17,2,0,3]);self.assertEqual(r.reason,'write on hold')
    def test_partial_view(self):
        a,b=self.read([17,2,1,1],jobs=(17,18))
        self.assertEqual((a.state,b.state),('consistent','unknown'))
    def test_unreadable(self):
        [r]=self.read([17,2,'?',1]);self.assertEqual(r.state,'unknown')
    def test_dropped_result(self):
        [r]=self.read([17,1,None,1]);self.assertEqual(r.state,'unknown')
    def test_dropped_commit(self):
        [r]=self.read([17,1,2,None]);self.assertEqual(r.state,'unknown')
    def test_duplicate_window(self):
        [r]=self.read([17,2,2,2],[17,2,2,2]);self.assertEqual(r.state,'unknown')
    def test_sum_collision(self):
        # A + B in two separate writes must not pass as one joint recommendation.
        [r]=self.read([17,3,3,3]);self.assertEqual(r.state,'investigate')
    def test_number_grouping(self):
        [r]=self.read(['9,525,933',2,2,1],jobs=(9525933,))
        self.assertEqual(r.reason,'different patch')
    def test_wrong_inventory(self):
        with self.assertRaises(ValueError):self.read([18,1,0,None])
    def test_missing_write_on_hold_cannot_be_detected(self):
        # A hold with no write and a hold with a missing write marker are indistinguishable.
        # "consistent" is limited to the two observations, never proof of absence.
        [r]=self.read([17,1,0,None]);self.assertEqual(r.reason,'hold with no observed write')
if __name__=='__main__':unittest.main()
