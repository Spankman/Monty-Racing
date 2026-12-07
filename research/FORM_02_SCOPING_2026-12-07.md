# FORM-02 scoping · 7 December 2026

Scope: Work #560 and revised owner strategy #559 comment 7467334161. FORM-01 development is complete; no demonstrated BSP uplift. This is an inventory and a proposed hook for Cody, before fitting or prospective outcome access.

## Retained coverage

[Actions audit](https://github.com/Spankman/Monty-Racing/actions/runs/47808839839) decrypted 125 pinned, hash-verified CMS files dated 1 August–3 December 2026. The archive head was `be288c1d6e02cfce418fe2c1f85811fd73962634`. Only aggregate counts left Actions. No result labels were used and no post-cutoff archive files were opened. The latest retained file at the inspected head was 3 December. Historical records are settled-field metadata, not authenticated as-of features.

| Metadata | Starter rows with field | Races with at least one | Complete flagged fields* |
| --- | ---: | ---: | ---: |
| Jockey | 48,060 | 5,037 | 5,036 |
| Trainer | 48,061 | 5,037 | 5,037 |
| Runner last 600 m | 19,888 | 2,120 | 2,120 |
| All three | 19,887 | 2,120 | 2,119 |
| Gear in checked runner fields | 0 | 0 | 0 |

Denominator: 5,182 unique dated AU thoroughbred race records, 5,037 with explicit starter rows, 48,061 starters. *Provider field marked complete, two or more status=ran starters, full feature presence for those starters and no unknown runner status. This does not verify active field at the decision cutoff. A valid sectional for counting is a finite positive numeric runner last_600m_s, without a claim about accuracy or provenance. Jump/flat classification and connection identity coverage are not certified by this count.

### Additions in the four latest fully archived weeks

| Brisbane week starting | Complete connections races | Connections runner rows | Complete joint races | Joint runner rows |
| --- | ---: | ---: | ---: | ---: |
| 2 Nov | 371 | 3,478 | 247 | 2,302 |
| 9 Nov | 353 | 3,328 | 246 | 2,264 |
| 16 Nov | 334 | 3,289 | 215 | 2,139 |
| 23 Nov | 311 | 2,959 | 215 | 2,040 |
| Mean | 342.25 | 3,263.5 | 230.75 | 2,186.25 |

The partial week 30 Nov–3 Dec added 134 complete connections races and 108 joint races. This describes archive accrual, not verified scheduled collector throughput. The 4 Dec approval carried into [PRICE-01](PRICE_INTELLIGENCE_PREREGISTRATION.md) caps the existing results collector at **20 credits/week**. At 2 credits per 50-row request, that is at most 10 requests/week, up to 500 rows only with full pages; pagination, retries and day gaps reduce coverage. Historic accrual does not prove the current cap reproduces it. No separate FORM-02 collection, budget increase or new supplier proposed. Audit cost A$0 and zero provider calls.

## Minimum sample and timing

Use paired race log loss (same race, same field, same price vintage) as the primary endpoint. Runners within a race do not yield independent winner observations. For planning only, detecting 0.001 nats/race with 80% power at two-sided 5% and a day-cluster design effect of 1.7 requires about 1,334 races if the paired per-race SD is 0.01 and 5,331 if it is 0.02. Neither variance is measured here. Ask Cody to set a fixed horizon using development-only paired day variability, with a provisional planning target of ~3,000 eligible races over ≥12 racing weeks. At the historical joint pace ~231/week this gives ~13 weeks after lock even if all match, or ~26 weeks at 50% admitted. The connections-only ~342/week upper-rate estimate would reach 3,000 in ~9 weeks, still subject to the ≥12-week time floor. These are conditional projections. Sectional history, authenticated bookings, complete fields, same-time quotes, and spending constraints can extend them; a calendar pass alone cannot establish readiness.

## Proposed scope for Cody's frozen hook

1. Connections block: declared jockey and trainer identifiers and versioned booking/changes, 28/90-day lagged win/place counts with frozen shrinkage/minimums, jockey switch relative to the previous booking using only as-of non-market form. Defer connection pairs unless development support justifies them before freeze.
2. Sectionals block: normalized prior **runner** last-600m speed by distance, venue and going from earlier timestamped results, with recency, reliability and missingness controls. Race-level sectionals are a different feature. Same-race sectionals never enter scoring.
3. Gear block: only verified time-stamped changes from a permitted pre-race declaration and authoritative codes. Leave missing until sourced; the current checked settlement fields supply no gear entries.
4. Lock an independently constructed form-only score and one form-plus-market primary comparison against a separately recalibrated, same-time, de-margined market benchmark. Record immutable pre-jump field, cutoff price, feature provenance, code/model hash and predictions. Preserve the market-blind ban on prior-odds-derived features. Keep all candidate arms on the same eligible race set. Cody owns the pre-outcome freeze, prospective dates, paired racing-day clustering, Brier/calibration and any Holm-controlled secondary blocks. ROI/CLV require compatible executable prices and settlements, with BSP shown only as a retrospective reference. No optional look, post-freeze tuning or outcome access by Work.

**DONE — coverage and scoping. BLOCKED for prospective evaluation** pending a compatible decision-time join, fixed candidature and threshold, prospective designation and sufficient sample. V6 frozen, no production change.
