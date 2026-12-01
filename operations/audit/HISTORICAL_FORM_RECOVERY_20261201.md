# Historical form and settlement recovery · 1 December 2026

## Recovered evidence

Downloaded and checksum-verified **PuntersEdge Australian racing closing-line sample (puntersedge.online), September 2026, revision 2026-09.3, CC BY 4.0**. The provider's original CSV.gz is retained under Monty Racing. It is a free published download, separate from API rights and quotas. No key, credits or paid services used.

- 234,230 source rows. AU thoroughbreds contribute 55,420 bookmaker/runner rows. Four runner keys disagreed on saddlecloth across books, so quarantine all three affected races. The retained sample has 55,312 bookmaker/runner rows, 12,398 race runners and 1,280 race IDs. These are observed records, without independent national coverage claims.
- 1,149 races have a contiguous unique finishing order among the observed runners, including 643 from 14 September onward. Position is absent for 173 observed runners. The provider documented partial placements before 14 September and exclusions for stale or scratched rows. Contiguity alone is not official starter completeness. Keep dead heats, non-finishers and scratchings explicit and independently reconcile before settlement.
- 120 races have at least one named bookmaker covering the observed runner union, with all its last-price observations timestamped 60–300 seconds before the advertised jump. Of these, 117 also have earlier provider baseline observations and one ranked winner. These are candidates for timestamped market research, not certified executable snapshots. Last-before-jump data cannot supply a missing T−60 observation. Compare opening-window versus later prices at one predeclared cutoff, retain source clocks per runner, and audit selection bias from the provider's final/coverage filters. Do not use post-cutoff closes as inputs.
- September alone yields only 18 runner records with at least three earlier-day runs and none with five; 14 name references have multiple entries on a day. `horse_ref` is a name-derived alias, not a registry ID. Do not force history, market or field joins.
- Manual cross-source spot check: Doomben R1, 30 September 2026. The Racing Queensland sectional PDF lists nine runners and the observed first four agree with the archived market sample. Sectional and position-in-running fields are available in the PDF after settlement. Use them for later starts only, after demonstrated publication. [Official race page](https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/doom/20260930/race/1) · [Sectional PDF](https://www.racingqueensland.com.au/RacingFile.ashx?path=/Sectional/20260930_Doomben_T.pdf) · [Stewards report](https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/doom/20260930/stewards-report).

## Frozen form and historical exotic joins

The retained 2025 archive aligns the existing 55-field register with 62,255 Australian runner rows / 6,422 races, 1 January to 15 June. The aggregate JSON reports populated count and missing percentage for each field. History keys are exchange selection ID plus folded name within the old source. A finite legacy feature is not evidence of an observed form history; smoothing/fallback may populate it with no qualifying prior starts.

| Retained feature or evidence | Coverage / key limitation |
|---|---|
| Last-three/five win rate and market residuals | 0% encoded missing, but only 12,190 and 4,531 rows have three and five retained prior starts. 27,460 rows have zero retained earlier starts. These are partial source histories, without independently confirmed career completeness. |
| Career/trailing-year and track/distance/going residuals | 0% encoded missing. 'Career' means observed retained runs. Current going reconstructed from final race files may leak later changes. |
| Trainer/jockey and combinations | 90-day/annual trainer 0.85% missing, jockey <0.01%; jockey–trainer 0.85%. These include shrinkage and assumed next-date availability. Require verified entity IDs and as-of source records for a fresh cohort. |
| Distance/class changes | 44.11% missing for distance change, 56.40% for benchmark class and 94.70% for class change. Retain prior-day ordering and existing frozen definitions; do not infer unknown class. |
| Gear and gelding | Tested indicator columns are 100% missing. A state or sex label does not establish a change known before jump. |
| Beaten last-start favourites, hidden form, pedigree, jockey travel | No compatible joined evidence recovered. Need previous race market, dated stewards publication, durable horse/pedigree IDs, or track/jurisdiction history and jockey IDs respectively. |

The retained third-party results table supplies 25,654 numeric runner-position matches against the 2025 archive after conservative date/venue/race/name matching. Only **41 races** have a contiguous order on the full archived field and winner agreement. Keep these as provisional research matches. The original table's downstream use rights and race-level authority provenance are unverified. Do not reacquire or republish raw rows.

One existing TAB sample **Inverell R1, 1 January 2025** joins to one archived win market by date, state, venue and race number. All seven active saddlecloth/name pairs match after excluding its one scratching. Four published finishers and settled quinella, trifecta and first-four products are present. It is a concrete join fixture, not a performance sample. No complete order, dead-heat dividend example, or matched 2026 dividend feed was recovered; preserve product, promotion/void status, unit and stake separately. Do not assume missing places lost or drop dead heats silently. No raw TAB values are republished.

## Access and cost findings

| Source | Verified access, scope or cost |
|---|---|
| Existing archive | Zero acquisition cost. Immutable raw checksums retained. Reconstructed form lacks independently verified publication times, so use for legacy recovery and audits with leakage limits. |
| PuntersEdge open release | Free, CC BY 4.0 with attribution. This file covers September 2026, AU gallops/greyhounds/harness. Contains opening-window and last price clocks and observed finish positions, no exotic dividends or full career form. |
| PuntersEdge licensed form | Published race-form and horse-form endpoints cost 3 credits each. Race form gives up to 20 retained runs per runner and documented coverage floor. Single-horse results-backed profiles have conditional pedigree/career and limited sectionals. Availability, durable IDs, historical publication time and permission to retain the specific feed are required before mapping. No calls made; 20 race requests would meter 60 credits before retries. |
| Racing Australia | Public forms/results exist. Its website terms prohibit automated scraping/storage/reuse, including personal use. No automated acquisition. Use explicitly licensed routes where available. |
| Racing Queensland | Open-data programme lists thoroughbred race data, including position maps/sectionals, subject to item rights. Calendar and official reports reviewed. Published limited API focuses on calendar and club info; confirm licence for each downloadable dataset and coverage before batch acquisition. |
| Racing and Sports | Official description confirms a premium wholesale data operation. No zero-cost reusable historical export, archive depth for Monty or price confirmed. No account or purchase. |
| NZTR/LoveRacing | Public RaceInfo and group/listed results identified. Full historic exports, permissions and joins unverified. PuntersEdge separately documents full NZ finishers since 28 September 2026 and partial earlier TABtouch positions; AU/NZ name joins are unsafe. Keep AU priority. |
| Betfair | Registered-customer historical portal has free options and personal/internal-use terms. Exchange market timestamps and outcomes are distinct from named fixed odds and tote dividends. No new account, purchase or bulk transfer. |

Sources: [Open closing lines](https://puntersedge.online/datasets) · [PuntersEdge terms](https://puntersedge.online/terms) · [Race form](https://puntersedge.online/developers/api-reference/racing-form) · [Horse form](https://puntersedge.online/developers/api-reference/racing-horses-form) · [Racing Australia terms](https://www.racingaustralia.horse/AboutUs/TermsOfUse.aspx) · [Racing Queensland open data](https://www.racingqueensland.com.au/about/reports-and-data/open-data) · [Racing and Sports](https://www.racingandsports.com.au/faq/our-company/overview/453739) · [NZTR RaceInfo](https://loveracing.nz/RaceInfo) · [Betfair](https://historicdata.betfair.com.au/) · [TAB terms](https://help.tab.com.au/troubleshooting-support/conditions-of-use).

## Reproduction and next gate

Source file: `https://puntersedge.online/datasets/au-racing-closing-lines/2026-09/au-racing-closing-lines-2026-09.csv.gz`. SHA-256 `c07364381341bf7d1f1c6f29fd40fd0b984d87d95507b1ad75c336e575a7ee60`. The two Python audits reproduce the aggregate results from the original raw sources, without network or model edits. [Legacy coverage/settlement](HISTORICAL_ARCHIVE_AUDIT_20261201.json) · [September audit](PE_CLOSING_LINES_AUDIT_20261201.json).

Next: independently verify the 117 candidate markets against dated official fields and quarantine disagreements. Before matched V6/V7 tests, attach compatible prior starts and stable identities, prove publication time and hold out a later cohort. Start with market movement on a fixed decision clock and historical form coverage, before modelling dominance, roughies or Trainer Intent. Recover verified product-level settlements before reporting exotic ROI. No model-ready live inputs added. Frozen V6, research-only V7 and production setup unchanged.
