# Single-race latency • 19 December 2026

Owner authorised deployment on 19 December · [#837](https://github.com/Spankman/Monty-Racing/issues/837) · [#260](https://github.com/Spankman/Monty-Racing/issues/260)

Base d05fadb158b6e03db64639fb84f26248065ca460. Tested code b1b145a624278eb1fea64b525bdebf9f82a31d04. No workflow edits, changes to engines, licence settings, daily capture or settlement. Zero provider requests. No owner runner changes.

## Historical measurements

GitHub issue creation to last delivery log in seconds. Fetch is included in runner time. Setup starts when the operate job starts and ends at command processing. Remaining time includes issue checks, lookup, running acknowledgement and logging.

| Issue / operate job | Before operate | Setup | Runner | Fetch | Publish | Delivery | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| [708](https://github.com/Spankman/Monty-Racing/actions/runs/48936832109/job/150512091471) Dec 12 | 14.84 | 17.30 | 28.766 | 8.128 | 3.650 | 0.821 | 67.656 |
| [709](https://github.com/Spankman/Monty-Racing/actions/runs/48938243598/job/150516764165) Dec 12 | 24.59 | 14.80 | 56.932 | 8.565 | 4.296 | 0.913 | 103.921 |
| [836](https://github.com/Spankman/Monty-Racing/actions/runs/50424942446/job/155584165388) Dec 19 | 26.72 | 12.54 | 28.183 | 7.859 | 4.040 | 0.935 | 74.849 |

Historical p50 74.849 s, nearest-rank p95 103.921 s (n=3, maximum). Two prior Saturday single-race requests reached scoring. Invalid #707 is excluded. The small sample cannot establish a trend. In #836, 38.26 s elapsed before processing, and runner time outside provider fetch was 20.324 s. No post-change live measurement. Both 2–5 s retained and 10–20 s live targets remain unproven.

## Implementation

One race pointer in the same atomic results commit as request and immutable evidence. No new branch write for indexing. Later blocked runs supersede prior pointers for that key. Pinned publication reads run concurrently, reducing the normal metadata path from five sequential calls to two rounds before writes. The branch update remains non-forced.

C and explicit readbacks remain read-only. A new selection cannot reuse an already completed earlier capture, even if the ticket has time left. Pending identical requests remain deduplicated. For overlapping requests only, validated owner issue ingress tries a direct lookup before provisioning scoring. Exact request equality except submission time, same V6 code revision, both model pins, country, venue, race, day, source, actual observed price time, acquisition, advertised jump, PNG validity and private commit are required. Existing receipt and forecast bytes are hash checked. Only identical ticket intent can reuse the private PNG and text, with no new selection, extra alternative or change to requested exotic legs. The original private evidence stays at its commit. The new immutable request record must succeed before the terminal comment. Recheck expiry on POST retries.

Hits bypass the second runner, its lane queue, V7 checkout, Python setup, runtime restore, private history fetch and inference. Misses retain the dedicated single-race lane, current deduplication and provider policy. No new silent fallback. Unchanged legacy recovery applies on misses. Cold traffic incurs a pointer read. The fast path is limited to owner issue submissions. Manual dispatch and daily requests retain their normal path. A fresh source with the enhanced jump field is required after release.

## Measured replay

| Scope | n | p50 | nearest-rank p95 |
|---|---:|---:|---:|
| Existing lookup through comment construction, in-memory transport | 1,000 | 0.438 ms | 0.678 ms |
| New lookup through comment construction, in-memory transport | 1,000 | 0.579 ms | 0.890 ms |
| Full warm handler, simulated remote reads/writes | 1,000 | 0.742 ms | 1.018 ms |
| Fresh Python process including fixture load and lookup | 30 | 113.468 ms | 147.181 ms |
| GitHub connector read of retained request then parallel forecast and receipt | 10 | 777.5 ms | 1,046 ms |

Connector samples in milliseconds were 1046, 786, 667, 745, 896, 769, 970, 968, 661, 654. All bytes matched. The original request index represented the new pointer payload. This excludes Actions startup, authorisation, writes and delivery. Local median compute increased by 0.141 ms. The expected saving comes from avoiding the second job and network calls. No end-to-end improvement is inferred from local timings.

Private #836 forecast, PNG and receipt SHA-256 verified at original pinned commit. Replay uses public results request 836 plus its two referenced JSON files. It checks original digests before adding the verified scheduled start from the private forecast and recalculating fixture hashes locally. No private fixture committed. Concurrent submission at 01:24:40 UTC. Time frozen at 01:25:12 UTC Dec 19. No current prices inferred.

## Verification

61 targeted offline tests passed on Python 3.12.16. Includes real retained evidence with controlled fault injection, wrong country, meeting, race, version and intent, missing PNG, mismatched hash, source, duplicate, stale, future, jump, write conflict, expiry after write, duplicate terminal, single-lane miss, atomic publication, daily bypass and existing approved PNG/exotic tests. Full repository suite and hosted execution remain untested.

Set MONTY_836_ROOT to a local checkout containing requests/836.json and its referenced public forecast and receipt. Missing fixtures skip retained cases. Run from repository root with the existing test dependencies.

```bash
export MONTY_836_ROOT=/path/to/retained-results
python -m unittest test_race_index test_monty_operations.{CommandTests,TransportTests,SchedulerTests,IssueDeliveryTests,StageTimingTests,ConnectorClientTests,WorkerFailureTests} test_private_delivery.{PrivateClientTests,SingleRacePrefersFresh} test_private_delivery.PrivateDeliveryTests.test_scoped_slip_has_complete_exotic_and_matching_copy test_retained_single
python bench_single_837.py
```

## Home runner and rollback

A preloaded dedicated trusted service could remove repeated provisioning, but the local interpreter experiment does not measure the home machine. A standard self-hosted Actions runner still queues jobs. Never expose a persistent credentialed host to arbitrary public PR code. Require approved immutable code, a restricted owner-only queue, checked model pins, health and capacity checks and exclusive ownership of each request before routing. No second capture after ambiguous failure. No home machine capacity verified. Leave disabled and retain hosted operations.

To roll back after deployment, revert the reviewed change as a unit. Existing workers ignore the additive pointers and jump field. Keep private receipts and immutable request evidence intact. Verify the original lane on retained fixtures. No replay of paid requests.
