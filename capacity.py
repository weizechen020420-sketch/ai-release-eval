"""Reprice manual triage on validation data and audit frozen gates on test tickets."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from benchmark import (Costs, REVIEW, choices, operating_metrics, score_ticket,
                       train_models, validate_splits)
from benchmark_data import OOS, offline_fixture


NAMES = ("word_gated", "hybrid_gated")
CAPS = tuple(range(0, 101, 5))
PRICES = (0, 1, 2, 3, 5, 8)


def checked_splits(rows):
    groups, ids = {}, set()
    for row in rows:
        if not row.id or row.id in ids:
            raise ValueError("missing or duplicate case ID")
        ids.add(row.id)
        if not row.group or groups.setdefault(row.group, row.split) != row.split:
            raise ValueError("missing or cross-split scenario group")
    return validate_splits(rows)


def slots(total, cap):
    if type(cap) is not int or not 0 <= cap <= 100:
        raise ValueError("expected an integer review budget between 0 and 100")
    return total * cap // 100


def action(gate, score):
    return REVIEW if gate is None else gate.decide(score)


def decisions(rows, scores, gate, price):
    """Keep each ticket in exactly one bucket. Unsupported auto-routes are errors."""
    if not rows or len(rows) != len(scores):
        raise ValueError("one score per ticket is required")
    buckets = {key: [] for key in ("correct", "wrong", "unsupported", "review")}
    for row, score in zip(rows, scores):
        route = action(gate, score)
        if route == REVIEW:
            key = "review"
        elif row.label == OOS:
            key = "unsupported"
        else:
            key = "correct" if row.label == route else "wrong"
        buckets[key].append(row.id)
    counts = {key: len(value) for key, value in buckets.items()}
    routed = len(rows) - counts["review"]
    errors = counts["wrong"] + counts["unsupported"]
    return dict(**counts, routed=routed, coverage=round(routed / len(rows), 6),
                risk=round(errors / routed, 6) if routed else None,
                cost=counts["wrong"] * 5 + counts["unsupported"] * 8 +
                counts["review"] * price), buckets


def calibrate(validation, scores, caps, prices):
    """No test rows, scores or labels are accepted by the selector."""
    if not validation or len(validation) != len(scores) or any(
            row.split != "validation" for row in validation):
        raise ValueError("expected scored validation rows only")
    # Evaluate the benchmark's grid once. Reprice only the manual-review component.
    costs = Costs(manual_review=0)
    grid = choices(validation, scores, costs)
    grid.append((None, operating_metrics(validation, [REVIEW] * len(scores), costs)))
    policies = {}
    for price in prices:
        if type(price) is not int or price < 0:
            raise ValueError("expected a nonnegative integer review price")

        def rank(pair):
            gate, stats = pair
            return (stats["cost_points"] + price * stats["reviewed"],
                    stats["out_of_scope_routed"], -stats["routed"],
                    (gate.min_similarity, gate.min_margin) if gate else (2, 2))

        for cap in caps:
            limit = slots(len(validation), cap)
            eligible = [pair for pair in grid if pair[1]["reviewed"] <= limit]
            if eligible:
                gate, _ = min(eligible, key=rank)
                policies[price, cap] = gate
    return policies


def evaluate(rows, caps=CAPS, prices=PRICES, include_ids=False):
    splits = checked_splits(rows)
    validation, test = splits["validation"], splits["test"]
    models = train_models(splits)
    val_scores = list(zip(*(score_ticket(row.text, *models) for row in validation)))
    frozen = [calibrate(validation, scores, caps, prices) for scores in val_scores]
    test_scores = list(zip(*(score_ticket(row.text, *models) for row in test)))
    points = []
    for price in prices:
        for cap in caps:
            for i, name in enumerate(NAMES):
                row = dict(model=name, price=price, cap_pct=cap,
                           validation_slots=slots(len(validation), cap),
                           test_slots=slots(len(test), cap))
                points.append(row)
                if (price, cap) not in frozen[i]:
                    row["status"] = "infeasible_on_validation"
                    continue
                gate = frozen[i][price, cap]
                fitted, _ = decisions(validation, val_scores[i], gate, price)
                heldout, ids = decisions(test, test_scores[i], gate, price)
                overflow = max(0, heldout["review"] - row["test_slots"])
                row.update(status="over_budget" if overflow else "within_budget",
                           gate=asdict(gate) if gate else "review_all", validation=fitted,
                           test=heldout, excess_reviews=overflow)
                if include_ids:
                    row["case_ids"] = ids
    return dict(data="authored support tickets", sizes={k: len(v) for k, v in splits.items()},
                wrong_cost=5, unsupported_cost=8, points=points)


def as_table(data):
    yield "Gate        Cap  Price  Val load  Test load  Excess  Test cover     Risk    Cost"
    for p in data["points"]:
        prefix = f'{p["model"]:<12}{p["cap_pct"]:>3}% {p["price"]:>5}'
        if "test" not in p:
            yield prefix + "  infeasible on validation"
            continue
        t = p["test"]
        val = f'{p["validation"]["review"]}/{p["validation_slots"]}'
        load = f'{t["review"]}/{p["test_slots"]}'
        risk = "n/a" if t["risk"] is None else f'{t["risk"]:.1%}'
        yield (f'{prefix}  {val:>8}  {load:>9}  {p["excess_reviews"]:>6}'
               f'     {t["coverage"]:>7.1%}  {risk:>7}  {t["cost"]:>6}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cap", type=int, choices=range(101), metavar="PERCENT",
                        help="maximum validation share for review, whole percent (default 45)")
    parser.add_argument("--price", type=int, metavar="POINTS",
                        help="manual cost per ticket, whole points (default 1)")
    parser.add_argument("--all", action="store_true", help="all 21 budgets and six prices")
    parser.add_argument("--ids", action="store_true", help="add case IDs to the JSON output")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="print JSON")
    output.add_argument("--svg", action="store_true", help="rebuild the fixed README chart")
    output.add_argument("--check", action="store_true", help="compare the published chart and JSON")
    args = parser.parse_args(argv)
    if args.price is not None and args.price < 0:
        parser.error("price must be nonnegative")
    if (args.all or args.svg or args.check) and (args.cap is not None or args.price is not None):
        parser.error("single-point parameters require single-point mode")
    if args.ids and not args.json:
        parser.error("--ids requires --json")
    full = args.all or args.svg or args.check
    rows, _ = offline_fixture()
    data = evaluate(rows, CAPS if full else (45 if args.cap is None else args.cap,),
                    PRICES if full else (1 if args.price is None else args.price,), args.ids)
    if args.svg or args.check:
        from capacity_plot import render
        picture = render(data)
        if args.svg:
            print(picture, end="")
            return 0
        root = Path(__file__).resolve().parent
        for file, content in (("capacity.svg", picture),
                              ("capacity.json", json.dumps(data, indent=2) + "\n")):
            if (root / file).read_bytes() != content.encode("utf-8"):
                print(f"Mismatch in {file}", file=sys.stderr)
                return 1
        print(f'PASS | {len(data["points"])} policy settings and chart reproduced')
    elif args.json:
        print(json.dumps(data, indent=2))
    else:
        print("\n".join(as_table(data)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
