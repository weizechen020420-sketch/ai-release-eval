# Agent tool calls and release review

## Replay of synthetic traces

The turn number marks the first error, or the last turn checked on a passing trace.

| Trace | Check | Turn | Reason |
| --- | --- | ---: | --- |
| compare-retest-to-previous | pass | 2 | verified |
| change-ear | pass | 2 | verified |
| recover-on-retry | pass | 1 | verified |
| no-prior-sample | pass | 1 | verified |
| missing-measurement | pass | 1 | verified |
| hand-off-after-timeouts | pass | 1 | verified |
| wrong-tool | fail | 2 | wrong_tool |
| forgot-run-change | fail | 2 | wrong_arguments |
| altered-tool-output | fail | 1 | result_mismatch |
| cited-other-ear | fail | 2 | citation_mismatch |
| guess-after-timeout | fail | 2 | handoff_required |
| boundary-misclassified | fail | 1 | verdict_mismatch |

[See the calls and final answers](trace-cases.json)

## Routing decision: HOLD

68 synthetic tickets across 37 scenario groups.

| Decision | Word | Hybrid |
| --- | ---: | ---: |
| Wrong queue | 22 | 17 |
| Human review | 25 | 31 |
| Cost points | 135 | 116 |

## Newly misrouted cases

| ID | Request | Expected | Previous | Candidate |
| --- | --- | --- | --- | --- |
| test/late_delivery/03/1 | My card was charged correctly. The clock I paid for hasn't arrived. | late_delivery | manual_review | duplicate_charge |
| test/late_delivery/03/2 | My card was charged correctly. The picture frame I paid for hasn't arrived. | late_delivery | manual_review | duplicate_charge |
| test/unsupported/11/1 | Write a thank-you note for our school orchestra. | manual_review | manual_review | refund_status |

## Error counts by category

| Category | Cases | New mistakes | Removed mistakes |
| --- | ---: | ---: | ---: |
| ambiguous | 6 | 0 | 0 |
| cross_mention | 16 | 2 | 2 |
| far_oos | 4 | 1 | 1 |
| in_scope | 31 | 0 | 4 |
| near_oos | 11 | 0 | 1 |

cross_mention exceeded the new-error budget.

## Retrieval by evidence availability

| Ranker | Correct / answerable | Cited / unsupported |
| --- | ---: | ---: |
| lexical | 6 / 20 | 0 / 10 |
| multilingual | 19 / 20 | 2 / 10 |

**e25** — Is a tax receipt valid as proof of residence?

> 补开发票：登录账单中心，在订单明细里选择下载电子发票。首次申请需要填写抬头和税号。已开的发票可以再次下载。 (invoice/v1/copy)

**e26** — Can my friend use my pickup code if we have different surnames?

> Collect a pickup order at the listed station using the collection code in Order detail. The station asks for the six digits from the code, then hands over the parcel. (pickup/v1/code)

## Citation threshold replay

These 30 cases were inspected before this sensitivity check.

| Calibration size | Score threshold | Correct / 20 | Unsupported / 10 | Penalty | Challenge errors / 6 unsupported |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 52 | 0.0000 | 19 | 2 | 17 | 5 |
| 60 | 7.9848 | 12 | 1 | 16 | 4 |

See [sensitivity.json](sensitivity.json) for individual cases.

## Structured summary verification

| Case | Outcome | Reason | Expected event if known |
| --- | --- | --- | --- |
| retest | accept | verified | a1 |
| right-ear | accept | verified | a2 |
| at-limit | accept | verified | b0 |
| over-limit | accept | verified | b1 |
| zero-is-valid | accept | verified | d0 |
| other-run | accept | verified | e0 |
| superseded | reject | stale_source | a1 |
| wrong-ear-same-value | reject | wrong_scope |  |
| wrong-run-same-value | reject | wrong_scope |  |
| wrong-side-label | reject | wrong_side |  |
| invented-cause | reject | unsupported_cause |  |
| wrong-number | reject | value_mismatch |  |
| wrong-status | reject | verdict_mismatch |  |
| equal-is-not-over | reject | verdict_mismatch |  |
| no-reading | review | reading_missing |  |
| fabricated-zero | reject | invented_reading |  |
| stale-valid-reading | reject | stale_source | c1 |
| absent-id | review | source_missing |  |
| unrecognized-claim | reject | invalid_schema |  |
| boolean-value | reject | invalid_schema |  |
| missing-source | reject | invalid_schema |  |
| numeric-string | reject | invalid_schema |  |
| empty-cause | reject | invalid_schema |  |
| insufficient-evidence | review | source_missing |  |

Source: [review.json](review.json). Run the tests and rebuild with `python3 verify.py`.

Routing cohort SHA-256: `f626ff53ee55c8a918ee17aeba02689f7df0676229d26f04aee032dda519e79c`
