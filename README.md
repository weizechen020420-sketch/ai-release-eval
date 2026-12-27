# Ticket routing and tool-call evaluation

On 68 held-out support tickets, adding character trigrams to a word model cut routing errors from **22 to 17**. Six more tickets went to manual review. None of the eight errors the new policy avoided became a correct automatic route.

The [release check](#2-ticket-routing) blocked the change. Two variants of a delivery complaint went to the duplicate-charge queue even though both said the charge was correct. The failure threshold for that group was one new error.

[Original bilingual brief (PDF, 50-test version)](Review.pdf) · [Inspect the failing cases](Results.md) · [Open the raw traces](trace-cases.json)

**[Download the demo and source (ZIP)](https://github.com/weizechen020420-sketch/ai-release-eval/archive/refs/heads/main.zip).** Extract the archive and open `Demo.html` in a browser. Switch between Chinese and English, step through a timeout and retry, or change the routing limit from one to two new errors. The demo recomputes decisions offline using saved cases.

The Python checks run offline with the Python standard library (3.10+). Requests, tool calls, manuals and device readings are synthetic.

## Reproduce the checks

```sh
python3 verify.py > local-review.md
diff -u Results.md local-review.md
```

The verifier runs 68 tests and checks the routing, [review capacity](#how-many-reviews-will-fit), retrieval, summary, calibration and trace snapshots. The report should match [Results.md](Results.md). A reproducible experiment can still reject a release.

## 1. Multi-turn tool calls

The earbud examples share cases and checks with [Device Evidence Lab](https://github.com/weizechen020420-sketch/device-evidence-lab#readme). Here the focus is whether a tool call uses the correct record when the conversation changes sides.

[The evaluator](trace_eval.py) replays 12 scripted traces with 18 turns and 20 calls against [source events](log-cases.json). It checks tool selection, run and ear arguments, recorded results, timeout handling, source IDs and the threshold decision. A reading equal to the limit passes. Missing readings require review.

Six control traces pass. Six contain distinct, deliberate faults. [The report](trace-results.json) identifies the first failing turn in each one. These fixtures test the checker itself. They cannot estimate a live model’s failure rate.

| Command | Expected behavior on the supplied examples |
| --- | --- |
| `python3 trace_eval.py --check` | Exit 0 when the six controls and six fault cases match the snapshot. |
| `python3 trace_eval.py --check --enforce` | Exit 1 because six traces contain deliberate faults. |
| `python3 evaluate.py --check` | Print HOLD and exit 0 when the saved routing review is reproduced. |
| `python3 evaluate.py --check --enforce` | Exit 1 because the candidate fails the routing policy. |

A snapshot mismatch exits 2. For continuous integration, use the two reproduction commands above as the test step. Reserve `--enforce` for a separate release decision on candidate data. This repository runs locally by default.

## 2. Ticket routing

I trained two centroid classifiers on 92 tickets across eight intents. The first uses TF-IDF word features. The second mixes the word score with a 35% character-trigram score. Both can abstain. I chose score and margin thresholds on 62 validation tickets, then compared decisions on 68 held-out tickets from 37 scenario groups.

| Held-out outcome | Word model | Hybrid | Change |
| --- | ---: | ---: | ---: |
| Correct automatic routes | 21 | 20 | -1 |
| Wrong automatic routes | 22 | 17 | -5 |
| Sent to a person | 25 | 31 | +6 |
| Review cost in points | 135 | 116 | -19 |

For this release decision, an incorrect route costs five points and a manual review costs one. At those weights the hybrid saves 19 points. It also automates one fewer ticket correctly. The 95% interval for the mean cost change spans -0.80 to +0.19 points per ticket after 2,000 resamples of scenario groups. The sign remains uncertain.

**Changes by ticket.** Eight old errors became manual reviews. Three former reviews became errors, and one correct automatic route moved to review. None of the eight old mistakes became a correct automatic route. Each model uses its own calibrated thresholds, so this comparison measures two routing policies, not the effect of trigrams alone.

**Release rule.** A category of at least five tickets may introduce at most one new misroute, even when it fixes others. The 16 tickets that mention more than one issue contain two new mistakes and two removed mistakes. Counting only net errors hides the regression. The two new mistakes are variants of one scenario, so I would collect fresh paraphrases before adjusting the threshold. A third new error falls in a four-ticket category below the size cutoff.

See the [paired release policy](release_review.py) and the [model comparison](benchmark-results.json). The two reports use different reference models and weights.

| Report | Comparator and cost | Scenario-group resamples |
| --- | --- | ---: |
| Benchmark | Each gated model vs forced word routing. An unsupported route costs 8 points, a wrong in-scope route 5 and a review 1. Calibration and test scoring use the same weights. | 400 |
| Release review | Hybrid vs word, both allowed to abstain. Any misroute costs 5 and a review 1. | 2,000 |

The benchmark interval measures savings relative to forced routing. The release interval measures candidate cost minus baseline cost. Only the latter informs this review.

```sh
python3 benchmark.py --output scores.json --decisions-csv pairs.csv
python3 release_review.py pairs.csv --html review.html
python3 release_review.py pairs.csv --max-new-errors-per-slice 2 --enforce
```

The last command varies a single limit for sensitivity analysis. The verdict changes to PASS without improving the model.

### Trace each ticket across the two policies

[Rebuild the transition table](routing_audit.py) with `python3 -B routing_audit.py`, or supply a paired CSV with `python3 -B routing_audit.py pairs.csv`. The JSON lists the case IDs behind each cell and the reasons for each release decision. The benchmark exporter now rejects paths that would overwrite its input or one of its other outputs.

| Word policy | Hybrid correct | Hybrid wrong | Hybrid review |
| --- | ---: | ---: | ---: |
| Correct | 20 | 0 | 1 |
| Wrong | 0 | 14 | 8 |
| Review | 0 | 3 | 22 |

The six extra manual reviews cost six points. Five fewer wrong routes save 25 points. The resulting 19-point saving depends on the chosen costs.

The [audit tests](test_routing_audit.py) keep all 68 decisions fixed while varying two limits. Only two of the nine combinations pass. Both allow two new errors per eligible category and at least six extra reviews. The default allows eight extra reviews and one new error, so the decision remains **HOLD**. These alternative budgets illustrate policy sensitivity. They provide no fresh evidence of model quality.

### How many reviews will fit?

**The hybrid used all 27 review slots on validation. On test it needed 31 slots when only 30 were available.** The original benchmark requires at least 55% automatic coverage on validation. This leaves 45% for review, rounded down to whole tickets for each split.

![Risk against automatic coverage, with the word model using 25 of 30 review slots and the hybrid using 31](capacity.svg)

| Policy | Validation reviews / slots | Test reviews / slots | Test coverage | Errors / automatic routes | Cost points |
| --- | ---: | ---: | ---: | ---: | ---: |
| Word | 26 / 27 | 25 / 30 | 63.2% | 22 / 43 (51.2%) | 153 |
| Hybrid | 27 / 27 | 31 / 30 | 54.4% | 17 / 37 (45.9%) | 131 |

Coverage counts automatic routes across all 68 test tickets. Risk counts mistakes among automatic routes only. When every ticket goes to a person, risk is undefined and the JSON returns `null`. This experiment uses the benchmark weights above. The hybrid's 131 points come from 12 wrong in-scope routes × 5, five unsupported routes × 8 and 31 manual reviews × 1.

[Rebuild the analysis](capacity.py) from the [authored tickets](benchmark_data.py) or inspect [all 252 settings](capacity.json). For each model, 21 budgets in five percentage point increments are crossed with six review prices (0, 1, 2, 3, 5 and 8 points). The chart shows distinct outcomes at one point per review. Several budgets can yield the same decision.

```sh
python3 capacity.py
python3 capacity.py --cap 45 --price 3 --ids --json
python3 capacity.py --all --json > capacity.json
python3 capacity.py --svg > capacity.svg
python3 capacity.py --check
```

Training uses the original 92 examples. For each budget and price, the script minimizes validation cost over the similarity and margin grid, including an option to review every ticket. Ties favor fewer unsupported routes, then more automation, then lower thresholds. The script flags infeasible budgets and freezes both policies before scoring test tickets. Excess reviews stay in the queue and count toward cost.

At a 50% budget and one point per review, the hybrid sends 44 tickets to 34 slots. Raising the review price to three points at the original 45% budget changes the selected thresholds and sends 28 tickets to 30 slots, with 20 errors in 40 automatic routes. These are sensitivity checks on the same synthetic cases. They cannot establish a staffing forecast or justify choosing thresholds from the test results. The release decision remains **HOLD**.

## 3. Evidence for bilingual support answers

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

### Would a stricter threshold prevent both false citations?

The original calibration set contains 35 answerable and 17 unsupported questions. All 52 decisions were correct, even at zero score and margin thresholds. The tie-break favors those lower thresholds. A passage still needs positive overlap and must pass a topic or term check. Matching a topic alone can admit passages that do not answer the question.

For a diagnostic follow-up I added eight unsupported, same-topic questions to calibration only. I fitted a second threshold with the same selection rule, then replayed the original 30 questions. They had already been inspected. This is a sensitivity check, not a fresh blind test. A separate 12-question exercise pairs an answerable question with a plausible unsupported follow-up for each of six topics.

| On the original 30 questions | Token overlap | BM25, original 52 | BM25, expanded 60 |
| --- | ---: | ---: | ---: |
| Correct citations out of 20 | 6 | 19 | 12 |
| Missed citations out of 20 | 14 | 1 | 8 |
| Citations without support out of 10 | 0 | 2 | 1 |
| Penalty points | 14 | 17 | 16 |

A missed citation costs 1 point, an incorrect source on an answerable question costs 5 and a citation on an unsupported question costs 8. The higher threshold (7.9848, rounded) dropped the invoice error e25, kept the pickup error e26 and lost seven good citations. In the six new pairs, both settings answered all six supported questions but cited sources for five and four of the six unsupported ones, respectively. Raising a relevance threshold cannot by itself establish that a passage supports the requested claim.

Run `python3 sensitivity.py` to reproduce the [per-question diagnostic](sensitivity.json). The [paired questions and calibration recipe](sensitivity.py) are separate from the original fixtures. The one-command review also checks this snapshot.

## 4. Check a fault summary against its source

[The verifier](logcheck.py) checks structured JSON against the latest measurement for the requested run and earbud. The request fixes the run and side independently of the proposed summary. Sequence numbers come from the test fixture. A current at the limit passes. Each reading carries its own limit.

In run A, sample a0 shows 17 mA on the left and sample a1 shows 9 mA after a retest. Reporting a failure at 17 mA is a faithful description of the old sample and a wrong answer about the current state. A matching value on the right also fails the citation check.

```sh
python3 logcheck.py
python3 logcheck.py log-cases.json --enforce
```

Out of 24 manually constructed summaries, the verifier accepts 6, rejects 15 and asks for review on 3. Missing readings and unknown source IDs warrant review. Unsupported diagnoses, stale evidence and malformed summary fields warrant rejection. The second command exits 1 by design. A malformed input file exits 2.

The checker evaluates a fixed set of fields. It cannot validate free-form prose, discover the real cause of a fault or estimate a language model's accuracy. [The tests](test_logcheck.py) also vary limits, reorder events and check duplicate IDs.
