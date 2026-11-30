# Monty V8 independent review · 30 November 2026

Reviewed both files in the preserved V8 submission at `045bc0199c11a2d7f801a1784ffbb518a3e02398` against main `43d23daca6b28fc922f64ef20ec144360907e2b0`. The checked-in handover identifies a transcription with formatting edits and a deliberate removal of market probabilities masquerading as V6 scores. The unedited Grok artifact was not verified. The preserved branch remains the review specimen and was not edited.

## Comparison and gaps

| Dimension | Main with official frozen V6 | Main with research V7 | Preserved V8 specimen |
|---|---|---|---|
| Architecture and maintenance | Shared production acquisition and operational contracts | Same transport, different pinned scorer | Small CLI but duplicates snapshot, validation, command parsing and receipts with weaker contracts |
| Reliability and recovery | Bounded queue and lookup retries, explicit failure handling | Shared | No retries or terminal receipt if scoring raises |
| PuntersEdge and verification | Live adapter, named book, acceptance reconciliation and evidence gates | Shared | Capture always returns None. No adapter, condition or scratching evidence |
| Coverage and freshness | Per-race omissions and 300-second quote gate plus pre-jump freeze | Shared | No coverage reconciliation. Local wall clock replaces upstream observation. Invalid runner can abort the whole card. Missing scratching state treated as active |
| Best bets and ruffies | Qualification and shared ticket rules | Research output under separate attribution | Hard-coded NO BET with no assessment or single-race override |
| Daily and single | Shared strict command parser and scoped scoring | Scoped shadow execution | Partial command and race zero become daily. Single validator ignores requested identity. UTC default conflicts with Brisbane race date |
| Private delivery and C | Commit-bound private receipt, verified retrieval and read-only status | Shared | Plain local runner JSON. Second-resolution paths can overwrite same-second outputs. C displays placeholder and creates a directory |
| API credits and latency | Recorded hosted usage and timing | Can share one capture with V6 | No API call or score exists to benchmark. V6-only could save inference time but shared capture means no inherent credit savings |
| Prediction | Genuine frozen model | Separate research model | Scorer raises NotImplementedError. If V6 were reused on identical inputs, simplification alone would not change its predictions |

## Executed smoke checks

Five isolated Python CLI invocations against the preserved specimen, with separate temporary result directories and no network. RM6 daily and RM6 Tamworth 1 both exited zero and wrote DATA_BLOCKED. C exited zero, printed a placeholder and created the output directory. RM6 Tamworth and RM6 Tamworth 0 both exited zero and wrote unscoped daily forecasts. These are reproduced behaviors, not successful inference. No archive backtest, timing comparison or live provider test can validate this specimen because acquisition and scoring are absent. No credits consumed.

## Recommendation

Retain the specimen as research provenance. Do not adopt the standalone runner. Consider a thin V6-only operational profile for V9 only if replay with the same immutable inputs shows equivalent selections, ticket and receipt behavior and a meaningful latency or maintenance improvement. Keep V7 separately attributable and adopt predictive components only on independent chronological and prospective evidence. Reuse main's current adapter, scoping, evidence gates, betting and private receipt pipeline. No production changes or substitute V8 implementation in this review. An unedited Grok submission is needed to verify completeness and attribution before claiming a full original-source review.
