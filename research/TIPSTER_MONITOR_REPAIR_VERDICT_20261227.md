# Job 4 corrected monitoring — 27 December 2026

**MONITOR ONLY / NO NEW V7 WEIGHTING.** Run [52029625749](https://github.com/Spankman/Monty-Racing/actions/runs/52029625749), job 160872680142 completed successfully; synthetic tests passed. Prereg repair 56ecce4dd73dd7eaff010a87a153497a0e73b1a2; exact workflow head 3a54d6e46dde7792802049e9945f23d043590191. 17–26 December 2026 completed prospective-monitoring archive only; no historical development 2020–22 or validation 2023, no sealed 2024–October 2026 access. No new paid calls, no fit, no merge, no activation.

792 unique candidates, 353 settled selections from 17/18 sources, all dispositions sum to 792. Prior 3 settled; repair recovered 350 net. Betfair Hub 258 tips on 249 races/6 dates: 84 wins (32.56%), A/E 1.079 (95% day-cluster interval 0.954–1.152), hypothetical ROI −16.18% (−26.88% to −8.21%); matched market 90 wins (34.88%), ROI −8.93% (−18.54% to +1.80%). GetYourTipsOut 42 selections/2 dates, six wins (14.29%), A/E 0.532, ROI −74.05%, market −23.33%; no CI. Flag both for continued monitoring; GetYourTipsOut negative signal is concerning, but not independent evidence for disabling or weighting. Neil Evans, Matt Reid and other small-sample positive returns are not admission evidence; highest isolated ROI may reflect one or two winners. No source has verified historical validation. Just Horse Racing had no qualifying settlements.

353 selections, 106 wins vs 129 market wins across overlapping source cohorts (not independent); pooled approximate ROI -20.92% vs -3.80% (from rounded source aggregates, not a strategy or independent test). Raw frozen V6 paired on 88 selections, all paired source rows from one date per source; no supported confidence ranges. Betfair Hub paired n=45 tip −39.11%, market −31.33%, V6 −46.89%; log loss V6 2.00891 vs market 2.00973, Brier 0.82689 vs 0.82841. GetYourTipsOut paired n=32 tip −70.63%, market −33.44%, V6 −44.38%; LL 1.98022 vs 1.97669, Brier 0.81294 vs 0.81325. Individual tip probability metrics not applicable. All intervals on qualifying source only, not paired differences or evidence of causality. Scheduled-start/observed-quote proxy, hypothetical $1 stakes no deductions/commission; no actual bets or fills.

Next: use retained daily prospective scorecard data to extend the exact matched ledger without additional paid calls; investigate archived V6 receipt pin coverage, source timestamps and certified roster mismatches without weakening checks. Do not repeat the same run or tune on descriptive monitoring. A future admission test requires independent chronological coverage, predeclared shrinkage and market/V6 comparison. No source weighting presently recommended.

Aggregate run output:
```json
{
  "candidate_dispositions": {
    "ambiguous_assessment": 1,
    "final_starter_name_mismatch": 23,
    "final_starter_number_mismatch": 72,
    "no_unique_certified_final_result": 34,
    "no_verified_forecast_venue_race": 114,
    "runner_number_name_mismatch": 16,
    "settled": 353,
    "tip_not_known_before_price_observation": 179
  },
  "date_range": [
    "2026-12-17",
    "2026-12-26"
  ],
  "diagnostics": {
    "forecast_incomplete_field_or_clock": 28,
    "forecast_not_verified_pre_scheduled_off": 9,
    "result_record_dead_heat": 13,
    "result_record_missing_explicit_finish": 16,
    "result_record_official_placing_conflict": 1,
    "result_record_uncertified_result_roster": 10
  },
  "historical_2020_23": "NOT_VERIFIED",
  "sealed_access": false,
  "source_candidates_not_settled": [
    "justhorseracing"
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
    "betdeluxe": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 2.16056,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 3,
        "roi": 1.13333,
        "strike": 0.66667,
        "wins": 2
      },
      "market_scores": {
        "brier": 0.70166,
        "ci95_logloss_brier": null,
        "log_loss": 1.40361
      },
      "paired_market_scores": null,
      "races": 3,
      "tips": {
        "ae": 1.08028,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 3,
        "roi": 0.16667,
        "strike": 0.33333,
        "wins": 1
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "betfair-hub": {
      "frozen_v6": {
        "ae": 0.74209,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 45,
        "roi": -0.46889,
        "strike": 0.22222,
        "wins": 10
      },
      "frozen_v6_scores": {
        "brier": 0.82689,
        "ci95_logloss_brier": null,
        "log_loss": 2.00891
      },
      "market": {
        "ae": 1.14524,
        "ci95_strike_ae_roi": [
          [
            0.31271,
            0.38547
          ],
          [
            1.03519,
            1.24922
          ],
          [
            -0.1854,
            0.01801
          ]
        ],
        "days": 6,
        "n": 258,
        "roi": -0.08934,
        "strike": 0.34884,
        "wins": 90
      },
      "market_scores": {
        "brier": 0.78728,
        "ci95_logloss_brier": [
          [
            1.72857,
            1.92446
          ],
          [
            0.76909,
            0.80714
          ]
        ],
        "log_loss": 1.83153
      },
      "paired_market_scores": {
        "brier": 0.82841,
        "ci95_logloss_brier": null,
        "log_loss": 2.00973
      },
      "races": 249,
      "tips": {
        "ae": 1.07908,
        "ci95_strike_ae_roi": [
          [
            0.28455,
            0.35345
          ],
          [
            0.95361,
            1.15241
          ],
          [
            -0.26881,
            -0.08211
          ]
        ],
        "days": 6,
        "n": 258,
        "roi": -0.16182,
        "strike": 0.32558,
        "wins": 84
      },
      "tipster_probability_scores": null,
      "v6_paired_market": {
        "ae": 0.88947,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 45,
        "roi": -0.31333,
        "strike": 0.26667,
        "wins": 12
      },
      "v6_paired_tips": {
        "ae": 0.82201,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 45,
        "roi": -0.39111,
        "strike": 0.24444,
        "wins": 11
      }
    },
    "getyourtipsout": {
      "frozen_v6": {
        "ae": 0.77558,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 32,
        "roi": -0.44375,
        "strike": 0.25,
        "wins": 8
      },
      "frozen_v6_scores": {
        "brier": 0.81294,
        "ci95_logloss_brier": null,
        "log_loss": 1.98022
      },
      "market": {
        "ae": 0.97756,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 42,
        "roi": -0.23333,
        "strike": 0.30952,
        "wins": 13
      },
      "market_scores": {
        "brier": 0.80467,
        "ci95_logloss_brier": null,
        "log_loss": 1.94697
      },
      "paired_market_scores": {
        "brier": 0.81325,
        "ci95_logloss_brier": null,
        "log_loss": 1.97669
      },
      "races": 42,
      "tips": {
        "ae": 0.53249,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 42,
        "roi": -0.74048,
        "strike": 0.14286,
        "wins": 6
      },
      "tipster_probability_scores": null,
      "v6_paired_market": {
        "ae": 0.87253,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 32,
        "roi": -0.33437,
        "strike": 0.28125,
        "wins": 9
      },
      "v6_paired_tips": {
        "ae": 0.57139,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 32,
        "roi": -0.70625,
        "strike": 0.15625,
        "wins": 5
      }
    },
    "racingnsw:neil-evans": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 1.80614,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": 0.325,
        "strike": 0.5,
        "wins": 2
      },
      "market_scores": {
        "brier": 0.76599,
        "ci95_logloss_brier": null,
        "log_loss": 1.85592
      },
      "paired_market_scores": null,
      "races": 4,
      "tips": {
        "ae": 2.48443,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": 1.025,
        "strike": 0.5,
        "wins": 2
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:ben-asgari": {
      "frozen_v6": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 1,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "frozen_v6_scores": {
        "brier": 0.91099,
        "ci95_logloss_brier": null,
        "log_loss": 2.39243
      },
      "market": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 1,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "market_scores": {
        "brier": 0.89743,
        "ci95_logloss_brier": null,
        "log_loss": 2.31875
      },
      "paired_market_scores": {
        "brier": 0.89743,
        "ci95_logloss_brier": null,
        "log_loss": 2.31875
      },
      "races": 1,
      "tips": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 1,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "tipster_probability_scores": null,
      "v6_paired_market": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 1,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "v6_paired_tips": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 1,
        "roi": -1,
        "strike": 0,
        "wins": 0
      }
    },
    "sen:brent-zerafa": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 1.08348,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 3,
        "roi": -0.23333,
        "strike": 0.33333,
        "wins": 1
      },
      "market_scores": {
        "brier": 0.59554,
        "ci95_logloss_brier": null,
        "log_loss": 1.20664
      },
      "paired_market_scores": null,
      "races": 2,
      "tips": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 3,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:cam-luke": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 2.29728,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 8,
        "roi": 0.95625,
        "strike": 0.75,
        "wins": 6
      },
      "market_scores": {
        "brier": 0.59,
        "ci95_logloss_brier": null,
        "log_loss": 1.20423
      },
      "paired_market_scores": null,
      "races": 8,
      "tips": {
        "ae": 1.97987,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 8,
        "roi": 0.525,
        "strike": 0.5,
        "wins": 4
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:campbell-brown": {
      "frozen_v6": {
        "ae": 0.63387,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": -0.4,
        "strike": 0.25,
        "wins": 1
      },
      "frozen_v6_scores": {
        "brier": 0.87845,
        "ci95_logloss_brier": null,
        "log_loss": 1.99125
      },
      "market": {
        "ae": 0.53039,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 5,
        "roi": -0.52,
        "strike": 0.2,
        "wins": 1
      },
      "market_scores": {
        "brier": 0.88691,
        "ci95_logloss_brier": null,
        "log_loss": 1.96266
      },
      "paired_market_scores": {
        "brier": 0.8994,
        "ci95_logloss_brier": null,
        "log_loss": 2.01609
      },
      "races": 5,
      "tips": {
        "ae": 0.56249,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 5,
        "roi": -0.52,
        "strike": 0.2,
        "wins": 1
      },
      "tipster_probability_scores": null,
      "v6_paired_market": {
        "ae": 0.63387,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": -0.4,
        "strike": 0.25,
        "wins": 1
      },
      "v6_paired_tips": {
        "ae": 0.68026,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": -0.4,
        "strike": 0.25,
        "wins": 1
      }
    },
    "sen:david-gately": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 2.84842,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 1.3,
        "strike": 1,
        "wins": 2
      },
      "market_scores": {
        "brier": 0.5072,
        "ci95_logloss_brier": null,
        "log_loss": 1.04677
      },
      "paired_market_scores": null,
      "races": 2,
      "tips": {
        "ae": 2.23621,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 0.15,
        "strike": 0.5,
        "wins": 1
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:david-taggart": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 1.33996,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 7,
        "roi": 0.25714,
        "strike": 0.42857,
        "wins": 3
      },
      "market_scores": {
        "brier": 0.7841,
        "ci95_logloss_brier": null,
        "log_loss": 1.76066
      },
      "paired_market_scores": null,
      "races": 7,
      "tips": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 7,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:matt-reid": {
      "frozen_v6": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "frozen_v6_scores": {
        "brier": 0.841,
        "ci95_logloss_brier": null,
        "log_loss": 1.8649
      },
      "market": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "market_scores": {
        "brier": 0.85591,
        "ci95_logloss_brier": null,
        "log_loss": 1.89027
      },
      "paired_market_scores": {
        "brier": 0.85591,
        "ci95_logloss_brier": null,
        "log_loss": 1.89027
      },
      "races": 2,
      "tips": {
        "ae": 1.79282,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 0.65,
        "strike": 0.5,
        "wins": 1
      },
      "tipster_probability_scores": null,
      "v6_paired_market": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "v6_paired_tips": {
        "ae": 1.79282,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 0.65,
        "strike": 0.5,
        "wins": 1
      }
    },
    "sen:mick-gannon": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 1.0953,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": -0.05,
        "strike": 0.5,
        "wins": 1
      },
      "market_scores": {
        "brier": 0.78636,
        "ci95_logloss_brier": null,
        "log_loss": 1.64706
      },
      "paired_market_scores": null,
      "races": 2,
      "tips": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:miles-pfitzner": {
      "frozen_v6": {
        "ae": 0.97927,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": -0.4,
        "strike": 0.25,
        "wins": 1
      },
      "frozen_v6_scores": {
        "brier": 0.79001,
        "ci95_logloss_brier": null,
        "log_loss": 1.77708
      },
      "market": {
        "ae": 1.57611,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 7,
        "roi": 0.08571,
        "strike": 0.42857,
        "wins": 3
      },
      "market_scores": {
        "brier": 0.74776,
        "ci95_logloss_brier": null,
        "log_loss": 1.68954
      },
      "paired_market_scores": {
        "brier": 0.77112,
        "ci95_logloss_brier": null,
        "log_loss": 1.72506
      },
      "races": 7,
      "tips": {
        "ae": 1.4132,
        "ci95_strike_ae_roi": null,
        "days": 2,
        "n": 7,
        "roi": -0.25714,
        "strike": 0.28571,
        "wins": 2
      },
      "tipster_probability_scores": null,
      "v6_paired_market": {
        "ae": 0.97927,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": -0.4,
        "strike": 0.25,
        "wins": 1
      },
      "v6_paired_tips": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 4,
        "roi": -1,
        "strike": 0,
        "wins": 0
      }
    },
    "sen:nick-noonan": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 4.31297,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 2.4,
        "strike": 1,
        "wins": 2
      },
      "market_scores": {
        "brier": 0.69108,
        "ci95_logloss_brier": null,
        "log_loss": 1.46908
      },
      "paired_market_scores": null,
      "races": 2,
      "tips": {
        "ae": 4.31297,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 2.4,
        "strike": 1,
        "wins": 2
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:sam-hyland": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 2.33771,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 0.9,
        "strike": 0.5,
        "wins": 1
      },
      "market_scores": {
        "brier": 0.76498,
        "ci95_logloss_brier": null,
        "log_loss": 1.63463
      },
      "paired_market_scores": null,
      "races": 2,
      "tips": {
        "ae": 2.40584,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 0.9,
        "strike": 0.5,
        "wins": 1
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:terry-leighton": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 1.90219,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 1.2,
        "strike": 0.5,
        "wins": 1
      },
      "market_scores": {
        "brier": 0.81081,
        "ci95_logloss_brier": null,
        "log_loss": 1.64157
      },
      "paired_market_scores": null,
      "races": 2,
      "tips": {
        "ae": 1.90219,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 2,
        "roi": 1.2,
        "strike": 0.5,
        "wins": 1
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    },
    "sen:travis-noonan": {
      "frozen_v6": null,
      "frozen_v6_scores": null,
      "market": {
        "ae": 1.03209,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 3,
        "roi": -0.16667,
        "strike": 0.33333,
        "wins": 1
      },
      "market_scores": {
        "brier": 0.77445,
        "ci95_logloss_brier": null,
        "log_loss": 1.79974
      },
      "paired_market_scores": null,
      "races": 3,
      "tips": {
        "ae": 0,
        "ci95_strike_ae_roi": null,
        "days": 1,
        "n": 3,
        "roi": -1,
        "strike": 0,
        "wins": 0
      },
      "tipster_probability_scores": null,
      "v6_paired_market": null,
      "v6_paired_tips": null
    }
  },
  "status": "DESCRIPTIVE_ONLY_NO_ADMISSION"
}
```
