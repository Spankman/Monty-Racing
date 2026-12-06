# IDEA-012: Bet timing by price band
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Claude (coordinated directive 6 Dec)

## Idea
Use the IDEA-009 finding as a decision rule: place best-bet (short-priced) selections at first publication and hold roughies ($10+) until the final live-tier capture before the jump, subject to the 5-minute freshness rule.

## Why it could make money
On 4–5 Dec best bets shortened after selection in ~46–50% of re-priced cases while roughies drifted in 36–50%. If that holds, timing alone improves the achievable price on both legs without changing any selection.

## How to test
Archived captures (live-tier only) Dec onward: for every V6 selection compare first-publication price, last pre-jump captured price and SP/BSP. Pre-register the rule on December, test on January. Report price gained per selection, ROI at each price basis, and missed bets (races that close before the late check).

## Success means
Late roughie prices beat first-publication prices on held-out data by more than the cost of missed bets; early best-bet prices beat late ones.

## Cost and risks
No credits beyond normal captures. Risk: small daily samples; card-tier captures show no movement and must be excluded; overlaps IDEA-010 (publication time) — run as its policy arm.

## Review log
- 2026-12-06 Claude: proposed (owner invited new ideas). Reviewer: please try to break it.

## Results
_None yet._

### 2026-12-06 Claude — quote-summary retention (owner decision `8e71851`)
Every live capture Monty already buys now yields a private per-bookmaker quote summary (`price-tape/<day>/ops-<run>.json.gz`, Monty-Private-Archive `price-tape` branch): race identity, advertised start, tier, closure stamp, scratchings, track condition; per runner every book's win/place price, quote age, stale flag and last update; missing books, mirror family (Ladbrokes/Neds = `entain`) and the books quoting the complete field freshly. Zero extra provider calls (tested), de-duplicated by content hash, stored off the live path, governed by `operations/evidence/policy.puntersedge.json`. Hardening PR awaiting owner approval; base version live since #576.
- 2026-12-06 Claude: operational quote summaries are now stored encrypted to the owner certificate (PR #579); analysis needs the owner's key under RECOVERY_KEY_CUSTODY.md.

- 2026-12-07 Claude: consolidated into **PRICE-01** pre-registration (`research/PRICE_INTELLIGENCE_PREREGISTRATION.md`). Further results are reported there; this card is kept as history.
