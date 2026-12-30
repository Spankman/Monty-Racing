# Thoroughbred Stewards Reports – NSW & VIC URL Patterns
**Date:** 17 December 2026  
**Researcher:** Grok (Monty Racing research note)

---

## 1. Racing NSW (racingnsw.com.au / Racing Australia hosted)

### URL Pattern
```
https://www.racingaustralia.horse/PostStewardsReports/DDMMYYYYTRACKCODE.pdf
```
- `DDMMYYYY` = day/month/year (e.g. 11122026 for 11 Dec 2026)
- `TRACKCODE` = short code for the track (e.g. CANT, RHIL, WYNG, ALB_, NCLE, KEMP, W_FM, RAND, CANB, etc.). Codes are generally 4 characters, sometimes with underscore.

**Index page (lists all meetings with direct PDF links):**  
https://racing.racingnsw.com.au/FreeFields/Race_Diary_Stewards.aspx  
Colour coding on the diary: Blue = Metropolitan, Purple = Provincial, Green = Country.

### Format & Content
- **Format:** PDF
- **Content:** Full race-by-race stewards report. Comments are recorded for horses that had incidents, poor performances, veterinary issues, riding infringements, etc. Not every runner receives a written comment if nothing noteworthy occurred. Includes weather, track, rail, stewards panel, swab lists, and a SUMMARY section (fines, reprimands, suspensions, bleeders, trials, certificates).

### Real Example Links

| Type | Date | Track | Link | Status |
|------|------|-------|------|--------|
| Metro | 11 Dec 2026 | Canterbury Park | https://www.racingaustralia.horse/PostStewardsReports/11122026CANT.pdf | CHECKED |
| Provincial | 16 Aug 2026 | Wyong | https://www.racingaustralia.horse/PostStewardsReports/16082026WYNG.pdf | CHECKED |
| Country | 16 Jun 2026 | Albury | https://www.racingaustralia.horse/PostStewardsReports/16062026ALB_.pdf | CHECKED |
| 2020 archive | 17 Dec 2020 | Corowa | https://www.racingaustralia.horse/PostStewardsReports/17122020COR_.pdf | CHECKED |

Additional confirmed examples:  
- Warwick Farm (metro/provincial): https://www.racingaustralia.horse/PostStewardsReports/24062026W_FM.pdf  
- Kembla Grange: https://www.racingaustralia.horse/PostStewardsReports/20062026K_GR.pdf  
- Royal Randwick: https://www.racingaustralia.horse/PostStewardsReports/27122025RAND.pdf  
- Kempsey (country): https://www.racingaustralia.horse/PostStewardsReports/15122025KEMP.pdf

**Archive depth:** Confirmed back to at least 2018.

---

## 2. Racing Victoria / racing.com

### URL Pattern
No single public PDF URL pattern equivalent to NSW was located.

Meeting-level and race-level stewards reports are accessed via the **race results pages** on racing.com:

```
https://www.racing.com/form/YYYY-MM-DD/TRACK/race/N/results
```
(or the meeting overview at `https://www.racing.com/form/YYYY-MM-DD/TRACK`)

On results pages there is a **Stewards'** tab/column. Reports appear to be rendered as HTML within the page.

**Supplementary / follow-up reports index:**  
https://dxp-static.racing.com/integrity/stewards/stewards-reports/index.html  
(This page loads dynamically and lists supplementary stable advice and some follow-ups.)

Inquiry / penalty reports are also published as news items on racingvictoria.com.au and racing.com.

### Format & Content
- **Format:** HTML (embedded in race results pages)
- **Content:** Race-by-race stewards comments (incidents, poor performances, veterinary findings). Full formal reports for major inquiries appear as separate news articles. Not a complete list of every runner unless something was noted.

### Real Example Links

| Type | Date | Track | Link | Status |
|------|------|-------|------|--------|
| Metro | 24 Oct 2026 | Flemington | https://www.racing.com/form/2026-10-24/flemington/race/6/results | UNVERIFIED (JS-heavy page; Stewards' column confirmed present in source) |
| Metro | 6 Jun 2026 | Flemington | https://www.racing.com/form/2026-06-06/flemington | UNVERIFIED |
| Provincial / Country | — | — | Access via same results pattern once meeting date/track known | — |

**Index:** Partial index exists at the stewards-reports URL above (supplementary focused). Main reports are found by navigating to individual meeting results pages on racing.com.

**Archive:** Results pages exist for historical meetings; depth not fully verified in this pass.

---

## Notes
- NSW reports are the cleanest public archive (direct PDFs + diary index).
- VIC reports require navigating race results pages; no equivalent bulk PDF directory was found.
- All links above that are marked CHECKED were confirmed via page content or search snippets showing the actual stewards report header, date, track and content.
- Do not invent track codes. Codes can be discovered from the Racing NSW Stewards Diary index page.

**Stopped here** – sufficient for NSW; VIC pattern documented at the level available without deeper authenticated/JS rendering.

---

## Terms & robots check — 30 December 2026 (owner request)

**No reports fetched or stored.**

| Jurisdiction | Verdict | Notes |
|--------------|---------|-------|
| VIC (racing.com) | **NO** for automated | robots.txt Allow: /; terms prohibit robots/bots/scrapers/crawlers + database/archive creation. Personal non-commercial download OK. |
| NSW | **NO** | Systematic PDFs on racingaustralia.horse (off-limits). No equivalent current pattern on racingnsw.com.au. |
| WA (racingwa.com.au) | **GO with conditions** | Static PDFs; covered by RWWA terms (limited licence). robots.txt unreachable (503). Personal non-commercial only. |
| TAS (tasracing.com.au) | **GO with conditions** | hubfs PDFs; robots allow most; terms allow view/download for caching/personal use only. |

Ledger: 2026-12-30 VIC stewards automated=NO (terms ban bots/archives); NSW=NO (RA host off-limits, no own-domain pattern); WA/TAS=GO w/ personal-only conditions. No reports fetched.

Permission email for NSW drafted and posted on issue #260.
