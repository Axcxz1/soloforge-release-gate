import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import json
import unittest
from second_look import classify

class TestReview(unittest.TestCase):
    def setUp(self):
        self.before = {"local-old-name": "passed", "pre-existing": "failed"}
        self.harmed = {"local-old-name": "failed", "pre-existing": "failed"}

    def test_unchanged_background_does_not_create_a_new_fix_request(self):
        review = classify(self.before, self.before, examples_ok=True)
        self.assertFalse(review.inspect)
        self.assertEqual(review.reason, "clear")
        self.assertEqual(review.fields()["repair.lost"], 0)

    def test_old_pass_lost(self):
        review = classify(self.before, self.harmed, examples_ok=True)
        self.assertEqual(review.reason, "prior")
        self.assertTrue(review.inspect)
        self.assertEqual(review.changes, ("local-old-name",))
        self.assertNotIn("local-old-name", json.dumps(review.fields()))

    def test_new_tests_do_not_hide_old_losses(self):
        after = {**self.harmed, "new": "passed"}
        self.assertEqual(classify(self.before, after, examples_ok=True).fields()["repair.lost"], 1)

    def test_changed_behavior_gets_a_review_only(self):
        # A specification may require the old test to change too.
        review = classify(self.before, self.harmed, examples_ok=True)
        self.assertTrue(review.inspect)
        self.assertNotIn("reject", review.fields())
        self.assertNotIn("approve", review.fields())

    def test_failed_example_only(self):
        self.assertEqual(classify(self.before, self.before, examples_ok=False).reason, "example")

    def test_failed_both(self):
        self.assertEqual(classify(self.before, self.harmed, examples_ok=False).reason, "both")

    def test_unstaged(self):
        self.assertEqual(classify(self.before, {}, examples_ok=None, staged=False).reason, "invalid")

    def test_worker(self):
        self.assertEqual(classify(self.before, self.before, examples_ok=True, complete=False).reason, "incomplete")

    def test_missing(self):
        result = classify(self.before, {}, examples_ok=True)
        self.assertEqual((result.reason, result.changes, result.missing), ("incomplete", (), 1))

    def test_no_prior(self):
        self.assertEqual(classify({}, {"p": "passed"}, examples_ok=True).reason, "incomplete")

    def test_skipped(self):
        self.assertEqual(classify(self.before, {"local-old-name":"skipped"}, examples_ok=True).reason, "prior")

    def test_ambiguous_status(self):
        with self.assertRaises(ValueError):
            classify(self.before, {"local-old-name": "maybe"}, examples_ok=True)
        with self.assertRaises(ValueError):
            classify(self.before, self.before, examples_ok="false")

if __name__ == "__main__":
    unittest.main()

