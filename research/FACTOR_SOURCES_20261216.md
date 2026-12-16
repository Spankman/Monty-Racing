# Monty §7 source register · 16 December 2026

Research only. Cody can use [the probe and exact sample manifest](factor_probe.py) and [offline checks](check_factor_probe.py). No changes to forecasts. Actions evidence pending dispatch at this checkpoint. P means pending for every named external source. H means already held, no new request. Read the aggregate JSON lines of the Factor source audit run on this branch for actual HTTP and fill results. Never infer success from a green job.

PIT yes requires an immutable observation by selection time. Pre-race means usable prospectively only with timestamped capture. Prior means use the earlier race only after publication, never that race's own result. No means retrospective pages alone cannot establish pre-race availability. Depth is sample evidence, not guaranteed continuous history. Source codes below supply URL, terms and history for each row.

|Factor|Verdict|Inputs and method|Depth|PIT|Actions|Terms|
|---|---|---|---|---|---|---|
|Trainer Intent|DERIVABLE FROM HELD DATA|H prior SP/favourite, spell, class and distance change, stable patterns. Proxy only. G optional.|H|Yes prior|H|H|
|Favourite Vulnerability|DERIVABLE FROM HELD DATA|H unique short favourite, timestamped live implied probability vs pre-race rating. Never current SP.|H|Yes|H|H|
|Hidden form|SOURCE|SA/NSW/QLD/VIC incidents plus S call order vs prior margin|2016–26 samples|Yes prior|P|State/S|
|Ruffy improvements|DERIVABLE FROM HELD DATA|H prior beaten favourite, margin, closing speed, change of grade. Score separately from gear.|H|Yes prior|H|H|
|Gear changes|SOURCE|G numbered changes, FIRST TIME, OFF FIRST TIME|2025–26|No archive proof, pre-race only|P|G|
|Gear reapplied|SOURCE|G AGAIN on same item, exclude OFF AGAIN. Cross-check earlier recorded removal.|2025–26|No archive proof, pre-race only|P|G|
|Gelding|SOURCE|G explicit Gelded event, never infer surgery date from sex|2025–26|No archive proof, pre-race only|P|G|
|Track bias|DERIVABLE FROM HELD DATA|H prior barrier vs market-adjusted finish by course, distance, going and field size. Lane bias needs paths.|H|Yes prior|H|H|
|Speed maps and pace|SOURCE|M AES/AFS, BP, QP map. Prior S calls as fallback.|2025–26|No archive proof, pre-race or prior|P|S/RQ|
|Sectionals and settling|SOURCE|S 800/600/400/200 times and ordinals, QS/T timing grids. Earliest call is a proxy for settling.|T 2025, S/QS 2026|Yes prior|P|S/RQ/T|
|Distance suitability|DERIVABLE FROM HELD DATA|H earlier runs within 10% of target, sample shrinkage|H|Yes prior|H|H|
|Class suitability|DERIVABLE FROM HELD DATA|H comparable benchmark moves only, unknown classes missing|H|Yes prior|H|H|
|Dominance Index|DERIVABLE FROM HELD DATA|H pre-race top probability gap, concentration and field size. Research proxy.|H|Yes|H|H|
|Trainer form|DERIVABLE FROM HELD DATA|H as-of trainer starts, wins and expected wins, coverage flag|H|Yes prior|H|H|
|Jockey form|DERIVABLE FROM HELD DATA|H rider starts and wins before local date|H|Yes prior|H|H|
|Jockey travel|DERIVABLE FROM HELD DATA|H prior modal circuit vs declared venue. Away booking only, no claim of actual travel.|H|Yes|H|H|
|Pedigree|SOURCE|M paired sire/dam, F labelled parents. Damsire unverified.|F 2023–26|Yes if observed before decision|P|S/RQ|
|Apprentice claims|SOURCE|F rider allowance and claim restrictions, H claim_kg 9% reported. Missing is unknown.|F 2023–26|Yes if declared|P|RQ/H|
|Effective weight|DERIVABLE FROM HELD DATA|H verified pre-claim allocation minus actual claim plus declared overweight. Never subtract twice. Suppress ambiguous rows.|H|Yes where verified|H|H|

## Cody handoff

- H means retained PE form and timestamped Monty fields within existing retention rights. Up to ten prior runs, coverage from mid-2025 per existing enrichment module. No new PE calls. Owner-reported fill rates are separate from this audit. Sparse history cannot represent full career or all rides.
- S and M use the indexed Racing and Sports host in SAMPLES. Paths /horse-racing-results/australia/{venue}/{YYYY-MM-DD}/r{n} and /form-guide/thoroughbred/australia/{venue}/{YYYY-MM-DD}/R{n}/speedmap. Match table headers, filter to requested race before joining (results can span a meeting). Verify first vs second ordinal and cumulative vs interval timing before using. Do not treat a duplicated time as two splits. Select runner link separately from parent text. Owner's circa-2016 archive lead unverified. Copyright, reuse unclear.
- G uses puntcdn.com/form-guides-sportsbet/{YYYYMMDD}_{venue}_{id}.pdf or /form-guides/{YYYYMMDD}_{venue}_{id}_booklet.pdf. Resolve opaque ID from publisher links. Split by race and numbered horse under Gear Changes. Parse OFF AGAIN before AGAIN. Confirm against declarations, not past-run notes. Copyright, no ongoing licence established. [RA terms](https://www.racingaustralia.horse/AboutUs/TermsOfUse.aspx) prohibit automated collection. GearChanges.aspx is manual reference only. RSS search returned no verified time-stamped feed.
- SA www.racingsa.com.au/files/{id}_{codeDDMMYY}.pdf or /assets/downloads/{CODEDDMMYY}.pdf (2023–24). NSW www.racingnsw.com.au/wp-content/uploads/stewards_reports/{DDMMYYYYCODE}.pdf (2016–17). QLD www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/{code}/{YYYYMMDD}/stewards-report (2026). VIC www.racing.com/form/{YYYY-MM-DD}/{venue}/[race/{n}/]stewards-report (2026, may require JS). Segment race headings and horse paragraphs, preserve negations and distinguish interference caused vs suffered. State copyright applies. [NSW](https://www.racingnsw.com.au/terms-conditions/) personal use, no republication. Confirm rights before retention for every publisher.
- F Racing Queensland RacingFile.ashx?path=/ThoroughbredMeetingFiles/frm_{CODE}_{YYYYMMDD}.pdf or fra_ variant. QP and QS resolve actual PDF hrefs from [RQ index](https://www.racingqueensland.com.au/industry/thoroughbred/thoroughbred-sectionals), folders ThoroughbredPositionMap and Sectional. Prefer linked CSV for production validation. Map images require visual verification. RQ guide personal use, commercial consent required. Check each file separately.
- T legacy Tasracing /wp-content/uploads/{YYYY}/{MM}/{YYYY-MM-DD}_{venue}_Stridemaster-details-simple.pdf on indexed test host only. Parse by horse, barrier and distance header. [Daily Sectionals replaced StrideMASTER in 2026](https://tasracing.com.au/news/new-sectional-provider-for-tasmanian-thoroughbred-racing). Current feed and licence unconfirmed.
- Join local meeting date, jurisdiction, venue, race, runner number and normalised name. Reject collisions, scratches and revised declarations after cutoff. Preserve publication and first-seen times separately. Fail closed for undated retrospective changes. No bulk ingestion authorised.

## Acceptance

Three distinct pages per source. Check attempted, fetched, parseable denominator and each numerator. Tables count recognised rows, not independently verified full fields. Reports measure document marker prevalence only, never runner completeness. A zero denominator means unavailable. PDF layout, client-side shells, robots denials, changed markup and selection bias require review before promotion. No raw retention or uploads. Only aggregate evidence in Actions. Owner R review to reconcile results after dispatch.
