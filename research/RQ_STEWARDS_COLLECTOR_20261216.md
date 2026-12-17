# Queensland stewards collector · 16 December 2026

First collector in the owner’s §7 sequence. The [source and permission audit](https://github.com/Spankman/Monty-Racing/pull/799) and [retained probe](https://github.com/Spankman/Monty-Racing/actions/runs/49697849973) support Racing Queensland / QRIC personal, non-commercial use. Original HTML is retained unaltered as gzip on the private archive’s `factor-research` branch only. The PR fixture is synthetic and follows the observed layout. The offline PR job receives no archive credentials.

- Calendar: `https://www.racingqueensland.com.au/racing/full-calendar/<year>/<month>`. Read only thoroughbred meeting links. The report path is `/racing/full-calendar/thoroughbred/meeting/<code>/<yyyymmdd>/stewards-report`.
- Records: `stewards/<YYYY-MM-DD>/<meeting-code>.json`; private originals are under `raw/rq-stewards/`. Contents include the source URL, SHA-256, observation time, meeting code, race number keys, runner names and comments, and matching incident mentions. Track rating, rail and penetrometer appear where parsed. These are sparse *commented-runner* records. Absence does not establish a clean run. Mentions of veterinary checks, gelding or gear are not verified findings or changes. A post-race report observation time does not prove when a historical report first became available to a subsequent-race decision.
- Resume: `state/rq-stewards.json` and `coverage/rq-stewards.json` are committed with their associated records. Coverage reports comment rows, field fill percentages, robots skips and latest failure statuses. For historical backfill dispatch one month at a time from January 2020. Successful reports are skipped on reruns; unpublished/error rows can retry. Archive checkpoints are committed every ten attempted reports and at the end of each month. The 21:35 Brisbane schedule revisits today and the prior three dates.
- Robots rules are retrieved per run before calendar or report requests. Denials and unavailable rules are logged. The collector uses the identified agent, a three-second minimum interval, one Queensland host, and no redirect following. It does not call Racing Australia, Racing & Sports or paid providers.

Acceptance: offline test job green, then an owner-approved dispatch on the default branch for each of the two retained sample dates before backfill. Check private raw/parsed SHA linkage, preserved headers and incident rows, aggregate logs, and rerun checkpoint behaviour. The GitHub workflow uses the existing private archive token. No raw or parsed rows are put in logs, artifacts or this repository. Sectionals and the later collectors remain separate PRs.

## Sample reconciliation before backfill

The first samples enrolled 12 meetings and parsed six. Replaying the five retained failures with the corrected parser recovered Gold Coast (8 races, 52 comments), Atherton (5, 24), Longreach (5, 37), Middlemount (5, 32) and Mackay (8, 70). Distinct variants include the combined regulator/report heading, expanded metre units, and two parenthesised distance formats. Explicit cancellation/postponement and empty notices are tracked separately.

Innisfail's 21 February report returned HTTP 404. The collector preserves that status unless a robots-permitted, successful fetch confirms the same official meeting and its report is explicitly unavailable or its meeting page has no report link. It retains the corroborating page privately. A network failure, unavailable robots file, or generic landing page leaves the 404 unresolved.

Run the default-branch workflow with `verify_samples=true` to cover only 21 February and 25 July 2026. The job checks the five and seven previously observed meeting keys respectively plus any newly found keys. Both dates need only parsed reports or evidenced terminal statuses. Then dispatch one month, 1–31 January 2020, and review its scoped coverage before considering another month.

## January 2020 recovery · 17 December

Run 49736674926 printed cumulative totals. Its January scope had 44 discovered meetings, 27 stored reports, eight parser failures, three abandoned meetings and six report 404s corroborated by an official meeting page. The six January pages showed five barrier trials and one abandoned meeting. Of the six other no-report records in the aggregate, four were December 2026 trials and two showed a separate summary document but no report link at the time of capture. A separate summary is not proof of a full report.

Replayed only January's eight failed reports. Legacy variants included “Race Day Stewards’ Report”, a regulator heading without a report title, race titles beginning with a currency amount, mixed-case runner names and attached dash separators. January now has 35 parsed reports, 1,516 runner-comment rows (898 with at least one incident mention, 59.23%), four abandoned meetings, five trials and zero parser failures. The pre-existing parsed reports were counted from retained JSON. Originals were preserved.

After owner merge, use the existing workflow with quarterly mode and dates 2020-02-01 to 2020-04-30. Start one window at a time. A private acceptance receipt gates the next window. The final window is November–December 2023. The first quarterly run records the robots fingerprint; subsequent windows stop on any change, unavailability or disallowed route. Acceptance also stops for incomplete calendar coverage, unresolved non-parser failures, or more than 2% parser failures among stored plus failed report pages. Yearly counts live in private coverage/rq-stewards-yearly.json. Incident percentages count uniquely flagged comment rows and use only rows with an available union count, not the entire starting field.


## Abandonment recheck · 17 December 2026

The former fallback searched site-wide meeting-page text and picked up unrelated news. The collector now accepts an abandonment or postponement only from the page’s meeting-specific header and status, a complete structured race list with all races stopped, or the scoped stewards report body. The quarterly run will not write an acceptance receipt if any month's abandonment rate exceeds 5%. The existing robots and 2% parse gates still apply.

All 75 retained and hash-verified meeting pages were examined offline. Forty-two classifications were supported, and 33 were corrected: 23 barrier trials, nine pages with no linked report after the recorded 404, and one unresolved report link (Doomben, 29 February 2020). No full report was retained among those 75 pages. February remains over the cap at 10/60, March at 8/63, and partial April at 24/57. Do not resume the current quarter or advance subsequent quarters while the stop is active.

New reports retain the original comment, conservative incident attribution (victim, cause, own_action, unclear), negation and adverse/routine vet classifications. The sparse-comment feed marks runner_roster false. A flagged mention remains research evidence. It neither verifies a causal interpretation independently nor establishes when historical text became available.

## Verified abandonment stop-rule amendment · owner, 17 December

This supersedes the prior monthly abandonment-rate stop. Only unverified abandonment or no-report dispositions and unresolved report links count toward the monthly 5% stop. Verified abandonments may occur at any rate. Retain the wording supplied by the meeting where a reason is stated, and count trials separately. The existing robots rules and quarterly 2% report-parse threshold still apply.

Resume 1 February–30 April 2020 once the revised workflow is on the default branch. It skips stored reports and verified terminal records. Doomben on 29 February can retry its report path only after the robots check. A failed retry preserves the retained official meeting evidence and unresolved status. Previously observed coverage has one unverified case out of 51 February non-trial meetings and none in March or partial April. The partial archive is not a completed-quarter receipt.

An accepted quarter posts one aggregate line to #260. The optional continue_quarters input queues the next window only after the accepted receipt and aggregate comment, sequentially through November–December 2023. Leave it off for one window only. If the continuation step errors after posting the comment, inspect the Actions runs before manually dispatching the next window to avoid duplicates.
