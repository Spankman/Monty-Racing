# Multi-source historical acquisition · 1 December 2026

## Result

Recovered all 16 freely linked Australian/New Zealand thoroughbred publisher files (six annual ZIPs, ten monthly CSVs). They contain **82 consecutive calendar months**, January 2020 through October 2026, in one common 40-column publisher schema. Reused the checksum-matched September 2026 copy. The frozen 2025 training archive and prior checksum quarantine remain separate: this is a versioned research refresh, without backfilling frozen experiments from mutable publisher revisions. Computed SHA-256 for each raw file and preserved its original bytes. These are local reproducibility hashes, not a publisher-signed manifest. [Official file catalogue](https://betfair-datascientists.github.io/data/dataListing/) · [publisher data guide](https://betfair-datascientists.github.io/modelling/dataSources/) · [historical data use terms](https://historicdata.betfair.com.au/).

| Validation outcome | Australia | New Zealand |
|---|---:|---:|
| Clean win markets | 116,498 | 16,029 |
| Runner rows | 1,128,760 | 169,653 |
| Exactly one winner | 116,299 | 16,000 |
| Scheduled-off back price for every observed runner | 116,468 | 16,025 |
| Unambiguous lowest scheduled-off back favourite with full observed vector | 114,672 | 15,710 |
| Runner rows missing or invalid BSP | 11 | 324 |

No identical rows removed, 223 conflicting market identities quarantined, zero bad monthly partition or missing market/selection key rows. SQLite unique indexes enforce market and runner keys across all months. Integrity check returned `ok`. Race metadata retains local day, literal scheduled and actual off clocks, venue, state, race number, distance and type. Exchange market/selection IDs are durable join keys for the published exchange tables; independent authority registration and pre-race declarations are separate. Candidate dates with unknown programme aliases stay unmapped. No claims of every real-world race being represented.

Exchange scheduled-off back and lay snapshots are clearly separate from BSP, full preplay aggregates and in-play values. A recorded scheduled-off snapshot cannot be assumed known at Monty's earlier freeze or offered by a named fixed-win bookmaker. The preplay/in-play metadata remains for provenance/audits. No race-day predictor or odds path inferred from aggregates. The prior verified September PE/Betfair join remains separate at 906 markets and 84 pre-freeze quote candidates. A$0 spend and zero API credits.

### Private research assets and reproduction

Original sources and SQLite are retained owner-private for personal/internal research. The acquisition uses the published catalogue URLs and archive/CSV names. The September raw file is the existing Monty Racing asset and is omitted from the new 2026 bundle to avoid duplication. Add it to the source directory when rebuilding.

- Raw Betfair bundles, 2020–22, 2023–25 and 2026 without the existing September file.
- SQLite: `exchange_market` holds separate Australian and New Zealand market flags and the observed quote completeness; `exchange_runner` holds observed source values and price snapshots with namespace/provenance. Restricted rows and database are intentionally excluded from Git.
- Source dimensions, monthly counts and raw publisher SHA-256 are in [market audit](MULTISOURCE_EXCHANGE_AUDIT_20261201.json).
- Rebuild `python operations/audit/build_private_exchange_research.py PUBLISHER_DIRECTORY OUTPUT.sqlite`. Then run `python operations/audit/audit_track_context.py PANDAVISION_ROOT OUTPUT.sqlite` for the separate context audit.

## Historical streams and form readiness

The registered-customer Betfair Historic Data portal documents AU/NZ data since **October 2016** and a **free Basic** tier. Basic is coarser (publisher guide describes minute intervals and no volume). Public CSVs do not have a per-tick sequence. Authenticated Basic files were not acquired or validated. Confirm coverage for selected AU Thoroughbred WIN and PLACE files, sample timestamps and internal retention first. The published contact is automation@betfair.com.au. [Draft for owner approval](BETFAIR_AUTOMATION_QUERY_DRAFT_20261201.md) was not sent. [Basic portal](https://historicdata.betfair.com.au/) · [automation data guide](https://betfair-datascientists.github.io/modelling/dataSources/) · [published contact](https://betfair-datascientists.github.io/contactUs/test/).

The private exchange database can count preceding dates on an exchange identity without same-day labels. In AU, 545,460 different exchange selections provide 76,567 identities with at least four distinct race dates and 24,521 with at least six. As an upper bound on usable form, 180,709 runner rows have at least three earlier exchange starts and 61,056 have five. They are incomplete exchange-observed histories, not verified career records or authority identities, nor proof publication preceded a specific live decision. Use strict field validation and update histories only after a verified publication cutoff. Cross-namespace linking, jockey/trainer identities, gear, interference, official going and race-time weather remain unverified. Detailed 12–24 month form coverage is still unmet. Live 55-field baseline stays at 13/43 active inputs. None of the archived years is asserted to be untouched. Freeze a genuinely later holdout before fitting, keep V6 frozen/V7 research-only and V8/V9 parked.

## TAB extraction and historical settlement

Reviewed `hblunt/historical-sports-bet-extractor` at `2e52e4804bfd369fe9fc648744022cd732b8cfa7`. It calls a TAB beta historical service and follows a per-race self link. No publisher authorisation, documented bulk licence, availability guarantee, full historical coverage or price timestamps were found. TAB account terms restrict automated extraction in their stated scope. Do not treat uncredentialed HTTP reachability or a third-party app as data-use permission. No live endpoint requests or bulk extraction. [Extractor](https://github.com/hblunt/historical-sports-bet-extractor) · [TAB terms](https://help.tab.com.au/troubleshooting-support/conditions-of-use).

Offline test of the actual two extraction functions on the retained Inverell response (SHA-256 `90f631e0d3ac2ed53caeee5b27d14dbad9fb405a1c12e9d04f7433ed89bb66ea`) exported eight positions from four published placing groups, including the scratched runner. A synthetic tied first pair was incorrectly flattened into first and second. Export does contain trainer/jockey names and barrier/runner identifiers, but drops exotic dividends and does not retain weight, class, or quote-vintage evidence in its runner rows. The retained raw source has weight-related claim data, race class and settled products, which require separate permitted handling. Keep complete raw placing groups and scratch flags; unknown finish remains null. Do not turn these exports into training labels. The prior manually verified Inverell and Doomben dividend fixtures are still the only established examples here; no new bulk exotic results or product ROI.

## Track and weather intelligence

Acquired PandaVision at immutable source commit `448d5c94d538aaa5004b8f1e940db685ee4e6236`, geometry/provenance and 2020–2026 weather raw files. Attribution: Australian Racing Open Data (PandaVision), ODC-BY 1.0. Keep the separate ODbL file (© OpenStreetMap contributors) unmerged; respect the field-level ODbL tags and share-alike on derived databases if combined later. [Dataset and licence](https://github.com/bamboostack/au-racing-open-data) · [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).

89 publisher TB venues; 57 conservative track keys after excluding any cross-code ambiguity. 57,217 exchange races have an exact candidate venue key. No geometry value passed the selected official/club, non-OSM provenance filter on these 57 keys. The result avoids imputing radius, track width or camber from an approximate map; distance/surface/circuit identity (including inner vs outer) need verification before feature use. The 247,450 raw weather venue-days include all codes. Exact key/coordinate and duplicate screening keeps 143,925 candidate thoroughbred venue-days across 57 keys, with 57,186 exchange races matching yesterday's observation. Today’s daily totals and extrema include post-jump information. Even yesterday’s reanalysis is a retrospective product without a verified as-of release timestamp. All weather remains context only, not an eligible pre-race feature. [Track audit](MULTISOURCE_TRACK_AUDIT_20261201.json).

## Wider sources and next gate

Screened public GitHub/GitLab, Kaggle, Zenodo, Figshare, university and government/authority indexes. Racing Queensland has official per-meeting fields, results and sectional reports under its open-data framework, with dataset-specific licence verification; its limited API covers calendars/contacts rather than a national form warehouse. Queensland government club datasets cover meeting/venue context. The Kaggle leads lacked established Australian thoroughbred lineage and reusable terms for the needed joined fields. Australian university research and general repositories surfaced papers/aggregates or narrow cohorts without a verified, reusable national longitudinal form export. None was admitted on a title or scraped provenance alone. [RQ open data](https://www.racingqueensland.com.au/about/reports-and-data/open-data) · [RQ sectionals](https://www.racingqueensland.com.au/industry/thoroughbred/thoroughbred-sectionals) · [Queensland government club data](https://www.data.qld.gov.au/dataset/queensland-thoroughbred-racing-club-data).

Priority is independently validating historical horse/field identities and dated official form/settlement. Start with the existing 84 compatible September candidates, then a small authorised Queensland cohort. If the owner approves contacting Betfair, ask for free Basic and identity/calendar semantics; do not request any paid tier. Keep the existing $9 monthly PuntersEdge subscription and all incremental sources free. No change to production, selection rules, trial scheduling or Cody's morning assignment.
