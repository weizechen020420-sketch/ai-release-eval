"""Trace paired routing decisions and vary release budgets on the same cases."""
import argparse
from collections import defaultdict
import csv
from dataclasses import replace
import json
from pathlib import Path

from benchmark import evaluate_run
from benchmark_data import offline_fixture
from release_review import Case, MANUAL, Policy, gate_report, read_cases


STATES = ("correct", "wrong", "review")


def state(expected, action):
    if action == MANUAL:
        return "review"
    return "correct" if action == expected else "wrong"


def audit(cases):
    """Keep case IDs so each matrix cell can be reconciled to the input."""
    cases = sorted(cases, key=lambda c: c.case_id)
    policy = Policy()
    base = gate_report(cases, policy)
    cells = defaultdict(list)
    for c in cases:
        cells[state(c.expected, c.baseline), state(c.expected, c.candidate)].append(c.case_id)
    matrix = {a: {b: len(cells[a, b]) for b in STATES} for a in STATES}
    costs = {"correct": 0, "wrong": policy.wrong_cost, "review": policy.review_cost}
    delta = sum((costs[b] - costs[a]) * len(ids) for (a, b), ids in cells.items())
    if delta != base["paired_cost_delta"]:
        raise ValueError("transition costs do not match the release review")

    # Learn nothing from the held-out labels. Only change the review policy.
    grid = []
    for extra in (5, 6, 8):
        for errors in (0, 1, 2):
            settings = replace(policy, max_additional_reviews=extra,
                               max_new_errors_per_slice=errors)
            report = gate_report(cases, settings)
            grid.append({"max_extra_reviews": extra, "max_new_errors_per_slice": errors,
                         "decision": report["decision"], "findings": report["findings"]})
    return {
        "cases": len(cases), "cohort_sha256": base["cohort_sha256"],
        "default_decision": base["decision"], "cost_change": delta,
        "counts_by_baseline_then_candidate": matrix,
        "case_ids": {a: {b: cells[a, b] for b in STATES} for a in STATES},
        "policy_grid": grid,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path, nargs="?",
                        help="paired CSV from benchmark.py (defaults to the synthetic fixture)")
    args = parser.parse_args()
    try:
        if args.pairs:
            cases = read_cases(args.pairs)
        else:
            _, rows = evaluate_run(*offline_fixture())
            cases = [Case(**row) for row in rows]
        print(json.dumps(audit(cases), indent=2, ensure_ascii=False))
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
