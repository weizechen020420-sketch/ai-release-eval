"""Independent invariants for review staffing and held-out selective risk."""
from dataclasses import replace
import json
from pathlib import Path
import unittest
from xml.etree import ElementTree

import benchmark as b
from benchmark_data import OOS, Ticket, offline_fixture
from capacity import NAMES, calibrate, checked_splits, decisions, evaluate, slots
from capacity_plot import render


HERE = Path(__file__).resolve().parent


class CapacityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = offline_fixture()
        cls.data = evaluate(cls.rows)
        cls.points = {(p["model"], p["cap_pct"], p["price"]): p for p in cls.data["points"]}

    def test_published_example(self):
        self.assertEqual(len(self.points), 252)
        self.assertEqual(self.data, json.loads((HERE / "capacity.json").read_bytes()))
        picture = render(self.data)
        self.assertEqual(picture, (HERE / "capacity.svg").read_text(encoding="utf-8"))
        self.assertEqual(ElementTree.fromstring(picture).get("viewBox"), "0 0 960 454")

    def test_original_gate_and_outcomes(self):
        published = json.loads((HERE / "benchmark-results.json").read_bytes())
        for name in NAMES:
            point = self.points[name, 45, 1]
            self.assertEqual(point["gate"], published[name]["gate"])
            stats = published[name]["overall"]
            for key in ("routed", "coverage"):
                self.assertEqual(point["test"][key], stats[key])
            self.assertEqual(point["test"]["review"], stats["reviewed"])
            self.assertEqual(point["test"]["cost"], stats["cost_points"])

    def test_reprice_matches_brute_force_on_validation(self):
        split = checked_splits(self.rows)
        models = b.train_models(split)
        val = split["validation"]
        for i, name in enumerate(NAMES):
            scores = [b.score_ticket(r.text, *models)[i] for r in val]
            for price in (1, 3, 8):
                candidates = b.choices(val, scores, b.Costs(manual_review=price))
                for cap in (0, 20, 45, 85):
                    reference = min(s["cost_points"] for _, s in candidates
                                    if s["reviewed"] * 100 <= cap * len(val))
                    point = self.points[name, cap, price]
                    self.assertEqual(point["validation"]["cost"], reference)

    def test_all_point_invariants(self):
        for p in self.points.values():
            self.assertLessEqual(p["validation"]["review"], p["validation_slots"])
            for split in ("validation", "test"):
                m = p[split]
                self.assertEqual(m["routed"] + m["review"], self.data["sizes"][split])
                self.assertEqual(m["cost"], m["review"] * p["price"] +
                                 5 * m["wrong"] + 8 * m["unsupported"])
                if m["routed"]:
                    self.assertAlmostEqual(m["risk"], 1 - m["correct"] / m["routed"], places=5)

    def test_freeze_before_test_labels(self):
        rows = [replace(r, label="invoice_copy" if r.label != "invoice_copy" else "late_delivery")
                if r.split == "test" and r.label != OOS else r for r in self.rows]
        changed = evaluate(rows)
        self.assertNotEqual(self.data, changed)
        for left, right in zip(self.data["points"], changed["points"]):
            self.assertEqual(left["gate"], right["gate"])
            self.assertEqual(left["validation"], right["validation"])

    def test_test_data_may_not_be_used_for_calibration(self):
        with self.assertRaisesRegex(ValueError, "validation rows only"):
            calibrate([self.rows[-1]], [b.Score("intent", 1, 1)], (0,), (1,))

    def test_infeasible_budget_is_not_silently_relaxed(self):
        sample = Ticket("v", "validation", "intent", "group", "scope", "irrelevant")
        plans = calibrate([sample], [b.Score("intent", 0, 0)], (0, 100), (1,))
        self.assertNotIn((1, 0), plans)
        self.assertIn((1, 100), plans)

    def test_review_all_has_undefined_risk(self):
        metrics, _ = decisions([self.rows[0]], [b.Score("intent", 1, 1)], None, 3)
        self.assertIsNone(metrics["risk"])
        self.assertEqual((metrics["cost"], metrics["coverage"]), (3, 0))

    def test_cross_split_scenario_and_duplicate_id(self):
        for field in ("id", "group"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                checked_splits([*self.rows[:-1], replace(
                    self.rows[-1], **{field: getattr(self.rows[0], field)})])

    def test_integer_capacity(self):
        self.assertEqual(slots(62, 45), 27)
        self.assertEqual(slots(68, 45), 30)
        for bad in (True, -1, 0.45, 101):
            with self.assertRaises(ValueError):
                slots(68, bad)

    def test_overflow_is_reported_not_rerouted(self):
        point = self.points["hybrid_gated", 45, 1]
        self.assertEqual(point["status"], "over_budget")
        self.assertEqual((point["test"]["review"], point["excess_reviews"]), (31, 1))
        self.assertEqual(point["test"]["routed"], 37)

    def test_drill_down_partitions_all_ids(self):
        test_ids = {r.id for r in self.rows if r.split == "test"}
        for point in evaluate(self.rows, (45,), (1,), True)["points"]:
            observed = []
            for bucket, ids in point["case_ids"].items():
                self.assertEqual(len(ids), point["test"][bucket])
                observed.extend(ids)
            self.assertCountEqual(observed, test_ids)


if __name__ == "__main__":
    unittest.main()
