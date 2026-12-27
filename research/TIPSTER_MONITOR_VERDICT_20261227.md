# Job 4 — tipster monitoring verdict (27 December 2026)

**INSUFFICIENT DATA / NO ADMISSION.** Run [52028662410](https://github.com/Spankman/Monty-Racing/actions/runs/52028662410), job 160869538276, completed successfully; synthetic checks passed. Preregistration 7f41178b467c6f818225ba362a625c018f992f6e; workflow head 1b88dade1f9f0675d3d0f526c3b2384e19174189. 17–26 December descriptive monitoring only; 2020–23 historical coverage not verified, 2024–October 2026 sealed period not accessed. No fitting, no V6/V7 or production change, no paid calls, no merge.

- 792 unique candidate tips across 18 source labels; 3 settled tips across 3 races on 2 dates, all Betfair Hub. Candidate exclusions: 458 incomplete/different final result roster, 317 no exact preassessment tip match, 14 missing final result identity. Separately: 27 incomplete forecast fields and 3 excluded result records (not additive candidate counts).
- Betfair Hub: 1/3 wins, strike 33.33%, A/E 1.03705, hypothetical assessment-price ROI -23.333%; market shortest pick identical metrics. Market log loss 1.85323, multiclass Brier 0.75241. No confidence ranges (only two dates, prereg minimum five), no eligible explicit pure frozen V6 comparator, tipster probability scores not applicable. No statistically supported advantage or disadvantage can be inferred.
- Other 17 source labels have zero qualifying settled tips, not zero strike or ROI. No individual tipster weighting/ranking recommendation.
- Next: audit the 458 field mismatches by aggregate reason (missing starters/nonfinishers, number/name identity, scratches, incomplete result shape), and the 317 match failures by timestamp/identity/coverage. Only use independently verified completed rosters and preassessment timestamps, not relax gates or infer missing fields. Keep retrospective historical tip study blocked until genuine timestamped 2020–22 and 2023 coverage exists. Descriptive December monitoring remains separate; no admission from it.

Aggregate run output:
```json
{
  "date_range": [
    "2026-12-17",
    "2026-12-26"
  ],
  "excluded": {
    "forecast_incomplete_field": 27,
    "incomplete_or_different_result_roster": 458,
    "no_exact_preassessment_tip_match": 317,
    "no_final_result_identity": 14,
    "result_excluded": 3
  },
  "historical_2020_23": "NOT_VERIFIED",
  "sealed_access": false,
  "source_candidates_not_settled": [
    "betdeluxe",
    "getyourtipsout",
    "justhorseracing",
    "racingnsw:neil-evans",
    "sen:ben-asgari",
    "sen:brent-zerafa",
    "sen:cam-luke",
    "sen:campbell-brown",
    "sen:david-gately",
    "sen:david-taggart",
    "sen:matt-reid",
    "sen:mick-gannon",
    "sen:miles-pfitzner",
    "sen:nick-noonan",
    "sen:sam-hyland",
    "sen:terry-leighton",
    "sen:travis-noonan"
  ],
  "source_tip_candidates": {
    "betdeluxe": 10,
    "betfair-hub": 573,
    "getyourtipsout": 111,
    "justhorseracing": 16,
    "racingnsw:neil-evans": 8,
    "sen:ben-asgari": 3,
    "sen:brent-zerafa": 4,
    "sen:cam-luke": 13,
    "sen:campbell-brown": 6,
    "sen:david-gately": 3,
    "sen:david-taggart": 9,
    "sen:matt-reid": 3,
    "sen:mick-gannon": 2,
    "sen:miles-pfitzner": 14,
    "sen:nick-noonan": 5,
    "sen:sam-hyland": 3,
    "sen:terry-leighton": 4,
    "sen:travis-noonan": 5
  },
  "sources": {
    "betfair-hub": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 1.03705,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 3,
        "roi": -0.23333,
        "strike": 0.33333,
        "wins": 1
      },
      "market_scores": {
        "brier": 0.75241,
        "log_loss": 1.85323
      },
      "paired_market_scores": null,
      "races": 3,
      "tips": {
        "ae": 1.03705,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 3,
        "roi": -0.23333,
        "strike": 0.33333,
        "wins": 1
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    }
  },
  "status": "DESCRIPTIVE_ONLY_NO_ADMISSION"
}
```
