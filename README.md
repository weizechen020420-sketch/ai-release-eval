# AI release evaluation

**Would you ship a ticket classifier that makes five fewer mistakes?** I would hold this version. Two customers who said they were charged correctly now go to the duplicate-charge queue. Both are asking about a late delivery.

[Read the two-page review in English or Chinese](Review.pdf) · [Inspect the failing cases](Results.md) · [Check a structured log summary](log-cases.json)

All examples run offline with the Python standard library. The support requests, manuals and device readings are synthetic. The checks measure behavior on these fixtures only.

## Reproduce the decision

From the repository root, with Python 3.10 or later, run the following commands.

```sh
python3 -m unittest discover -v
python3 evaluate.py --check
```

The first command runs 40 tests. The second rebuilds [review.json](review.json) in memory and compares it with the saved report. A successful reproduction prints **HOLD** and exits 0. Add the flag `--enforce` to exit 1 when the routing policy blocks release. A mismatched snapshot exits 2. The other two experiments are diagnostics and do not change that release decision.

To run the suite and publish a Markdown table to standard output in one step, use `python3 verify.py > local-review.md`. Compare that file with [the saved review](Results.md).

## 1. Ticket routing

I trained two centroid classifiers on 92 tickets across eight intents. The first uses TF-IDF word features. The second mixes the word score with a 35% character-trigram score. Both can abstain. I chose score and margin thresholds on 62 validation tickets, then compared decisions on 68 held-out tickets from 37 scenario groups.

| Held-out outcome | Word model | Hybrid | Change |
| --- | ---: | ---: | ---: |
| Correct automatic routes | 21 | 20 | -1 |
| Wrong automatic routes | 22 | 17 | -5 |
| Sent to a person | 25 | 31 | +6 |
| Review cost in points | 135 | 116 | -19 |

For this release decision, an incorrect route costs five points and a manual review costs one. At those weights the hybrid saves 19 points. It also automates one fewer ticket correctly. The 95% interval for the mean cost change spans -0.80 to +0.19 points per ticket after 2,000 resamples of scenario groups. The sign remains uncertain.

**Why hold?** A category of at least five tickets may introduce at most one new misroute, even when it fixes others. The 16 tickets that mention more than one issue contain two new mistakes and two removed mistakes. Counting only net errors hides the regression. The two new mistakes are variants of one scenario, so I would collect fresh paraphrases before adjusting the threshold. A third new error falls in a four-ticket category below the size cutoff.

See the [paired release policy](release_review.py) and the [model comparison](benchmark-results.json). During threshold selection only, an unsupported automatic route costs eight points, a wrong in-scope route five and a review one. These separate objectives explain why the benchmark and release costs differ.

```sh
python3 benchmark.py --output scores.json --decisions-csv pairs.csv
python3 release_review.py pairs.csv --html review.html
python3 release_review.py pairs.csv --max-new-errors-per-slice 2 --enforce
```

The last command varies a single limit for sensitivity analysis. The verdict changes to PASS without improving the model.

## 2. Evidence for bilingual support answers

[The retriever](retrieval.py) selects the effective manual revision for the query date, then checks the reader's role before ranking. An older public paragraph cannot reappear after the revision becomes staff-only. I calibrated the acceptance thresholds on 52 questions and evaluated a separate 30.

| Result | Token overlap | BM25 with bilingual aliases |
| --- | ---: | ---: |
| Correct source among 20 answerable questions | 6 | 19 |
| Source cited among 10 unsupported questions | 0 | 2 |
| Expected source in top three, out of 20 | 10 | 20 |

For question **e25** the system finds instructions for downloading an invoice. Those instructions say nothing about whether it proves residence. For **e26** a pickup code is relevant, but the instructions never say a friend may use it. These are citation decisions at the retrieval stage of a RAG system. There is no generative answer model in this test.

```sh
python3 retrieval.py --query "Is a tax receipt valid as proof of residence?"
python3 retrieval.py --query "账单中心还能再打印已经开的发票吗"
```

[See the test questions](procedures.py) and [per-question citations](retrieval-results.json).

## 3. Check a fault summary against its source

[The verifier](logcheck.py) checks structured JSON against the latest measurement for the requested run and earbud. The request fixes the run and side independently of the proposed summary. Sequence numbers come from the test fixture. A current at the limit passes. Each reading carries its own limit.

In run A, sample a0 shows 17 mA on the left and sample a1 shows 9 mA after a retest. Reporting a failure at 17 mA is a faithful description of the old sample and a wrong answer about the current state. A matching value on the right also fails the citation check.

```sh
python3 logcheck.py
python3 logcheck.py log-cases.json --enforce
```

Out of 24 manually constructed summaries, the verifier accepts 6, rejects 15 and asks for review on 3. Missing readings and unknown source IDs warrant review. Unsupported diagnoses, stale evidence and malformed summary fields warrant rejection. The second command exits 1 by design. A malformed input file exits 2.

The checker evaluates a fixed set of fields. It cannot validate free-form prose, discover the real cause of a fault or estimate a language model's accuracy. [The tests](test_logcheck.py) also vary limits, reorder events and check duplicate IDs.
