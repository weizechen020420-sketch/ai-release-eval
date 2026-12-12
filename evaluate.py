"""Run the three offline evaluations and expose the individual failures."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import benchmark
from benchmark_data import offline_fixture
import logcheck
from procedures import HELD_OUT, PASSAGES
from release_review import Case, Policy, gate_report
import retrieval


ROOT = Path(__file__).resolve().parent


def compare():
    search = retrieval.evaluate()
    questions = {q.id: q.text for q in HELD_OUT}
    sources = {p.citation: p.text for p in PASSAGES}
    hits = search["methods"]["multilingual"]["decisions"]
    gaps = [
        dict(id=r["id"], question=questions[r["id"]], citation=r["citation"],
             excerpt=sources[r["citation"]])
        for r in hits if r["citation"] and r["expected"] is None
    ]
    tickets, source = offline_fixture()
    _, rows = benchmark.evaluate_run(tickets, source)
    texts = {t.id: t.text for t in tickets}
    routing = gate_report([Case(**r) for r in rows], Policy())
    new_errors = {k for s in routing["slices"].values() for k in s["new_wrong"]}
    routing["regressions"] = [
        dict(row, text=texts[row["case_id"]]) for row in rows if row["case_id"] in new_errors
    ]
    records = logcheck.evaluate(logcheck.load(ROOT / "log-cases.json"))
    counts = Counter(row["state"] for row in records.values())
    return {
        "scope": "Authored questions, synthetic tickets and simulated test summaries",
        "retrieval": {
            "held_out": {k: v["held_out"] for k, v in search["methods"].items()},
            "unsupported_citations": gaps,
        },
        "routing": routing,
        "logs": {"counts": dict(sorted(counts.items())), "cases": records},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check the saved decision report")
    parser.add_argument("--enforce", action="store_true", help="exit 1 on a routing hold")
    args = parser.parse_args()
    result = compare()
    if args.check:
        expected = json.loads((ROOT / "review.json").read_text(encoding="utf-8"))
        if result != expected:
            print("Review differs from review.json", file=sys.stderr)
            return 2
        print("Saved review reproduced.")
        print("Routing decision:", result["routing"]["decision"].upper())
        print("Unsupported citations:", [gap["id"] for gap in result["retrieval"]["unsupported_citations"]])
        print("Log checks:", result["logs"]["counts"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(args.enforce and result["routing"]["decision"] == "hold")


if __name__ == "__main__":
    sys.exit(main())
