# Monty Form Ledger · schema v1

The ledger is a research dataset. It reads retained evidence and never feeds scoring,
publication, settlement or provider acquisition. Access is limited to the existing private
archive. The public workflow logs only dated coverage and exclusion counts. Do not publish
runner-level extracts or use settlement columns as predictors.

## Files and identity

- Private branch `monty-operational-private-results`: `ledger/YYYY-MM.csv.gz` and
  `ledger/coverage/YYYY-MM-DD.json`. UTF-8 CSV, header on every monthly file, ISO
  dates and UTC timestamps, JSON arrays in array-valued cells, explicit JSON booleans,
  empty cells for unknown values.
- Unique key: racing date, normalized country and meeting, race number, saddlecloth
  number and normalized horse. Provider references are optional and mismatches block
  a join. A day is replaced as a unit. The writer refuses a rebuild that would drop
  an existing row and preserves previously verified outcomes when a cache omits them.
- Only dated December 2026 onward forecasts are opened. Form histories from the
  sealed 2024–October 2026 interval are excluded. The archive does not reconstruct
  forecasts from results or snapshots without a matching original forecast receipt.

## Column groups

| Group | Contents and clock |
| --- | --- |
| Identity | Race and runner key, field size from the recorded scored field, scheduled start, class and distance. Source is a receipt-hash-verified forecast; clock is the race capture. |
| Market | Captured odds, quote time and raw implied probability (1 / odds). Competition rank requires a complete common-clock price vector. Quotes without a clock are blank. |
| V6 and V7 | Stored probability and ordinal position in the respective scored runner list, with original forecast path and generation time. The earliest evidenced pre-start publication is the race anchor. Later forecasts are not mixed into that capture. A missing engine stays blank. Conflicting dual-engine fields are excluded and counted. |
| Tips | Count and names of distinct matched expert sources, from archived tips with publication and capture clocks strictly before the quote. The evidence clock is the latest contributing capture. If no contributions can be verified the count stays blank. |
| Today | Track condition, barrier, weight and claim, jockey, trainer, and runner/horse references if present. Exact dated meeting, race, start and runner match against the form cache. Clock is the Git commit time that introduced the retained version of the cache file. Provider `form_as_at` sometimes equals scheduled jump and does not establish acquisition time. |
| Form | Up to five completed, earlier-date prior runs in reverse order; unknown positions and margins in the arrays are preserved. Days since latest verified start and the first three prep stages when a 60-day gap is observable. Wet counts on held eligible Soft 5+ and Heavy history, win and top-three counts only with known positions, and average margin only when all included margins are known. Distance delta, benchmark delta where both classes are explicit benchmarks, and latest prior last-600m time. |
| Slip | Positive, witnessed publication flags for Sweet Spot, roughie, BEST PLACE, exotic leg and AT. Clock is the latest contributing pre-start publication, which can be later than the forecast anchor. For forecast-time experiments, exclude flags not witnessed by that analysis cutoff. Missing flags do not establish non-selection. |
| Outcome | Official cached finish, margin, scratch/non-finisher status, SP and MIDDIV WIN/PLC where matched. Final results only. Unpublished or ambiguous outcomes remain pending. Outcome source and cache time are stored separately. |

The cache is capped history, so wet counts describe retained starts and should never be
interpreted as career statistics. Pre-jump checks use the recorded scheduled start,
which conservatively excludes delayed-race forecasts after the advertised start.
Market rank and field size describe scored runners rather than an independently
certified full declaration. A Git cache commit is archive evidence, not independent
provider timestamp evidence. Do not infer active tips, horse career totals, missing
dividends or losing outcomes from blank fields.

## Operation and acceptance

- Existing scheduled scorecard completions can trigger the separate ledger workflow
  on the default branch. Routine runs rebuild today and yesterday in Brisbane time and
  revisit earlier pending results. No checkout of a triggering branch and no provider keys.
- Dispatch the same workflow with inclusive first/last dates for a bounded backfill
  of at most 31 days. Use the default coverage-only mode for the first private archive
  check. Enable **write** only after reviewing coverage. Compare rerun file hashes,
  races and row counts, and verify late outcomes update the same rows.
- The private write is one fast-forward Git commit touching only `ledger/`. If an
  archive writer moves the branch before publication, the push fails without overwriting
  it. Rerun on the new head. No workflow artifact contains licensed rows.
- Review authentic December coverage before relying on this dataset. December form
  and results can be blank before the relevant archives began recording.

## Historical segments

The historical workflow is dispatch-only. Start with `2020-Q1` in coverage-only mode.
A successful write replaces just that quarter in `ledger/history/YYYY.csv.gz` and creates
`ledger/history/coverage/YYYY-QN.json`. It rejects a replacement that loses an existing
runner. A non-fast-forward private push fails safely. Use the resulting Actions run ID and
coverage receipt before dispatching the next quarter. Normal operations need no historical job.

`period` is `history_dev` for 2020–22, `history_validation` for 2023, or `live` for
monthly #911 rows. Legacy monthly files are recognised and upgraded on the next ledger
rewrite. Each source's coverage is an overlapping cohort, and Betfair win/loss-only outcomes
are counted as outcome evidence without inventing finishing places. Coverage contains
counts and percentages for form, outcome evidence, track condition and in-running observations.
`scheduled_off_back` is the retained Betfair proxy, separate from timestamped pre-race
odds. `in_running` is a post-race sequence with unverified call distances. `stewards_roles`
contains explicitly attributed, non-negated roles. Both are post-race fields and must be
excluded from target-race predictors. Source clocks are blank when the archive has no
reliable original observation or publication timestamp.

The pinned Betfair monthly file provides racing jurisdiction and runner roster. Krok
supplements exact date, venue, race and TAB/name matches only when its race matches at
least 80% of the Betfair starters. Krok disagreements do not replace Betfair identities.
Archived historical race-day characteristics carry source attribution but have no
verified pre-jump arrival clock and must be treated as retrospective features. Prior
form is built from completed earlier-date starts, with explicit field and horse
collisions withheld. It uses held starts only. The Krok result feed has no independently
verified country for the 2015 cohort, and no overlapping Betfair roster is retained there,
so 2015 is eligible in principle for prior-form evidence only and currently supplies no
linked starts. No rows are written for 2015–19.

The workflow checks out 2020–23 partitions only, before recovery keys become available.
Krok's UTC 31 December 2023 partition is excluded because it could contain next-day
local results. The day membership check also rejects cross-month Betfair records before
looking at their outcome fields. The sealed 2024–October 2026 cohort is outside the
workflow and has no output or diagnostics. No private archival backfill has yet run.
Current alternate sources:

- PuntersEdge horse-form files are per horse and mix dates rather than having a safe
  historical partition manifest. Leave them unopened until an authorised archive
  projection can enforce the sealed boundary without exposing those outcomes.
- The pinned PuntersEdge results and FormFav archive indexes contain 2026 records,
  outside the historical target. Neither archive is checked out for this backfill.
- The pinned factor archive has historical stewards records but no parsed sectionals
  directory. Use Claude's existing sectional material only after a dated runner-level
  export exists. Do not dispatch a collection from this workflow.

The private receipt records the pinned source commits. No raw documents, runner rows,
provider credentials or data artifacts are uploaded publicly.

## Weight, class and track changes (owner, 2 January 2027)

New columns, live and 2020–23: `weight_change_kg`, `class_level`, `class_level_change`, `last_track_condition` and
`track_condition_source`. Each compares today with the horse's last start. Blank means unknown, never "no change".

- `class_level` puts every wording on one benchmark-style scale: a benchmark or restriction is its own number, maiden 45, Class 1–6 are
  54 to 74 in fours, open 90, Listed 100, Group 3/2/1 105/110/115. The rungs are judgements, not fitted to results. Wording that does not
  say, such as "Handicap", stays blank, as do jumps races.
- `class_change` is untouched. It is still benchmark-only.
- 2020–23 is filled by `python -m operations.form_ledger_refresh ARCHIVE FACTORS [--write]`, from rows already held. Run it again after
  rebuilding any historical quarter.
- 2020–23 track conditions are **Queensland only**, from stewards' reports. They are written after the meeting, so a mid-meeting
  change may be included. Eagle Farm has no reports on file, so it is blank.
- Gear is not in the ledger. The stored PuntersEdge profiles give each horse's **latest** gear change with its date (15,802 horses), as last
  collected in December 2026. That cannot show earlier changes or anything newer.

## Speed map (owner, 2 January 2027)

Live rows only: `speed_position`, `early_speed`, `late_speed`, `race_pace`, `speed_source` and `speed_time`, from Betfair's free hub, which has been
saved since 14 December 2026.

- The last copy saved **before the scheduled start** is used. Betfair publishes mid-morning, so it is usually later than the row's price.
  `speed_time` gives the clock: leave the map out of anything decided before then.
- Blank means no map or "No Data", never "midfield". The first rows with a map are 17 December. Earlier copies were saved after the races.
- Copies fetched after the races are in `feeds-fetched-later/` on the research branch. The ledger never reads them.
- The test is fixed in [PREREG_SPEED_MAP_20270102.md](../research/PREREG_SPEED_MAP_20270102.md). Do not compare the map with results outside it.
- Tips and maps now match on number and name without a country suffix, so "Wine Barron (Nz)" finds "Wine Barron".
