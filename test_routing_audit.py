"""Check the paired outcome matrix, budget edges and export protections."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from benchmark import evaluate_run
from benchmark_data import offline_fixture
from release_review import Case, MANUAL
from routing_audit import audit


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, rows = evaluate_run(*offline_fixture())
        cls.cases = [Case(**row) for row in rows]
        cls.report = audit(cls.cases)

    def test_no_wrong_route_became_correct(self):
        self.assertEqual(self.report["counts_by_baseline_then_candidate"], {
            "correct": {"correct": 20, "wrong": 0, "review": 1},
            "wrong": {"correct": 0, "wrong": 14, "review": 8},
            "review": {"correct": 0, "wrong": 3, "review": 22},
        })
        self.assertEqual(self.report["cost_change"], -19)

    def test_every_case_appears_once(self):
        ids = [i for row in self.report["case_ids"].values() for cell in row.values() for i in cell]
        self.assertCountEqual(ids, [c.case_id for c in self.cases])

    def test_queue_and_slice_budget_edges_are_independent(self):
        self.assertEqual(self.report["default_decision"], "hold")
        grid = self.report["policy_grid"]
        self.assertEqual(len(grid), 9)
        passes = [(x["max_extra_reviews"], x["max_new_errors_per_slice"])
                  for x in grid if x["decision"] == "pass"]
        self.assertEqual(passes, [(6, 2), (8, 2)])

    def test_expected_manual_review_is_still_a_review(self):
        result = audit([Case("a", "other", "group", MANUAL, MANUAL, "queue")])
        self.assertEqual(result["case_ids"]["review"]["wrong"], ["a"])
        self.assertEqual(result["cost_change"], 4)

    def test_a_direct_fix_is_distinct_from_handoff(self):
        cases = [Case("x", "t", "g", "A", "B", "A"), Case("y", "t", "g", "A", "B", MANUAL)]
        result = audit(cases)
        self.assertEqual(result["case_ids"]["wrong"]["correct"], ["x"])
        self.assertEqual(result["case_ids"]["wrong"]["review"], ["y"])
        self.assertEqual(result["cost_change"], -9)
        self.assertEqual(result, audit(reversed(cases)))

    def test_export_does_not_overwrite_input_or_another_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "original"
            path.write_bytes(b"preserve")
            alias = path.with_name("alias")
            os.link(path, alias)
            script = Path(__file__).with_name("benchmark.py")
            for arg in ("--decisions-csv", "--clinc-json"):
                with self.subTest(option=arg):
                    result = subprocess.run([sys.executable, "-B", str(script), arg, str(path),
                                             "--output", str(alias)], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("separate files", result.stderr)
                    self.assertEqual(path.read_bytes(), b"preserve")
