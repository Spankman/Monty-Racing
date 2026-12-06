# IDEA-015: Jockey booking upgrades
Status: PROPOSED | Proposed by: Claude, 2026-12-06 | Owner-of-test: Work (ChatGPT)

## Idea
Flag runners whose booked jockey is a clear upgrade on their recent riders (by the ride table's jockey strike rate, metro vs country), especially top jockeys taking an outside ride in a weaker race.

## Why it could make money
Stables book top jockeys when they expect to win; the booking is public but its information is often under-weighted against form.

## How to test
Use the 66k-ride connections table chronologically: jockey quality at booking vs previous rides, outcome vs SP, by tier and price band. Compare with the existing jockey_changed feature (V6 inputs) to avoid double counting.

## Success means
Upgrade bookings outperform their price on held-out data beyond what V6 already captures.

## Cost and risks
No credits (data held). Risk: overlap with existing features; survivorship in jockey ratings (compute only from past rides).

## Review log
- 2026-12-06 Claude: proposed (owner invited new ideas). Reviewer: please try to break it.

- 2026-12-06 Work: Independent challenge: Strong jockeys get stronger mounts. Compare marginal changes at the same price and class with dated declarations and a prior-only rider-benchmark.

## Results

**Work-owned evidence audit, 6 Dec.** Read the existing private ride table at published blob `4f0601904bd5e8e478e5708db4f2d415dc89b084` (verified Git blob hash). 66,343 rows, 24 Sep 2022–30 Nov 2026, 66,337 non-null jockey records and 15,412 non-null trainer records. Fields: ordinal, jockey, trainer, outcome, market probability. No horse/race ID, official rider declaration timestamp, market tier, or previous-rider link. This supports strictly historical population-level rider ratings. A booking upgrade itself needs a separate canonical horse, race and dated rider crosswalk. Prior FormFav keyed test covered 92/416 runners with no accuracy or ROI result. Preserve current jockey-change and connections inputs. Do not join rider/date to individual bets. Matched decision-time sample, incremental calibration, ROI and CLV remain unavailable. No new data acquired or published. Zero credits.
