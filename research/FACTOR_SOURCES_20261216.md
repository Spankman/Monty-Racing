# Factor sources: §7 predictive-intelligence push (16 Dec 2026)

Owner 16 Dec 11:52–11:58: find a free, point-in-time source for every factor in the 16 Dec status report §7, and push
hard, the way we cracked expert tips. Verdicts: **SOURCE** (free public source found), **DERIVABLE** (from data
already held), **PARTIAL**, **NOT FOUND** (what was tried is listed). "Tested" means the page was opened from Claude's
browser on 16 Dec; reachability from GitHub Actions is checked by `research/factor_source_probe.py`.

Rules for every source: free, public pages only; identified polite agent; raw copies go only to the private archive
(branch `factor-research`); personal non-commercial research; nothing redistributed.

## Already held (PuntersEdge form cache, 16 Dec: 40 races, 3,832 past runs)

| Field | Filled | Field | Filled |
|---|---:|---|---:|
| position | 63% | barrier (box) | 82% |
| margin | 65% | SP | 42% |
| last_600m_s | 31% | claim_kg | 9% |
| race_time_s | 47% | weight, jockey, trainer, class, track condition, distance, field size | 94–100% |

Also held: Betfair ANZ BSP and in-play ranges 2020–Oct 2026 (`betfair-research`), expert tips (#780), Kash ratings,
price tape. **Not held:** gear, gelding, stewards incidents, settling and in-run positions, full sectionals,
pedigree, trials.

## New sources

| # | Source | URL pattern | Fields | History | Point-in-time | Tested |
|---|---|---|---|---|---|---|
| S1 | **Racing Australia digital racebooks: "Stewards Report" page** | `publishingservices.racingaustralia.horse/racebooks/<Venue>[_<ddmmyyyy>]/<page>/` | Each runner's **last-start stewards comment** (slow to begin, wide without cover, held up, laid in, vet) with that start's track and date | Racebooks for current meetings; old ones stay at dated URLs | **Yes.** Printed before the race | Search-indexed text seen (Rosehill, The Valley, Flemington). Page is a flip-book, so text extraction needs probing |
| S2 | Racing & Sports results | `racingandsports.com/horse-racing-results/australia/<venue>/<yyyy-mm-dd>/R<n>` | Per runner: 1200/800/600/400/200 split times **and position at each call**, trainer, jockey | Back to about 2016 | Post-race (fine for history) | Yes, no login |
| S3 | Racing & Sports speed maps | `racingandsports.com.au/form-guide/thoroughbred/australia/<venue>/<yyyy-mm-dd>/R<n>/speedmap` | Per runner: barrier, weight, jockey, JR, **AES/AFS** (average early/finish speed, m/s), sire and dam | 2024+ seen | **Yes** (race morning) | Yes, no login |
| S4 | Racing Queensland stewards reports | `racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/<code>/<yyyymmdd>/stewards-report` | Per-runner incidents, vet, late gear, **rail and penetrometer** | 2011+ | Post-race | Search-indexed |
| S5 | Racing SA stewards and gear PDFs | `racingsa.com.au/files/<id>_<meeting><ddmmyy>.pdf`, `countryracingsa.com.au/files/...`, gear HTML `countryracingsa.com.au/race/gear-changes/<raceId>` | Stewards incidents; **gear change race order** (blinkers/winkers first time, off again); HTML gear page also has sex, age, last 10 | 2020+ | Gear: **yes** (printed 2 days before) | Search-indexed |
| S6 | RWWA stewards summary PDFs | `static.p.racingwa.com.au/race-files/<id>/0/steward/<meeting><ddmmyyyy> ...pdf` | Track, rail, incidents, vet | 2026 seen | Post-race | Search-indexed |
| S7 | Tasracing stewards PDFs | `tasracing.com.au/hubfs/<yyyy-mm-dd> - <Club> - Stewards Report.pdf` | **Every runner listed** (barrier, rider, "No report" or incident) | 2026 seen | Post-race | Search-indexed |
| S8 | Breednet trial results | `breednet.com.au/trial-results/australia/<venue>/<yyyy-mm-dd>` | Barrier trials: time and **last 600m**, rider, trainer, margin, sex/age, **sire x dam (damsire)**, sale prices | 2022+ seen | **Yes** (trials are before the race) | Search-indexed |
| S9 | Breednet race results | `breednet.com.au/race-results/<Venue>/<yyyy-mm-dd>` | Result, weight, SP, rider, trainer, margin, last 600m (race), **pedigree, sale price, nick stats** | 2017+ seen | Post-race | Search-indexed |
| S10 | Racing NSW news: late gear changes, "raced as a gelding" corrections | `racingnsw.com.au/news/...` | Late gear and corrections to the Racing Australia gear report | Years | Yes (race-day) | Search-indexed |
| S11 | RQ positional maps (tripleSdata) | via racingqueensland.com.au | Predicted position after 200m, plus post-race sectional data | Aug 2025+ | Yes | News article only, needs a URL |
| S12 | Racing NSW Punters Intel (app) | app only | Full GPS sectionals, positions, distance travelled | Years | Post-race | Not scrapeable: an app, skip |

### Second agent's leads (pasted by the owner 16 Dec 12:00): UNVERIFIED, added to the probe

| # | Lead | Status |
|---|---|---|
| S13 | Racing Australia gear changes `racingaustralia.horse/FreeFields/GearChanges.aspx?Key=<yyyyMonDD>,<STATE>,<Track>` | Plausible (matches RA's FreeFields key style); not reachable from Claude's browser. Probe |
| S14 | RQ sectional PDFs `racingqueensland.com.au/RacingFile.ashx?path=/Sectional/<YYYYMMDD>_<TRK>_G.pdf` | Not found by search. RQ does publish post-meeting sectional data (Aug 2025 news). Probe |
| S15 | HoofMetrics stats hub (jockey/trainer A/E, ROI, bias) | **Not found by any search.** Treat as unconfirmed until the probe loads it |
| S16 | Racing Australia PedigreeSearch | Plausible; probe |

The pasted file also marks "Ruffy improvements" and "Dominance Index" NOT FOUND. Those are Monty's own scores, not
public datasets, so the verdict is DERIVABLE (below). Its "tested probes" were not run from GitHub Actions; this
probe is the test.

## Probe results (GitHub Actions run 49697849973, 16 Dec 12:01) and terms check (16 Dec 12:05)

| Source | From Actions | Terms / robots | Decision |
|---|---|---|---|
| S1 RA racebook stewards | 3/3, text readable | Racing Australia: personal use only; no reproduction without written consent; racingaustralia.horse robots.txt disallowed Claude's fetch of its terms page | **NO automation.** Rebuild the same "last-start excuse" from the state stewards reports instead (below) |
| S10/S13/S16 RA free fields, gear changes, pedigree | reachable | as above | **NO automation** |
| S2/S3 Racing & Sports results and speed maps | **403 blocked** | no distribution without permission | **Out** |
| S4 RQ/QRIC stewards reports | 2/2 | QRIC: personal, non-commercial reproduction allowed, unaltered, State acknowledged | **GO** |
| S14 RQ sectional PDFs | 2/2 (index + PDF) | RQ race information; personal research only | **GO** (personal, private, polite) |
| S5 Racing SA stewards + gear (PDF/HTML) | 3/3 | not yet read | **GO after robots/terms check** |
| S6 RWWA stewards PDFs | 1/1 | not yet read | **GO after robots/terms check** |
| S7 Tasracing stewards PDFs | 1/1 | not yet read | **GO after robots/terms check** |
| S8/S9 Breednet trials + results | 3/3 | no terms page found | **GO after robots check** |
| S15 HoofMetrics | 429 (exists, rate-limited) | not read | Hold |

Rules for every collector: read and honour each site's robots.txt before fetching (skip a path it disallows); identified
agent; one request every few seconds; personal, non-commercial research; raw copies only in the private archive;
nothing republished. The one-off probe copies of Racing Australia pages stay private and are not used further.

**Replacing the racebook excuses:** each runner's last start is in the held form (date, venue, race). Join it to that
meeting's state stewards report (QLD, SA, WA, Tas now; NSW/VIC after their terms check) and take the runner's
comment. Stewards reports are published after the race and before the next start, so this is point-in-time.

## Verdict per §7 factor

| Factor | Verdict | How |
|---|---|---|
| Hidden form | **SOURCE + DERIVABLE** | S1 last-start stewards excuses (pre-race), S2 in-run positions + splits, held last_600m and margins. Hypothesis: excuse + strong late split + small margin = underrated next start |
| Favourite vulnerability | **DERIVABLE + SOURCE** | Betfair + held form (first-up, class rise, distance change, wide barrier, wet), S3 pace (fav leader in a hot speed map), S1 (fav's last-start excuse already priced?) |
| Trainer Intent Index | **DERIVABLE + SOURCE** | Held: spell length, class drop, jockey upgrade, distance change, trainer patterns. S8 recent trial; S5/S10 gear change; "first start for stable" in S10 |
| Ruffy Score improvements | **DERIVABLE** | Combine the KEEP factors above, tested on $10–$30 roughies incl. open races |
| Gear changes and reapplication | **SOURCE** | Racing Australia gear report as published per state: S5 (SA PDFs + HTML), S10 (NSW late), S4 (QLD late). National gear page on racingaustralia.horse not reachable from Claude's browser; probe from Actions |
| Gelding | **SOURCE** | Gear reports "Gelded" / "gelded first time" (S5, S10) and sex in S5 HTML / S8 / S9. **Caveat:** imports often show as "Gelded first time" wrongly (Racing NSW corrections, S10); filter by imported (NZ/GB/IRE…) + previous overseas starts |
| Track bias | **DERIVABLE + SOURCE** | S2 in-run positions + barrier per race → leader/on-pace/inside bias per meeting; rail + penetrometer from S4/S6/S7 headers |
| Speed maps and race pace | **SOURCE** | S3 AES/AFS pre-race; S2 history gives each horse's settling position; S11 for QLD |
| Sectional times | **SOURCE + held** | S2 (800/600/400/200 every runner), held last_600m (31%), S8/S9 last 600m |
| Distance suitability | **DERIVABLE** | Held record by distance; pedigree (S8/S9 sire/damsire) for untried distances |
| Class suitability | **DERIVABLE** | Held race_class + prize_total |
| Dominance Index | **DERIVABLE** | Held margins and positions vs class; S2 splits |
| Trainer form / jockey form | **DERIVABLE** | Held runs (rolling strike, place %, ROI vs SP) |
| Jockey travel | **DERIVABLE** | Held jockey + venue history: rider's usual region vs today's track, metro rider at a country meeting |
| Pedigree | **SOURCE** | S8/S9 sire x dam (damsire), S3 sire and dam |
| Apprentice claims | **PARTIAL** | Held claim_kg only 9%. Claims are in the fields and racebooks (S1); probe extraction |
| Effective weight | **DERIVABLE** | weight − claim, vs field and vs last start |
| Expert tips | DONE | #780 |
| Kash ratings | Held | Earlier research: no log-loss gain; keep as an input only |

## Next steps

1. Probe (this PR): fetch samples of S1–S9 from GitHub Actions, record HTTP status, size and field hits, and save the
   raw pages to the private `factor-research` branch.
2. Cody: build collectors for the sources that pass, starting with S1 (pre-race stewards excuses), S5 (gear), S2
   (splits + positions) and S3 (speed maps).
3. Work: start on held data now (hidden form, favourite vulnerability, trainer intent), then add the new fields as
   they land. Preregister everything; 2024–Oct 2026 stays sealed.
