# SOURCE_TERMS_20261216.md

**MONTY: GROK small job — Owner 16 Dec 2026**  
Checked robots.txt (User-agent: *) and website terms/copyright pages for personal/private research use of free public data paths.  
No guessing. Marked CHECKED or COULD NOT OPEN.

## 1. racingsa.com.au and countryracingsa.com.au
**robots.txt (CHECKED racingsa.com.au):**  
User-agent: *  
Crawl-delay: 10  
Disallow: /cpresources/  
Disallow: /vendor/  
Disallow: /.env  

**countryracingsa.com.au (CHECKED):**  
User-agent: *  
Disallow: /modules/  
Disallow: /email_share/share  

**Relevant paths (/files/ PDFs, /race/gear-changes/):** Allowed (no matching Disallow).  
**Key terms (CHECKED — Racing SA Website Terms of Use PDF):**  
"Racing SA holds the copyright to this website. Racing SA grants you a limited licence to download this website for personal use only. You are not permitted to reproduce or alter this website, or any copy of it, for any other purpose without the prior express written consent of Racing SA."  
**Verdict:** ALLOWED (personal, private research) — with caveat that reproduction/redistribution requires consent. Automated personal fetch of public PDFs for private archive is within the personal-use licence.

## 2. racingwa.com.au and static.p.racingwa.com.au (/race-files/)
**robots.txt:** COULD NOT OPEN (429 / 403 on attempts).  
**Terms:** COULD NOT OPEN dedicated terms page.  
**Verdict:** UNCLEAR (could not verify robots or terms). Public race-files appear served; treat with caution until confirmed.

## 3. tasracing.com.au (/hubfs/)
**robots.txt (CHECKED):**  
User-agent: *  
Disallow: /_hcms/preview/  
Disallow: /hs/manage-preferences/  
Disallow: /hs/preferences-center/  
Disallow: /*?*hs_preview=*  
Disallow: /*?*hsCacheBuster=*  

**Relevant paths (/hubfs/):** Allowed (no matching Disallow).  
**Terms:** No dedicated website terms page found that addresses automated access or scraping. Standard Conditions of Approval documents concern race field information publication (commercial).  
**Verdict:** UNCLEAR (robots allow; no explicit personal-use or scraping clause located).

## 4. breednet.com.au (/trial-results/, /race-results/)
**robots.txt (CHECKED):**  
User-agent: *  
Content-Signal: search=yes,ai-train=no,use=reference  
Allow: /  
(plus specific bot Disallows for training crawlers; Disallow: /admin/ etc.)  
No Disallow for /trial-results/ or /race-results/.

**Relevant paths:** Allowed.  
**Key terms (CHECKED — breednet.com.au/terms.html):**  
"This site is for your personal, non-commercial use only."  
"Any reproduction or redistribution of this site or the Content is prohibited and may result in civil and criminal penalties."  
**Verdict:** ALLOWED (personal, private research) — non-commercial personal use only; no reproduction/redistribution.

## 5. racingqueensland.com.au (stewards-report pages, RacingFile.ashx)
**robots.txt:** COULD NOT OPEN (403).  
**Terms:** No dedicated website terms of use page located that addresses automated access, scraping or reproduction of stewards/sectional content. Rules of Racing documents address horse IP, not website data.  
**Verdict:** UNCLEAR (could not verify robots; public pages and PDFs are served without login).

## 6. racingnsw.com.au (stewards reports)
**robots.txt (CHECKED):**  
User-agent: *  
Disallow: /wp-admin/  
Allow: /wp-admin/admin-ajax.php  

**Relevant paths (stewards reports):** Allowed.  
**Terms:** No dedicated scraping/personal-use clause located in quick search.  
**Verdict:** UNCLEAR (robots allow; terms not fully verified for automated personal use).

## 7. racingvictoria.com.au and racing.com (stewards reports)
**robots.txt (CHECKED both):**  
User-agent: *  
Allow: /  

**Relevant paths:** Allowed.  
**Terms:** No dedicated website terms page found addressing automated access or scraping.  
**Verdict:** UNCLEAR (robots fully allow; no explicit prohibition located).

## 8. hoofmetrics.com
**robots.txt (CHECKED):**  
User-agent: *  
Allow: /  
Disallow: /api/  
(specific AI/SEO bots Disallow: / entirely)

**Relevant paths:** Allowed for general User-agent *.  
**Key terms / about page (CHECKED):**  
Site presents itself as free public research: "The core of HoofMetrics is free to read... published openly." "HoofMetrics is an ongoing research project."  
No explicit scraping prohibition found.  
**Verdict:** ALLOWED (personal, private research) — free public data, research framing.

---
**Summary:**  
- Clearly ALLOWED for personal private research: Racing SA (with personal-use licence), Breednet, HoofMetrics.  
- UNCLEAR (robots allow or not verified, no explicit ban): Tasracing, RQ, Racing NSW, Racing Victoria/racing.com, Racing WA.  
- No site returned an explicit NOT ALLOWED for the listed public paths under User-agent *.  

Raw data remains for private archive only. Claude to open PR.
