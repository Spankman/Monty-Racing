# Automatic daily settlement · 9 December · Cody

Owner directive #260. Base `e9ab093a09f4a75675cb9490ee0b00e60ca20572`. Existing private per-run receipts, race index, official cached snapshot input, simplified scorecard and #638 missed-schedule fallback remain the shared implementation.

The publisher now binds the exact final per-run combined board, slip and derived forecast in the receipt after rendering. It records daily or individual scope and the renderer clock. The receipt does not authenticate delivery time or actual jump time. Each final board revision remains at its original run path, and the mutable latest pointer is stored separately. The private writer checks the original receipt at the pinned parent on every retry before advancing the ref. This guards against a concurrent writer replacing that run. Git evidence is tamper-evident and access-controlled.

The cached nightly lane now discovers historical snapshots even when their dates are outside the seven-day window and no daily card exists yet. Future snapshot dates are ignored. The existing receipt, snapshot and scorer fingerprints still make unchanged cached replay idempotent. A legacy card without receipt hashes may now be reconciled against original receipts. Paid runs retain the existing one-results-date bound. The 19:00 and 23:00 Brisbane schedules and existing fallback are unchanged.

Read-only connector inspection of private cumulative blob `2893941b81789ebac4b8a47a9fe66663ef4ca8f9` confirmed distinct scorecard views, reporting periods, hypothetical amounts, 34 pending results and 14 exotic hits awaiting dividends. The last archived reporting date was 8 December. The corresponding 8 December daily card recorded 61 open rows at blob `a078c8f31267e07cd064b6c2e9e50bb3ad92f83f`. These are artifact-scoped counts and should not be added. No authoritative replacement dividends were available in the checked cache. No paid calls or settlement dispatch were made.

Open acceptance: validate first-publication timing with #564, use exact authority race/runner evidence and official dividends, distinguish updated board revisions from independent recommendations in historical settlement, inventory Black Book publications, and verify the next real late-night run and fallback. Latest SC evidence comes from authenticated private connector reads; no production CLI invocation was needed. Temporary cleanup stays disabled until there is verified permanent preservation of originals and a verified settlement disposition for every candidate. There is no Git history rewrite. No frozen engine or betting-rule change. Additional expenditure A$0.

## 10 December owner rulings and replay

The private nightly commit now writes `register/<day>.json` alongside the daily card and rollup. The ledger freezes the first recorded pick per engine, scope, kind and race and preserves later events as research revisions. The content ID hashes engine, kind, date/venue/race, original run and sorted legs. Exact reruns are idempotent. Older records use a labelled forecast clock where no receipt render clock exists. The newly added explicit planner origin prevents near-jump dispatches entering the owner-requested table. Legacy scope attribution remains limited by available metadata.

Inspected archived daily cards 1–10 December. A targeted replay of the original 8 December Cairns receipts ordered both V7 best-bet slots as one original boxed quinella and one later revision each, excluding the revised slots from settlement. The independent roughie retains its own kind. Thirteen local tests passed. A complete hosted re-settlement over all ten dates remains open.

The existing paid pass can use its next-evening one-date slot for an outstanding late day once; the 23:00 Brisbane pass still uses cached official results. No added schedule or paid slot. The opt-in Plus dividend reader requires a verified identity map, explicit cap (at most 12 credits), Plus, a 12,000-credit reserve and a clock before 1 January UTC. It returns evidence for review. Response validation against a retained payload and automated promotion to verified dividends remain open. No live requests made.

The seven-day cleanup manifest only considers temporary scratch files with byte-identical, independently verified permanent copies. It cannot delete anything. Hosted dry-run scheduling and acceptance remain open. Original receipts, forecasts, snapshots and Git history are out of scope. Black Book nominations are preregistered separately, without backfilling or promoting unverified nominations.

### Legacy publication and replay checkpoint

For Cairns R2 and R1 on 8 December, independently checked the private receipt digests against terminal GitHub comments 7501694101 and 7502249748, and the retained forecasts against those receipts. Both terminal comments predate the corresponding advertised jumps. This establishes that these receipts were announced by those times. It does not establish an independently verified actual jump or the first owner-visible publication for every legacy selection.

A unique clockless legacy receipt may establish an engine and pick for reconciliation with an explicit unavailable-clock marker. Competing candidates with incomplete or indistinguishable ordering remain unresolved. Manual cached read-only replay writes neither scorecards nor manifests and never calls the provider. The nightly cached lane can write a private dry-run cleanup manifest only when a verified private policy file supplies the seven-day window and canonical copy hashes. There is no delete path.

The Plus reader remains disabled. The live `/markets` response shape and authoritative identity/dividend evidence have not been verified, so automatic application of those results remains gated.
