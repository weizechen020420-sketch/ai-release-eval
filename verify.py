"""Reproduce the saved evidence, run the test suite and print a review as Markdown."""
from pathlib import Path
import os
import subprocess
import sys

from evaluate import compare
from logcheck import load


ROOT = Path(__file__).resolve().parent


def render(result):
    gate = result["routing"]
    before, after = gate["baseline"], gate["candidate"]
    table = [
        "# Routing decision: " + gate["decision"].upper(),
        "",
        f'{gate["cases"]} synthetic tickets across {gate["groups"]} scenario groups.',
        "",
        "| Decision | Word | Hybrid |",
        "| --- | ---: | ---: |",
        f'| Wrong queue | {before["wrong_auto"]} | {after["wrong_auto"]} |',
        f'| Human review | {before["manual"]} | {after["manual"]} |',
        f'| Cost points | {before["total_cost"]} | {after["total_cost"]} |',
        "",
        "## Newly misrouted cases",
        "",
        "| ID | Request | Expected | Previous | Candidate |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in gate["regressions"]:
        table.append("| {case_id} | {text} | {expected} | {baseline} | {candidate} |".format(**item))
    table += ["", "## Error counts by category", "",
              "| Category | Cases | New mistakes | Removed mistakes |", "| --- | ---: | ---: | ---: |"]
    for key, details in gate["slices"].items():
        table.append(f'| {key} | {details["cases"]} | {len(details["new_wrong"])} | '
                     f'{len(details["removed_wrong"])} |')
    table.extend(["", *gate["findings"], "", "## Retrieval by evidence availability", "",
                  "| Ranker | Correct / answerable | Cited / unsupported |", "| --- | ---: | ---: |"])
    for k, m in result["retrieval"]["held_out"].items():
        table.append(f'| {k} | {m["correct_citations"]} / {m["answerable"]} | '
                     f'{m["unsupported_citations"]} / {m["total"] - m["answerable"]} |')
    for item in result["retrieval"]["unsupported_citations"]:
        table.extend(["", "**{id}** — {question}".format(**item), "",
                      "> {excerpt} ({citation})".format(**item)])
    table += ["", "## Structured summary verification", "",
              "| Case | Outcome | Reason | Expected event if known |", "| --- | --- | --- | --- |"]
    for name, r in result["logs"]["cases"].items():
        table.append(f'| {name} | {r["state"]} | {r["reason"]} | {r["expected_source"]} |')
    table += ["", "Source: [review.json](review.json). Run the tests and rebuild with "
              + chr(96) + "python3 verify.py" + chr(96) + ".",
              "", "Routing cohort SHA-256: " + chr(96) + gate["cohort_sha256"] + chr(96)]
    return "\n".join(table)


def main():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-v"],
                           cwd=ROOT, env=env, stdout=sys.stderr)
    if tests.returncode:
        return tests.returncode
    result = compare()
    if result != load(ROOT / "review.json"):
        print("Snapshot mismatch. Inspect python3 evaluate.py before updating.", file=sys.stderr)
        return 2
    print(render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
