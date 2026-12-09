# 9 December coverage correction · Cody

Base: `24f65deafddf11caa20c5976f0fb7a872d452ee2`. Evidence is retained production only. Private blobs: coverage `5f110cc6d32ab1c776e5ba0372f402ea9f1cd9e4`, index `83e273658b0e48d17deec2c8840a58275a5a6059`, early slip `9d60648cba2fc0a33c54e304bb1b4f98e0d8fadd`.

The provider's generic horse category was treated as thoroughbred by discovery and the price board. Dated acceptances did not check the discipline either. Once added, rows with incomplete bookmaker fields remained live recovery candidates. The initial 59 denominator included eight Taree races that the owner confirmed were outside the thoroughbred programme. The later 68 denominator also included nine Q1 Lakeside rows. Neither venue had a V6-scored entry in the pinned index. The price-field omission reasons did not establish racing code.

| Meeting | V6-scored identities in the retained index |
|---|---:|
| Ascot | 8 |
| Ipswich | 8 |
| Launceston | 9 |
| Sandown | 7 |
| Strathalbyn | 7 |
| Wagga | 6 |
| Wyong | 6 |
| Total | 51 |

At index update 02:19:46 UTC, each of the expected 51 identities had a V6 SCORED assessment. Each of retained runs 48205789521 and 48211702043 has the same count on its own. No original 49-row index snapshot was available in this comparison, so the two earlier unindexed identities and the reason for the historical difference remain unverified. The retained evidence supports 51 indexed assessments against the owner-confirmed programme, including indicative scoring. It does not certify a fresh-price or independently complete national inventory. Independently fetching the official calendar was unavailable from this environment. Existing reports should use 51 expected and 51 indexed on this retained snapshot, with 17 separately excluded; no national verification badge is warranted.

The patch checks explicit racing codes on events, acceptances and board rows, propagates a contradictory event/declaration code to board rows sharing the provider race ID, and blocks the dated venues before a targeted provider request. The dated correction is intentionally limited to 9 December. Coverage preserves excluded rows separately, removes them from the recovery denominator, and keeps the original archive untouched until an approved write. Maiden, 2YO and small-field labels stay as before. A$0, zero paid provider calls. Five local tests passed. No merge or deployment.
