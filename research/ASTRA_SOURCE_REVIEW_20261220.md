# Alternative evidence review • 20 December 2026

Work only. Research branch. No provider captures, sign-ups, downloads of new race data, target results or inference. [Previous coverage](https://github.com/Spankman/Monty-Racing/actions/runs/50587094929) remains insufficient. The two-start identity ceiling is 2,903 fields on 741 dates, before checking official completed starts and independently verified place markets. B2 still requires short histories to dominate B4 attrition under the [supplement](PREREG_ASTRA_20261220.md). That condition has not been established.

## Betfair • conditional lead

The [Australian guide](https://www.betfair.com.au/hub/education/how-to-model/historical-data-sources/) describes a free Basic tier. The [Australian historical portal](https://historicdata.betfair.com.au/) covers the period. The [feed specification](https://historicdata.betfair.com/files/Betfair-Historical-Data-Feed-Specification.pdf) documents marketDefinition.numberOfWinners. The [developer free package FAQ](https://support.developer.betfair.com/hc/en-us/articles/31953038006556-What-free-historical-data-packages-are-available) does not itself guarantee the requested AU horse PLACE files for 2020–22. Confirm the package contents and zero price on the account before any acquisition. No order placed.

The [Exchange rules](https://www.betfair.com.au/AUS_NZL/aboutUs/Rules.and.Regulations) fix places when loaded despite later non-runners. Do not infer from field size, dividends or three positive flags. Match exact PLACE_MARKET_ID as text. The synthetic-only [validator](astra_place_terms.py) expects previously verified event date, actual off time and complete pre-off definitions stripped to an allowlist. It rejects contradictory terms, mismatched active selections and in-play records. Actual settlement, completion, scratchings, unresolved heats and voids still require separate prior-only checks. No market definition data acquired or admitted.

## Official ranks • no national free bulk source verified

* [Racing Australia](https://www.racingaustralia.horse/AboutUs/Research.aspx) maintains official material. Its [terms](https://www.racingaustralia.horse/AboutUs/TermsOfUse.aspx) exclude automated scraping. An expressly permitted research export is a lead with unknown price. No contact or scraping.
* [Racing Queensland](https://www.racingqueensland.com.au/rq-open-data-web-services.pdf) documents meetings, fields and horses, but no verified national finishing order. [Sectionals](https://www.racingqueensland.com.au/industry/thoroughbred/thoroughbred-sectionals) can include intermediate running positions. A generic Rank cannot establish an official finishing position. Even full recovery limited to late 2022 cannot meet 500 fields from that year's four-start ceiling of 120.
* [PuntersEdge public releases](https://puntersedge.online/datasets) have a licence and a position field but no verified 2020–22 coverage. [Kaggle candidate](https://www.kaggle.com/datasets/hassankamran011/historic-australian-horse-racing-dataset) lacks verified date coverage, provenance, permission and completeness in the accessible metadata. No target data opened.

## Structural diagnostic only

[Code](https://github.com/Spankman/Monty-Racing/commit/b99ef54e35e9e3848bcee5092503daa5d886c81d) passed 118 synthetic tests on each of seeds 17 and 991. Use 31 literal paths and frozen digests at factor-research 8c61da725b0c6c57b2dee95b88b7f062f893dcbf. Only count XML tag contexts in fixed categories. No character data handler or extraction of attributes, names, positions or times. Report rejected members separately. Reconcile against 18,878 Rank occurrences in the previous parser, allowing different treatment of malformed files, skipped subtrees and attributes. Tag context alone cannot authorise an official rank. No change to eligibility or the sealed periods.


### Work • Betfair BASIC access review • 20 December 2026

The [Australian historical portal](https://historicdata.betfair.com.au/) quoted £0.00 total for Horse Racing BASIC, January 2020 through December 2022, 2,366 MB and 731,450 markets. Observed in the unsigned public selection before Purchase. These are whole-package figures. AU PLACE availability by month, existing account entitlements and matched count remain unverified. No order, terms acceptance or download.

The [feed specification](https://historicdata.betfair.com/files/Betfair-Historical-Data-Feed-Specification.pdf) lists marketDefinition.numberOfWinners under all pricing plans. The [Australian guide](https://betfair-datascientists.github.io/data/usingHistoricDataSite/) explains the account and My Data filters. The portal restricts use to personal internal purposes and prohibits onward distribution without written agreement. Keep raw files private under owner control, check permitted processing before use.

Next verify existing My Data entitlements before any authorised free acquisition. Check AU horse PLACE market file counts month by month using metadata only. Validate a private pre-off-only projection by exact market ID, country, date, roster and stable three-place terms before any B4/B2 eligibility change. Terms cannot certify a completed start. Original B2 contingency, 500/60 and outcome approval gates stand. No workflow, outcomes, production change or expenditure.
