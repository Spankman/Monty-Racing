# Ideas 003 and 010 · staged evidence replay

Run `python -m unittest -q test_publication_scorecard`. For an approved private offline replay:

```sh
python -m operations.publication_scorecard PRIVATE_CHECKOUT ANCHORS.json RESULTS.json \
  --closing-quotes CLOSES.json > PRIVATE_REPORT.json
```

Supply one day's existing final settlement records in the same format accepted by the nightly scorecard. Anchors are a JSON list of `run`, `date`, full archive `commit`, `receipt_sha256` and timezone-aware `published_at`. The event collector must independently authenticate the owner-visible terminal publication, bind it to the exact receipt and archive commit, and preserve a complete event sequence in separate controlled storage. Do not reconstruct it from mutable archive pointers, Git author dates, an issue's current edited body or the forecast's capture time. This reader verifies bytes against supplied anchors; it does not authenticate or create those external events. Missing or incomplete trusted event history prevents a verified evaluation. If two distinct versions have identical event times, resolve their order using trusted event evidence before supplying the manifest.

The replay retains the earliest eligible publication per model, overlay/baseline, best/ruffie and race. Subsequent recovery runs remain in the source archive. The replay uses a conservative advertised-start minus one minute cutoff and the existing 300-second maximum against the oldest observed field quote. It excludes rows without known clocks. It currently uses the existing scorecard venue/race join within one racing day. Independent runner identity upstream, all-race blocked/missing denominators, authoritative actual jumps, scheduled-check policy and event collection remain open. Existing settlement returns use the scorecard's settlement prices and remain hypothetical. Captured odds are evaluated separately in CLV.

Closing quote records carry `run`, `meeting`, `race`, `number`, `horse`, `bookmaker`, `observed_at`, `actual_jump`, `adjusted_taken`, `odds`, `basis=FINAL_PRE_JUMP_FIXED_WIN` and `status=VERIFIED_DEDUCTION_ADJUSTED`. The evidence producer must verify runner identity, last eligible executable price, quote and jump times, and deductions. No automatic inference from settlement dividends, SP or exchange BSP. The replay counts missing and matched win comparisons separately by model, source, selection kind and qualification. Exotics retain the existing settlement records. ROI and CLV estimates still need a complete chronological sample and clustered uncertainty before drawing conclusions.

No provider acquisition, new subscriptions, changes to the scheduled scorecard or production activation. Startup base `6594c1b180767084426e1b1882a7c84b27dc4f0c`; AGENTS, policy, rules, handover, plan, library, operations and Ideas Lab docs read at this main checkpoint.

## Assignment #561 update

`github_publication_anchor` accepts original REST comment fields from an authenticated GitHub read. It checks the Actions bot identity, exact request marker, unchanged creation/update timestamps and announced private availability, then binds the terminal forecast digest to the private receipt locator. This establishes GitHub publication time, not device delivery or a read receipt. Capture the original response promptly in independent storage. Deleted-and-reposted events and incomplete discovery still require a trusted complete event inventory. Replays fail on ambiguous identical publication times.

For gated settlement, supply one attested official record per race, with racing date, `settlement_verification=OFFICIAL_MATCHED`, `scratchings_verified=true`, and horse names on placed runners. Mismatches, scratches and ambiguous records remain unsettled. The offline adapter conservatively blocks a whole race if a selected identity cannot be matched to a placed active runner. It does not compute refunds, dead-heat adjustments, or commission. Those require separately verified settlement rules. The existing scorecard's returns still use settlement prices, separate from CLV. A decision-time market benchmark needs a matched same-vintage verified field and is pending in this offline replay.

## Missing-evidence sensitivity (IDEA-017)

The replay preserves published unit and boxed-combination stakes even where settlement is unavailable. An exotic hit without a dividend remains unresolved. Groups report settled-only ROI, a whole-cohort loss scenario, unresolved return needed to reach break-even and, for wins, worst/best share beating the close. These are arithmetic scenarios with no inferred payouts. They use the admitted publication denominator; missing publications and verified void/refund handling require separate evidence. The canonical card is owned by [numbering PR #573](https://github.com/Spankman/Monty-Racing/pull/573).


## Private quote-summary input

Pass `--quote-summaries` a JSON array decoded from #562's existing immutable `price-tape/<date>/ops-<run>.json.gz` objects in the approved private archive. Keep the archive commit and compressed-object digest with the replay inputs. The scorecard verifies each summary's recorded race-content digest. A missing summary, freshness mismatch, missing scratch status or a mismatched runner/price cannot support CLV. Same-book favourite numbers are evidence fields for benchmark construction; benchmark financial results and official field attestation still require a verified join.


## IDEA-022 favourite baseline

Each eligible win row can expose the bookmaker-normalized probability for the unique shortest price and, after an exact active number/name field match with an attested official result, the favourite outcome, observed-minus-expected residual and binary Brier loss. Quote ties, dead heats and incompatible fields remain explicit missing cases. These selected-race diagnostics are not a national denominator. Before aggregating, use one predeclared observation per race and bookmaker/vintage across repeated V6/V7 and best/ruffie views. Hold out whole days chronologically, use day-clustered intervals and a normalized market-only comparator on the same race set. A losing favourite alone is not a positive-return challenger signal. No empirical cohort verified.


## Advanced IDEA-022 prospective protocol

Freeze one bookmaker and decision schedule, an inclusive $10 threshold, a unique favourite definition, source cutoffs, feature transformations and identity rules before any holdout labels are opened. Use the first 90 admitted racing days after the prospective protocol and feature lock, excluding all prior project-exposed days. Preserve every eligible non-favourite, plus the count and evidence reason for each blocked field. The current #564 adapter emits a full longshot comparison within matched win-row fields. Deduplicate by race/book/decision vintage and maintain the unselected-race denominator separately before making national claims. Require features to be independently timestamped before decision, with unknowns explicit. For beaten favourites use only the previous verified start and its pre-race favourite status. Never derive intent or hidden form from the target result. Run paired market-only versus market-plus-form comparisons on identical runners. Use race-level log loss as primary, with Brier, calibration, observed minus expected wins and day-clustered intervals. Apply Holm adjustment across individual feature families and freeze all subgroup bands before testing. Match frozen V6 where reproducible and keep V7 separate. Report net ROI and CLV only with compatible execution, costs and settlement. Label retrospective BSP returns as proxy. Underpowered or unmatched results remain inconclusive. No holdout outcomes opened.
