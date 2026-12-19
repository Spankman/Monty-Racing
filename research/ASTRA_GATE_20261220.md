# Historical eligibility gate • 20 December 2026

**INSUFFICIENT COVERAGE** to authorise testing. Sample size remains unknown. No target outcomes accessed. Work used Cody checkpoint 99199397cd83b580731c71130c75e98217d46d32. [Inventory and decision record](ASTRA_GATE_20261220.json). [Registered rules](PREREG_ASTRA_20261220.md).

## What could be verified

Private repository Spankman/Monty-Private-Archive. Immutable source references, not approved reader inputs.

* Krok 46bab9ea8b27ee78ebcecda5d630415249b9d00f. Compared archive metadata in bounded ancestry windows from ~3336 to ~2234. Verified a dated results.json.gz.cms path for each of 1,096 calendar days, and at least one daily manifest name per date. The 1,101 manifest names carry 2026 retrieval dates. Checked the January 1 manifest of each development year. Fetch time is archive acquisition and cannot certify when each result became public. No decryption or assumption that every day had racing.
* Betfair c5a6aa27b90c3ae295473e848b2eba597f8e13ee. Compared ~100 to the pin. Verified the 36 ANZ_Thoroughbreds_YYYY_MM.csv.gz paths and all 36 monthly manifest digest declarations. CSV payloads were not read or rehashed. Alternative 864583ef412cb27a419403dfef5606638defda32 had the same 36 declared source hashes. A second copy supplies no independent place verification.
* The JSON contains SHA-256 of sorted paths and month/hash lines, each LF terminated. [Metadata checker](astra_inventory.py) expects kr results paths, km daily manifest paths, bf monthly paths and pins as month, rows, source digest, retrieval year. Calendar coverage only. These fingerprints cannot authorise loading data.

| Year | Krok dates | ANZ source rows | Prior AU fields | Prior fully linked | Lacked full links | Unlinked runners |
|---|---:|---:|---:|---:|---:|---:|
| 2020 | 366 | 188,978 | 16,904 | 11,866 | 5,038 | 20,883 |
| 2021 | 365 | 189,631 | 16,971 | 12,166 | 4,805 | 20,223 |
| 2022 | 365 | 189,446 | 17,141 | 7,747 | 9,394 | 20,411 |
| Total | 1,096 | 568,055 | 51,016 | 31,779 | 19,237 | 61,517 |

[Prior aggregate linkage](ASTRA_COVERAGE_20261220.md) is a different population from ANZ source rows. 434,800 of 496,317 starters linked then. Those links do not establish verified identities over time. Earlier approximate missing ranks of 52%, 52%, 34% are source-wide. The earlier audit used inferred place slots and cannot validate B4 or B2.

## Execution and stop

43 combined synthetic tests passed locally. Four incomplete inventory mutations rejected. No independently verified outcome-free partition descriptors found. Checked astra-development/manifest.json, asof/manifest.json and manifest.json at seven candidate research refs, plus names and earlier audit contracts. No claim that all possible private files have been enumerated. The strengthened audit rejected the empty manifest before its first reader call. Zero partitions admitted. No isolated hosted capacity confirmed. No paid call or dispatch.

For each year, class and field size, eligible races and Brisbane dates, exact missing ranks, unverified identities, scratchings, short histories, rank conflicts, timing failures and benchmark mismatch counts are unmeasured. Missing values are null. No 500/60 pass. B4 requires independently verified exactly-three terms and place timing. B2 remains conditional on short histories dominating B4 losses. No statistical testing or inference.

## Safe next action

Obtain a segregated historical feature export from an authorised source with contemporaneous result evidence. It must contain target identities and benchmark roster only, objectively verified starters and scratches, complete dated prior starts including missing ranks, available-at timestamps and provenance. Require independent calendar and byte digest checks before using Cody's audit_partitions. Do not point it at raw result files. For B4 separately verify exactly-three terms and the independent place clock. A source that cannot evidence availability is unsuitable under the registration. Keep 2023 onward closed. Owner approval still required for any outcome testing.
