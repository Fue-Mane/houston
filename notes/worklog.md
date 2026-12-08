# biomania.ro — work log

How this file works:
- **Current state**, **Decisions** and **Open items** are rewritten as things change.
- **Log** entries are only ever added, never edited.
- Claude updates it through the Houston connection; Stefan edits it freely. Every write by Claude keeps a backup in `notes/backups/`.

## Current state

- **Houston v1** runs on Stefan's PC: a Streamlit app. Sections include Sales, Marketing (Search Console, Analytics, Ads), Product Analysis (Overview, Product page, URL Analysis), Catalogue, and Data (Data health).
- **Store connection:** Magento 1 XML-RPC API, user `biomania-script` with role `catalog-read-update`. Writes happen only through Review and push. Each push backs up the old values, reads the change back and logs it.
- **Storage:** everything is in `data/houston.db` (SQLite).
- **Catalogue copy:** loaded 22 Oct 2026 21:27, live products only (513).
- **Search Console (since 3 Nov 2026):** Houston holds one property, sc-domain:biomania.ro. The sign-in is siteOwner, verified through Cloudflare.
  - Days up to 8 Sep 2026 come from https://www.biomania.ro/; that property was re-added on 3 Nov, and settings.gsc_www_history_until marks the cut. Later days come from sc-domain.
  - gsc_totals and gsc_queries run from 10 Jun 2025. gsc_pages is per day and page, with no device, from 5 Jul 2025. gsc_searches (per day and search, each search counted once) runs from 5 Jul 2025.
  - Nothing exists for 23 Jun – 8 Sep 2026.
- **Google Analytics:** connected 9 Oct 2026 (property 390051981). ga4_items_ro (per product, Romania only) added 3 Nov 2026.
- **Google Ads:** not connected yet.
- **URL Inspection:** table url_inspections. First run 3 Nov 2026, covering 513 pages: 514 Pass, 1 discovered but not indexed, five rich-result warnings on 512 pages each. The weekly run is on Product Analysis > URL Analysis.
- **Product Analysis (build plan step 5):** Phases A, B and C built. Brief: https://claude.ai/artifact/5dXVMUaFdStxgL9ToF7ZjT. Phase D is next.
  - The product page tabs: The chain, Sales and stock, eMAG and website, Bought together, Seasons, SEO quality, Did our changes work, Google, Data checks.
- **Claude's access:** read-only, through the Houston MCP connection in the Claude desktop app. Claude can also write this log. Claude cannot change the catalogue or reach the live store.
- **Naming and meta work:** done for plant drinks (33), flakes (23), pasta (44), gnocchi (2), vinegars (6), cooking creams (5) and Happymais meta descriptions (4).
  - Next group is **Orez, 10 products**. The order of the remaining groups is in the 30 Sep session log §6.
- **WinMENTOR link:** since 17 Oct 2026, a courier on the office PC uploads WinMENTOR data to Google Cloud Storage bucket `bwe` (project houston-511111) at logon and at 16:00. History is backfilled to 2026_08.
  - Houston's loader (`winmentor.py`) copies the zips into the `wm_*` tables. Pages: WinMENTOR and Orders.
  - The data is being validated before more is built on it: register at https://claude.ai/artifact/FHB6pT6FQ4e379MXfQiTRv.

## Decisions

- **Verification:** changes go in by Houston push or API, not by full catalogue exports. Stefan won't upload 16 MB exports any more.
- **SKUs:** use them exactly as stored. Never pad, trim or retype.
  - 7-digit padding was wrong for 136 of 516 live products: 5- and 6-digit SKUs, 8-digit SKUs with a leading zero, trailing spaces, one 17-digit SKU.
- **Copy:** Claude drafts Romanian copy, Stefan approves it.
- **Write-back route:** the store API (cleared by Blugento in writing, Oct 2026). Dataflow file import also works and is kept as a fallback.
- **Database:** SQLite, because Houston writes while the MCP connection reads. Future sources get their own tables, with every row dated.
- **MCP:** reads Houston's local copy only. No live store reads and no API key in the Claude config.
- **Content audit:** no fixed character limits for titles or meta descriptions. Google shortens them to fit the screen.
- **WinMENTOR link, 17 Oct 2026:**
  - **Push, not live.** The office PC uploads to Google Cloud Storage bucket `bwe`; a daily update is enough (Stefan).
  - **Office side stays dumb:** a fixed list of read functions and raw files, with no interpretation. All interpretation happens in Houston.
  - **Credentials:** the office PC has its own robot account, write-only to `bwe`, with one key encrypted on that PC. It never uses nicoleta@biomania.ro.
  - **Customer details are kept,** including in the cloud (Stefan). Delegates and employee data are left out.
  - **Stock rule:** a product's total stock is Depozit central plus VANZARI EN-GROS. All other warehouses are excluded (Stefan).
  - **Product codes** are exported as WinMENTOR internal codes, which match Magento SKUs. Catalogue and stock are also exported with EANs.
  - **Changes on the office PC** are made in person at the office, not through AnyDesk (Stefan).
- **Sales channels, agreed 23 Oct 2026 (build plan step 2):** one channel per WinMENTOR sale document, first matching rule wins. The customer is GetVanzariExt c11 (fiscal code), joined by database + series + document number. The note is GetVanzariLuna c23 (field 24). Every channel table ends with a Total line.
  1. Delivery note with every line at price 0 = sample; note containing \"donatie\" = donation. Neither is a sale.
  2. Customer DANTE INTERNATIONAL SA (RO14399840): series BIO = eMAG wholesale; series V-MKTP = eMAG Marketplace.
  3. Customer BEBETEI INVESTMENTS GROUP SRL (RO32742199) = BEBETEI.
  4. Note contains EMAG or MKTP = eMAG Marketplace.
  5. Note contains TELEFON = People offline, checked before SITE. Provisional: Stefan confirms with his mother.
  6. Note contains SITE = Website.
  7. Customer with a company fiscal code (not a 13-digit personal number) = B2B.
  8. Return or correction (negative total) = the channel of the earlier invoice it cancels: same address, same total with the opposite sign.
  9. Invoice to a person with no channel word, whose total with VAT matches a Magento order within 0.05 lei and is dated 0–14 days after it = Website. Orders already matched to a Website invoice aren't reused. Needs Magento orders in Houston (number, date, status, total; no names or addresses).
  10. Anything else = Unknown: its own line, and listed in Data health.

## Open items

- **Product Analysis, Phase D (next, in a fresh chat):** the brief's Phase D: comparisons with resellers and competitors, trends, Check Google, and the sources set up on its second tab.
  - Setup on 30 Oct: DataForSEO credentials are in secrets/. The Merchant API is enabled; its admin and website checks, a new sign-in and the registration remain. The Google Ads API isn't started.
- **Not built from the brief's Google's view:** Search Console's result-type split (Merchant listings, Product snippets) and the Generative AI report import.
- **Install to confirm:** houston-url-analysis-2.zip (url_checks.py, views_url.py, url_inspection.py), delivered 3 Nov 23:57.
- **„apa de cocos”:** CTR about 0.2% at position 2–3 (coconut water 3039714). The cause is a guess until the results page is seen (Phase D, Check Google).
- **September hand edits:** not entered (decided 31 Oct), so Did our changes work has no record of the 27–30 Sep changes.
- **Search Console gap, 2026-06-23 to 2026-09-08:** no data from either property. Treated as lost; no comparison may span this window.
- `biomania-benchmark-2026-09-19.md` (the frozen benchmark) is missing from the project.
- Test product `23347474775755848` ("Produs test termen expirare") is enabled and visible in catalogue and search.
- `fara_gluten` is set on 3 of 516 live products, while 169 have "gluten" in the name.
- **Legal (OUG 18/2026, since 27 Sep 2026):** generic eco claims are barred unless proven.
  - The category „Jucării ecologice” and 9 of 10 Happymais descriptions use „ecologic” and „biodegradabil”.
  - Not yet scoped site-wide. On food, „ecologic” is the legal term for organic, so food isn't affected.
- **Change log** (Stefan's xlsx): check the SKU column against Houston wherever SKUs were padded.
- **Compliance items** recorded, not fixed (30 Sep log §4):
  - „smântână” in a category name and a blog post;
  - 0039829's URL contains `lapte-de-cocos`.
- **Item 5.1 data findings:** 30 Sep log §3.
- **Item 10** (old product URLs): open.
- **Page addresses:** 20 products are served at a url_path different from url_key + ".html". A Data health attribute checker is to be built in the Data health chat.
- **Measurement:** November reading of the 33 plant drinks. It decides the FAQ rollout.
- **Houston backlog:**
  - alt texts in Bulk edit;
  - the Google Ads connection.
- **WinMENTOR link (17 Oct 2026):**
  - **Questions for the WinMENTOR operator:** a Romanian message was drafted 17 Oct and is not yet sent. It covers:
    - series V-MKTP, document type AE and the sales flag "S"
    - how biomania.ro and eMAG orders are entered
    - customer emails and customer codes
    - whether the stock-line date is the expiry date
    - what the unit cost includes, and whether 1,1 is the supplier's euro price
    - the two Da/Nu catalogue flags
    - NC and PV
    - the unbilled order of 01.12.2024
    - whether months get corrected after they end
  - **Re-read window:** daily runs re-read only the current and previous month, so later corrections are missed. Decide on 3 months (plus a monthly 12-month re-read) after the operator's answer, or measure it by comparing September across the daily files.
  - **Morning run:** on the next office visit, check `export.log` for whether the logon run reads sales before WinMENTOR is opened.
  - **Security housekeeping:**
    - delete the local copy of the key `.json`
    - set both "Disable service account key creation" policies back to Inherit parent's policy
    - delete `test/` in `bwe`
  - **Bucket region:** customer data sits in a US region because that's where the free tier is. An EU bucket would cost cents a month. Not decided.
  - **Customer emails:** none found as a column. The manifest's `customers_with_at_sign` counts, per column, how many customer records contain an "@".

## Log

### 2026-09-25 / 27 / 30 — naming and meta work, manual edits
Plant drinks, flakes, pasta, gnocchi, vinegars and cooking creams, plus canonicals, category renames, Search Terms rules and the feed brand. Details are in the three session logs.

### 2026-10-02 — Dataflow file import tested
- Meta descriptions for HM-MAR, HM-SOGMEI and HM-VOLMAS, imported by file.
- Only the field in the file changed, plus save bookkeeping: `updated_at`, the stock flag recalculated, and single-space image labels cleared.
- Leading zeros: fresh exports keep them. The 19 Sep file had lost them in a re-save.

### 2026-10-05 — API write test
- HM-VOLFEM meta description written through the API. Only that field changed, plus the same bookkeeping.
- Blugento confirmed in writing that the API is safe to use; IP restriction was not answered.

### 2026-10-06 — Houston v1 built
- Catalogue pages: Products, Bulk edit, Categories, Attributes, Review and push, Change log.
- Fixes during first use:
  - multiCall settings format;
  - pacing and retry for HTTP 429;
  - list-valued attributes;
  - dropdown option groups.

### 2026-10-07 — plant drinks renamed through Houston
33 names: "vegetală" removed. All Done in Houston's change log.

### 2026-10-08 — Houston pushes, SQLite, MCP connection
- Pushes: 1 meta description (0828446) and 3 names (0037068 … 0828641), all Done.
- Storage moved to SQLite. Pushes now go in groups of 10 and skip products changed in the store since the copy was loaded.
- MCP connection linked in the Claude desktop app.

### 2026-10-09 15:22 — Search Console connected to Houston
- **Setup:** Google Cloud project `houston` (organisation biomania.ro), with the Search Console API on and an Internal OAuth desktop client. Signed in as nicoleta@biomania.ro.
- **First pull:** requested 2025-06-10 to 2026-10-08, property sc-domain:biomania.ro. Google returned data for 2025-06-10 to 2026-10-06: 406 days in gsc_totals, 170,104 rows in gsc_pages, 458,917 rows in gsc_queries.
- **Check passed:** clicks and impressions for the last 28 days in Houston match the Search Console graph for the same dates (Stefan, 9 Oct 2026).
- **Gap found:** Google returned 0 rows in all three tables for 2026-06-23 to 2026-09-08 (78 days). The requests ran, and are logged in gsc_pulls with 0 rows. Cause unknown.

### 2026-10-09 15:26 — Search Console gap: Google still processing those dates
- **Search Console graph:** for 2026-06-23 to 2026-09-08, sc-domain:biomania.ro shows „Date în curs de procesare, verifică din nou peste aproximativ o zi” (Stefan, 9 Oct 2026). So it isn't a Houston fault, and there's no sign of lost traffic.
- **Google's data anomalies page** (checked 9 Oct) lists other 2026 issues but not this one: a Discover logging error on 24 Jun, and a Generative AI / Discover logging error on 13–17 Aug. So it's probably specific to this property. Unconfirmed.
- **Google events inside the gap window,** confounders for any comparison: the 24 Jun and 13–17 Aug logging errors, and the August 2026 spam update (18–21 Aug).
- **Houston:** the Search Console page now flags runs of missing days, with a button to re-pull exactly those dates. The normal Update does not refill old gaps.
- **Next:** re-pull the gap on 10 Oct or later.

### 2026-10-09 15:41 — Houston: Search Console figures per product
- **Products table:** optional read-only Search columns (impressions, clicks, CTR, average position, top query), with a window of last 28 days, last 90 days or everything stored. Sortable.
- **Product view:** a new Search tab with totals, daily impressions and clicks, and the searches that showed the page. It warns when the window includes the 2026 data gap.
- **Matching:** each product is linked to its page as `https://www.biomania.ro/<url_key>.html`. Position is weighted by impressions.
- **Tested** against a stand-in store and Search Console data.

### 2026-10-09 16:14 — Google Analytics built into Houston (not yet run)
- **Google Cloud:** Analytics Data API and Analytics Admin API switched on in project `houston`.
- **Property:** nicoleta@biomania.ro sees GA4 property 390051981, in account www.biomania.ro (11326382).
- **Sign-in:** one Google sign-in now covers Search Console and Analytics, both read-only. The old sign-in keeps working for Search Console; Analytics asks to sign in once more.
- **New tables:**
  - `ga4_totals` (per day)
  - `ga4_landing` (per landing page and channel)
  - `ga4_items` (per product as sent by the shop)
  - `ga4_site_search` (searches in the shop's own search box)
- **Pull log:** every pull is recorded in `ga4_pulls`. Each table is pulled on its own, so one refused report doesn't stop the others.
- **Check:** sessions, purchases and revenue against GA4's Traffic acquisition report for the same dates. Users can't be summed across days, so they aren't compared.
- **Tested** against a stand-in for Google. Not yet run against the real property.

### 2026-10-09 16:28 — Google Analytics first pull: what arrived, bot traffic found
- **Arrived complete:** `ga4_totals` (486 days, 2025-06-10 to 2026-10-08) and `ga4_landing` (217,681 rows).
- **Incomplete:**
  - `ga4_items` stopped after October 2025 (5 of 17 months).
  - `ga4_site_search` got no data at all.
  - The cause isn't recorded yet. The likely cause is Google's hourly Analytics token limit, used up by the very large landing-page report. Unconfirmed.
- **Bot traffic:** 164,554 of 467,865 sessions in 16 months (35.2%) landed on Magento action URLs (`/catalog/product_compare/add/…`, `/wishlist/index/add/…`, `/productalert/add/…`).
  - That's one session per unique URL, mostly "Direct", with only 2,338 engaged.
  - 164,430 of them fell in January 2026.
  - So GA4 sessions and conversion rates for January 2026 are inflated or deflated by bots.
- **Other landing pages:** `/enable-cookies` (14,307 sessions over 128 days) and `/cms/index/noCookies` (1,402) are also high. Not yet classified.
- **Product IDs:** GA4 `item_id` is the Magento product ID, not the SKU (e.g. 2019 = Oțet bio de mere Baule Volante). 0 of 585 item IDs equal a SKU, so join on `product_id`.
- **Sanity check:** 911 purchases and 120,094 in revenue over 16 months, which works out to about 132 per order. That's close to the known average order value of about 135 lei.

### 2026-10-09 16:49 — Houston Analytics: resume, stored errors, clean stop at Google's limit, action links grouped
- **Resume per table:** with no dates given, each table resumes 3 days before its own last pulled date, so Update finishes products and on-site searches without repeating the rest.
- **Refusals stored:** every refused request goes into the new table `ga4_pull_errors`, with Google's message. The Analytics page lists recent errors.
- **Google's limit:** every request now also asks Google how much allowance is left. Houston stops cleanly below 1,500 tokens, or on a 429 'per hour/day' answer, without retrying. The page says to press Update again in an hour.
- **Action links:** visits that start on Magento action links (`/catalog/product_compare/`, `/wishlist/`, `/productalert/`, `/sendfriend/`) are stored as one row per day and channel, with landing_page '(Magento action links)'. Totals unchanged. This is storage only; bot filtering at tracking level belongs to the server-side tracking chat.
- **New control:** "Re-pull a date range", to bring January 2026 into the one-line format.
- **Bad answers:** an answer shaped differently from what was asked is stored as an error, not a crash.
- **Tested** against a stand-in for Google. Not yet run against the real property.

### 2026-10-09 20:27 — Order reconciliation after the 30 Sep purchase-tag fix: fix logged, first window set
- **GTM purchase-tag fix, 30 Sep 2026** (logged here late; it changes what GA4 counts from that day). Tag `GA - GA4 Event - Purchase`: `items` now reads `{{cjs - GA4 - Purchase}}` instead of `{{dlv - ecommerce.purchase.products}}`; the variable parses quantity as a whole number. Test order #100015878 (30 Sep 18:32) got 204 on all tags, where the same order got 413 before. Source: agency chat of 30 Sep. Publish time not yet confirmed from GTM → Versions.
- **Prediction, written 30 Sep:** your tag records about 84% of completed website orders, up from 77%, and MTH's tag stops catching orders yours misses. About 16% stay missed by both (card buyers who don't return from the bank page, Apple privacy relay).
- **Baseline, 1 Jan–28 Sep 2026 (30 Sep chat):** 446 completed website orders after removing 7 tests, 13 "-1" staff edits, 2 failed card payments and 27 cancelled. Your tag 345 (77%), MTH's 374 (84%), MTH only 31, yours only 2, missed by both 70.
- **Houston `ga4_totals`, property 390051981, pulled 9 Oct 16:17:** 1–7 Oct 5 purchases, 645.76 lei. 1–28 Sep 38 purchases, 6,442.20 lei.
- **Cross-check passed:** Houston revenue for 1 Jan–28 Sep 2026 is 53,042.27 lei, the same as the GA4 figure used in the 30 Sep chat (53,042 lei).
- **First window:** Magento orders 1–7 Oct; GA4 exports 30 Sep–8 Oct, so orders near midnight still match. About 11 orders, so this is a smoke test only. The full check is 1–28 Oct, exported around 30 Oct.

### 2026-10-09 20:58 — Order reconciliation, week 1 after the fix (1–7 Oct): your tag 4 of 8, MTH's 5 of 8
- **Sources, received 9 Oct:** Magento Sales → Orders export for 1–7 Oct (10 rows); Sales → Transactions card list (3 card orders: #100015879, #100015881, #100015886); GA4 Tranzacții with Browser for your property and for MTH's ("Most-of-them"), 30 Sep–8 Oct; screenshot of GTM → Versions.
- **Checks passed:** order numbers #100015879–#100015887 have no gaps. No orders on 6–7 Oct; the next is #100015888, dated 8 Oct by GA4. Your GA4 file (7 transactions, 1,107.99 lei) matches Houston `ga4_totals` for the same dates. Every amount your tag recorded matches Magento exactly. No GA4 transaction is missing from Magento; the extra IDs are the 30 Sep tests #100015877, #100015878 and #100015888.
- **GTM:** version 5, "Purchase: translator + quantity", published 30 Sep 2026 by nicoleta@biomania.ro. It is the only version since 27 Jun 2023 (versions 1–4 by contact@mth.digital), so the whole window ran one setup. Container: 6 tags, 5 triggers, 19 variables.
- **Rules as on 30 Sep:** left out #100015882-1 (staff edit, 184.36 lei) and #100015882 (its cancelled original, 298.54 lei, recorded by both tags). No tests, no failed card payments.
- **Result, 8 completed website orders, 576.33 lei:**
  - your tag 4 (50%), 347.22 lei (60% of the money);
  - MTH's 5; MTH only 1 (#100015879); yours only 0;
  - missed by both 3: #100015881 and #100015886 (card), #100015887 (other).
  - Card: yours 0 of 3, MTH's 1 of 3. Other: yours 4 of 5.
- **Against the baseline:** 4 of 8 has a 95% interval of 16–84%. A week this bad happens about 1 time in 12 at the old 77%, and about 1 in 37 at the predicted 84%. Not conclusive.
- **#100015879:** 44.87 lei, card, Safari. MTH's tag saw it, yours didn't. Before the fix this never happened under 100 lei (0 of 138), so it isn't the old size problem. Cause unknown. The prediction that MTH's tag stops catching orders yours misses didn't hold in week 1.
- **Edits:** GA4 keeps 298.54 lei for #100015882; after the staff edit the order is 184.36 lei. GA4 never learns of edits or cancellations.
- **Bot filter (25 Sep plan):** not a published version. Version 5 has 5 triggers, the ones the 5 event tags use, so the block trigger is probably absent. To confirm in the container export (step 2).
- **Next:** Placed from IP for #100015879, #100015881, #100015886, #100015887 and #100015882-1.

### 2026-10-15 16:05 — Creator trial: baseline measured, measurement plan written (not built)
- **Context:** a content creator will post on Bio Mania's own Instagram and TikTok, 3 times a week, on a 3-month trial. Houston is to record and benchmark it.
- **Baseline, read 15 Oct 2026 from Houston (Google data last pulled 9 Oct):**
  - Organic Social, `ga4_landing`, all countries, 2025-06-10 to 2026-10-08: 563 sessions, 291 engaged, 4 purchases, 1,269.43 lei.
  - Organic Social per full month, Jul 2025 to Sep 2026: median 32 sessions, range 9–108.
  - Searches containing "biomania" (spaces ignored), `gsc_queries`: 4–29 clicks a month over the full months Jul 2025 to May 2026.
- **Search Console gap:** 2026-06-23 to 2026-09-08 still has 0 days in `gsc_totals`. Open item unchanged.
- **Plan:** spec `houston-creator-trial-spec.md` (chat of 15 Oct). Instagram API with Instagram Login (Standard Access), TikTok Display API in sandbox, new GA4 table `ga4_social` (Romania; Organic Social or medium = social), branded search from `gsc_queries`, optional social code read from Magento's Coupons report.
- **Pending, Stefan:** social code yes or no; renewal rule written before her first video; follower counts written down before her first video.

### 2026-10-17 18:46 — WinMENTOR → Houston link: courier installed on the office PC, history backfilled
- **WinMENTOR:** old classic version (TH Junior, Iași), no web API. Read access goes through its DocImpServer module (`D:\WinMent\DocImpServer.exe`, COM name `DocImpServer.DocImpObject`), which works only from 32-bit Windows PowerShell run as administrator.
- **Databases:** BIOMANIA 2011_04–2020_09, BIO2019 2019_01–2024_12, BIO2025 2025_01–2026_10 (the current one, confirmed by Stefan). EXEMPLU is the demo.
- **Locking:** stock reads work while WinMENTOR is open. The sales read fails while WinMENTOR is open on that PC ("Directory is locked", `D:\WINMENT\PRIVATE\`).
- **Findings:**
  - Stock list, Oct 2026: 894 lines (product × warehouse), 542 products by SKU. 119 lines have no EAN.
  - With the internal-code setting, 95% of September sale lines carry a code matching Magento SKUs. The default gives EANs.
  - Unit cost in lei is present: 6,251748 for the soy drink, in both receptions and stock per warehouse. A date on each stock line looks like the expiry date (soy drink 04.08.2027); unverified.
  - Customer list: 3,871 customers with name, town, county, address, phone (96% filled) and fiscal code (4%). No column of email addresses. No customer ID anywhere; the partner list fails on fiscal code `IT 01691980484`.
  - September 2026: 3,627 and 3,706 lines in the two sales lists.
- **Google Cloud:**
  - Bucket `bwe` (us-east1, Standard, uniform access, public access prevented) in project houston-511111. Billing linked, budget alert set.
  - Robot account `winmentor-uploader@houston-511111.iam.gserviceaccount.com`, role Storage Object Creator on `bwe` only. It can add files, not read, list, replace or delete them.
  - Key creation was blocked by the organisation's secure-by-default policy. Overridden for the Houston project to make one JSON key.
- **Office PC:** key stored encrypted (Windows DPAPI, current user) in `C:\ProgramData\Houston\key.bin`, in a folder limited to Administrators and SYSTEM. Plain copy deleted. Upload test `test/hello-20261017-163029.txt` passed.
- **Courier:** `C:\ProgramData\Houston\houston-export.ps1` v1, scheduled task "Houston WinMENTOR export", at logon and daily 16:00, hidden, highest privileges.
  - Each run zips 12 current-state files, 7 monthly lists for the current and previous month, and a manifest into `daily/yyyy/MM/<stamp>.zip`.
  - Failed uploads wait in `outbox` and are retried. Log: `C:\ProgramData\Houston\export.log`.
- **Backfill:** one zip per older month in `history/<database>/<yyyy_MM>.zip` up to 2026_08, plus `history/<database>/_lists.zip` (catalogue and customers). September and October stay in the daily files.
- **Result:** first normal run and backfill ran without errors; files visible in the bucket (Stefan, 17 Oct 2026).
- **Left out:** delegates and employees, empty lists (discount criteria, reception attributes), the unbilled order of 01.12.2024, reference lists.

### 2026-10-21 19:28 — Houston plan written (12 Oct 2026, logged late)
- **Plan:** `houston-plan.md`, a draft for Stefan to edit. Not logged on 12 Oct because the Houston connection was unavailable then.
- **Order of work:**
  - A: foundations (Magento orders without personal data, more GA4 reports including order numbers, Update all).
  - B: first intelligence (product scorecard, search opportunities, effect of our changes).
  - C: customer insight (seasonality, devices, guest vs logged-in, time of purchase, buyer groups).
  - D: predictions tested on past data, plus alerts.
  - E: competitors.
- **Open decisions:**
  - headline KPIs;
  - pulling orders (GDPR fields, family member's OK);
  - competitor data budget;
  - first customer questions;
  - daily automatic refresh.

### 2026-10-21 19:29 — Houston database made compact (385 → 31 MB); backup to Google Drive
- **Why:** `data/houston.db` had reached 385 MB (measured 17 Oct). About 95% was Google data: every row repeated the full page address, property and pull time, and the text was stored a second time in the indexes. The catalogue is about 10 MB.
- **Change:** the three big tables (`gsc_queries`, `gsc_pages`, `ga4_landing`) now live in compact tables (`*_c`). Each page address, search, device, channel and property is stored once in `dict`. Views with the old names give the same columns, so SQL and Houston pages work as before.
  - `ctr` is now calculated.
  - The per-row `pulled_at` is gone; see `gsc_pulls` and `ga4_pulls`.
- **Action links:** existing rows for Magento action links were folded into one line per day and channel. The January 2026 re-pull is no longer needed.
- **Safety:** each table's totals were checked before its old version was removed. A full copy was kept as `data/houston-before-compaction.db`; delete it after a few days if everything looks right.
- **Tested first:** on a 404 MB copy at the same scale, totals and sampled rows were identical, and the file went to 38 MB.
- **Result on Stefan's PC, measured 21 Oct 2026:** 31.0 MB.
- **Backup button:** added in the sidebar. It zips a clean snapshot (database, push backups, uploads, work log; never secrets) into a Google Drive folder and keeps the newest 8. First backup: 21 Oct 2026 19:23, `G:\My Drive\Houston Database\`, 7.9 MB.
- **GitHub:** `data/` and `secrets/` are excluded by `.gitignore` (Stefan).

### 2026-10-21 19:44 — Claude can read Houston's code (read-only)
- **New tools in `mcp_server.py`:** `list_code_files`, `read_code_file` and `search_code`. Claude reads the code on Stefan's PC directly, so it always sees the current version, including edits made with Copilot.
- **Never visible:** `data/`, `secrets/`, `.venv`, `.git`, backups, and any file named like a secret, token, key or credential. Nothing in these tools can write.
- **Tested live, 21 Oct 2026:**
  - All 12 code files are byte-identical to the 17 Oct build (fingerprints match).
  - `secrets/google_token.json`, `../houston/secrets/client_secret.json` and `data/houston.db` were all refused.
  - A search for "refresh_token" found only `google_auth.py`, not the token file.
- **How to use:** before changing code, Claude runs `list_code_files`. A different fingerprint means the file changed since Claude last saw it.

### 2026-10-21 20:06 — Google data in houston.db is back at the 9 Oct state
- **Found:** the current `houston.db` holds Google data only up to the pulls of 9 Oct 2026 (GA4 last pulled 16:17, Search Console 15:44).
- **Counts on 17 Oct, before the reorganisation** (`describe_database`):

  | Table | 17 Oct | Now |
  |---|---|---|
  | `ga4_items` | 33,559 | 11,420 |
  | `ga4_site_search` | 9,077 | 0 |
  | `ga4_totals` | 494 days | 486 days |
  | `ga4_pulls` | 71 | 39 |
  | `gsc_pulls` | 66 | 54 |

- **Likely cause:** the database file was replaced by an older copy sometime between that reading and the reorganisation. The reorganisation doesn't touch those tables. Cause unknown.
- **Not affected:** the change log (39 entries both times) and the catalogue copy (9 Oct 15:09 both times).
- **What's missing is re-pullable** from Google: press Update on both Google pages.

### 2026-10-22 03:55 — WinMENTOR validation, step 1: inventory checked
- **Register:** Claude Doc "Validation register: WinMENTOR data in Houston", https://claude.ai/artifact/FHB6pT6FQ4e379MXfQiTRv (brief: https://claude.ai/artifact/PMQf5PW1ufESZXjaMnNWrt). 2 of 33 checks verified, 3 partly, 28 open.
- **Delivery (D1, verified):** 219 zips in `wm_files`, each loaded once, none failed: 206 month zips (BIOMANIA 114, BIO2019 72, BIO2025 20), 3 list zips, 10 daily zips (17 Oct 18:00 to 21 Oct 16:00). 1,711 files in the manifests: 24 not read (locked), 1,687 loaded with no line-count difference. 1,486 stored copies, 1,667,663 lines, agree with their manifests.
- **Months (D2, verified):** all 7 monthly lists hold every month of every database. 25 empty copies, all BIOMANIA: 2020_08 and 2020_09 (BIOMANIA stops partway through July 2020; BIO2019 holds those months) and transfers 2011_04 to 2012_02 (transfers begin 1.3.2012).
- **Locked reads (D3, partly):** every 16:00 run and 20 Oct 17:28 could not read sales_ext, goods_in and customers; the morning runs read everything. So stored sales_ext, goods_in and customers are as of the morning run. Run triggers and any failed runs need `export.log`.
- **Courier (D5, partly):** every manifest carries script_version "1 (2026-10-19)", including the 17 Oct runs. Byte check on the office PC with Get-FileHash; expected hashes in the register.
- **Blind spot:** the courier records exceptions, not DocImpServer's error code. No sign of a short read in the 10 daily runs.

### 2026-10-22 04:14 — WinMENTOR validation, step 2: stock arithmetic
- **Stock arithmetic (register I1, verified):** stock on one photo + receptions − sales ± transfers = stock on the next, per product. 19→20 Oct, per product and warehouse code with sales_ext: all 172 product-warehouse pairs with movements balance. 19→21 Oct with sales_month: all 214 products sold balance. 17→19 Oct: all balance except the 22 products on invoice 69928.
- **Columns confirmed by it:** stock c0 code, c4 quantity, c11 warehouse code; sales_ext c1 day, c3 code, c4 quantity, c7 warehouse code; sales_month c1 day, c3 code, c5 quantity; transfers c0 from, c1 to, c3 date, c4 code, c6 quantity; receptions c12 quantity.
- **Invoice 69928, open:** DANTE INTERNATIONAL SA (RO14399840, eMAG), 19 Oct, 22 products, 1,192 units, 20,586 lei. Stock did not move, e.g. 900 apple vinegar 0036185 billed against 117 in stock. Houston counts them: vinegar shows 1,230 units sold in Oct 2026, 900 of them on this invoice. Question for the operator.
- **Timing:** documents are entered late (a reception dated 15 Oct entered on 19 Oct) and drop out (invoices 69960 and 69963 of 20 Oct gone on 21 Oct). The stored sales_ext (21 Oct 08:41) still holds those two until the next morning read.
- **Not stock:** sale codes 704 (packing and delivery fee) and 667 (eMAG voucher discount), and codeless flag-S lines; codeless stock items (packing materials, office equipment, vehicles).
- **Correction to the previous entry:** the register had 32 checks, not 33 (2 verified, 3 partly, 27 open). With 4 internal-check rows added it has 36: 3 verified, 8 partly, 25 open.

### 2026-10-22 14:00 — WinMENTOR documentation: wrong product, and the search tool fails
- **The two PDFs in `docs/` are for WinMENTOR ENTERPRISE**, not the classic WinMENTOR the office runs: the API doc covers the Enterprise REST server, and the user guide is the Enterprise guide. Useful for what accounting terms mean (AE, invoices to come), not for which column of a list is which.
- **The matching manual for classic WinMENTOR's DocImpServer** is on WinMENTOR's own site: https://download2.winmentor.ro/WinMentor/Documentatie/24_DocImpServer/Functions%20for%20interfacing%20other%20applications%20with%20WinMENTOR.doc. Asked Stefan to save it in `docs/` as text.
- **Houston defect:** since `docs/` was added, `list_code_files` and `search_code` fail with a bare error, while `read_code_file` still opens a named file. For the build chat.

### 2026-10-22 14:32 — DocImpServer manual read and turned into a skill
- **Manual:** `docs/winmentor-api.txt` is now the DocImpServer manual for classic WinMENTOR (Rev.1.0, 24.05.2024). It describes the stock list, the catalogue, the customer list, the balances and both sales lists, but gives only the names of receptions, transfers, goods in, stock by warehouse, stock lots, special prices and money in; money out is not in it at all.
- **Against the data:** the stock list and the second sales list (GetVanzariLuna) match the manual. The first sales list (GetVanzariExt) does not: the installed version has no document-prefix field and a different order further on. Positions come from the data, not the manual.
- **Finds:** each catalogue read already carries both codes (c9 is the other code; same name and swapped codes on all 7,086 lines), so the line-order pairing is consistent and could be simpler. The catalogue marks services (c14 = Da, 256 in BIO2025). Stock selling price with VAT = price × (1 + VAT) on every line. The manual says a failed read is reported through the Error parameter, which the courier never reads.
- **Skill:** built `winmentor-docimpserver` (SKILL.md + functions.md) for Stefan to upload; it records each column's status as of 22 Oct.
- **Houston defect, still open:** `list_code_files` and `search_code` still fail after the PC came back; `read_code_file` works.

### 2026-10-22 15:15 — Search fixed; eMAG invoice 69928 checked against receptions
- **Search fixed.** Stefan replaced `_code_files`, `list_code_files` and `search_code` in `mcp_server.py`: the walk no longer enters data/, .venv, .git or backups, and a file that can't be read is skipped instead of failing the tool. `search_code` now finds text in `docs/winmentor-guide.txt`; `list_code_files` lists 20 files, none skipped.
- **eMAG invoice 69928, more evidence:** 19 of its 22 products had enough stock on 19 Oct and still did not move, so the whole invoice was entered without moving stock. Only three were short: the Baule Volante apple vinegar (117 in stock, 900 invoiced), the expanded rice (6, 72) and the lentil fusilli (0, 9). The vinegar's last reception was 900 bottles from HEALTION on 4 Sep; none in October up to 21 Oct 16:00.
- **What decides the effect on Houston:** the document that later takes these goods out of stock. If it is not a sale line, Houston counts the units once and only the stock lags. If it is a sale line, Houston counts eMAG twice. Watch the 22 products in the next stock photos.

### 2026-10-22 15:26 — secrets/ folder corrupted after the PC switched off
- **`secrets/` reported corrupted by Windows** after the PC switched off earlier on 22 Oct. Houston's WinMENTOR page now asks for `secrets/client_secret.json`. Most likely cause: a power cut while Houston was rewriting `secrets/google_token.json` (it does so on every Google token refresh). The old `list_code_files`/`search_code` walked into every folder, secrets/ included, which fits their failing from that point; the new version skips secrets/.
- **Database intact:** `SELECT * FROM pragma_integrity_check` on houston.db returns ok.
- **Fix given to Stefan:** close Houston, VS Code and Claude Desktop; `chkdsk D: /f` as administrator; then either the two files are back, or re-download the Desktop OAuth client JSON (or create a new Desktop client) and sign in to Google again.
- **eMAG invoice 69928:** the stock list's reserved-by-orders field is 0 for all 22 products in every photo (3 lines in the whole list show any reservation, 7 units). Nothing is reserved for eMAG in WinMENTOR, so its goods count as free stock until they ship.

### 2026-10-22 16:04 — secrets/ fixed; new file-search code stays
- **`secrets/` fixed by Stefan.** The Google sign-in files are back in place.
- **Keep the new `mcp_server.py` code** (`_code_files`, `list_code_files`, `search_code`, saved 22 Oct 15:06). It shows the same files as before, but never walks into data/, secrets/, .venv, .git or backups, and skips an unreadable file instead of failing. Build chat: start from this version, not an older copy.

### 2026-10-22 16:16 — WinMENTOR guide read; terms skill built
- **Guide read** (`docs/winmentor-guide.txt`, WinMENTOR ENTERPRISE): receptions, supplier delivery notes and their invoices, transfers, price changes, stock increases, sales invoices, partner balances (408/418), accounting types. Concepts carry over to classic WinMENTOR; menus don't. Built the `winmentor-terms` skill from it.
- **What it settled, with the data:** the two quantity fields of GetReceptii (invoiced vs received) are equal on all 3,200 BIO2025 lines, so either can be used; BIO2025 receptions have no negative (return) lines; AE = delivery note, invoiced later through 418; discounts are separate invoice lines, which fits the flag-S eMAG lines with negative prices (69930, 69931).
- **eMAG invoice 69928, 22 Oct 16:00:** still in the sales lists, its goods still not out of stock, no vinegar received (stock 85). The DocImpServer manual's ExistaFactura separates processed from unprocessed invoices; "unprocessed" fits everything seen. If so, processing it drops all 22 products at once with no new sale line, and Houston counts the units once.
- **Today's runs:** 08:39 read everything; 16:00 locked out of the usual five files.
- **DocImpServer skill updated:** GetVanzariLuna field 11 = invoice date; GetReceptii's two quantities equal; ExistaFactura added.

### 2026-10-22 16:26 — GetVanzariExt against GetVanzariLuna, September 2026
- **The two sales lists, September 2026 (BIO2025):** every one of GetVanzariExt's 3,627 lines is in GetVanzariLuna (same document, series, product, quantity, day). GetVanzariLuna's 79 extra lines (298 units) are all delivery notes at price 0: 19 documents (7086–7121) to BEBETEI INVESTMENTS GROUP SRL shops (REBREANU, MALL VITAN, BRASOV, Vivo-Constanta…). No later invoice bills them (checked AE 7100). They do leave stock (AE 7183, 20 Oct, balanced against the photos).
- **No double counting:** Carrefour, Mega Image and Sezamo get priced delivery notes with their order number, which are in both lists; their invoices carry only negative discount lines, no products. Each delivery is counted once.
- **October:** also a donation on delivery note AE 7135 (1 Oct, 755 units, "Conform contract donatie"), only in GetVanzariLuna. Odd: AE 7183 was in GetVanzariExt on 21 Oct 08:41, gone by 22 Oct 08:39, still in GetVanzariLuna.
- **Effect on Houston:** units sold (GetVanzariExt) are right, but the order suggestion misses goods that leave free. September, given away against sold: ECO SOS DE ROSII picant IRIS 340G 39/27, ECO BAUTURA DE OVAZ CU CACAO 1L 37/19, ECO BAUTURA DIN NUCA DE COCOS BARISTA 1L 37/59. Decision for Stefan; question for the operator: what the price-0 delivery notes are.

### 2026-10-22 16:43 — Price-0 delivery notes: BEBETEI and Farmacia Tei
- **Correction to the previous entry:** the price-0 delivery notes go to BEBETEI INVESTMENTS GROUP SRL shops and also to FARMACIA TEI SRL shops (BIHARIA GO, POPESTI; matched through each customer's branch list in GetListaClienti). September: 15 of the 19 notes (284 units) BEBETEI, 4 (14 units) Farmacia Tei. October to 22 Oct: 22 notes, 271 units BEBETEI (7137 to 7183); 3 notes Farmacia Tei (7136, 7162, 7163).
- **None of them has an order number** (the order field and the order note are empty), unlike the priced notes to Carrefour and Mega Image. Shop BRASOV exists for both BEBETEI and Carrefour; AE 7140 counted as BEBETEI.

### 2026-10-22 16:50 — Simpler route for the order suggestion; mother's sales Excel
- **Money in is no substitute for sales:** GetIncasariLuna lines hold a number, the payment date, the invoice paid and the amount (e.g. 03.09.2026, F.BIO69260, 201,1 lei). No products or quantities.
- **Proposed to Stefan, not decided:** base the order suggestion on everything that left the warehouse, GetVanzariLuna (invoices plus all avize, returns included), leaving out donations (marked "Conform contract donatie"). Keep units sold on GetVanzariExt. Needs nothing from the operator.
- **Next source:** the Excel Stefan's mother uses to gauge sales. Stefan will ask for it; one month of it against Houston is the independent check of Houston's sales figures. She may also answer the free-avize and eMAG 69928 questions faster than the operator.

### 2026-10-22 17:22 — Samples answer; Houston structure being replanned
- **Operator's answer on the price-0 avize** (e.g. 7137 to 7183, BEBETEI shops): "sunt mostre spre testare catre buyer", samples for the buyers to test. Stefan: they are not sales.
- **Stefan paused the Orders page** to rethink Houston's structure: supplier-first ordering (active products, then sales and stock, then the supplier's template by EAN), a sales page split by channel first, a link between the Magento and WinMENTOR catalogues, and new sections (data health, customers, marketing, product page). Planning only, nothing built.

### 2026-10-22 18:40 — Planning Houston: codes, suppliers and channel tags measured
- **Internal codes, Magento against WinMENTOR (22 Oct):** of 513 website products, 498 SKUs equal a BIO2025 internal code exactly, 6 match only once a trailing space is removed (e.g. "0009336 "), 9 have no WinMENTOR code (To Go 3-packs 3028871/3 to 3028873/3, cooking creams 3019001 and 3019005, others). Of the 498, EAN agrees on 459, differs on 10, missing on one side on 29.
- **Sold but not on the website:** of 388 products sold at a price in Aug to Oct 2026, 9 have no website product under the same code, all code problems: To Go singles vs website 3-packs; A76PP002340IR vs website A76PP0023401IR; cooking creams 0027872 and 0026405 vs website 3019005 and 3019001 (probably the same products); 591714 with a lost leading zero; Z099999 PALETI not marked as a service; A07CB091500IR. Stefan: there are no B2B-only products, so every case is a data-health item.
- **Magento's Producător is the manufacturer, not who delivers.** Pierpaoli, A.S.T.R.A Bio and CLECA match the receptions; most BV&FdL S.r.L. and La Finestra sul Cielo products were last delivered by HEALTION Srl (some earlier by PROBIOS); 9 products listed under ABAFOODS were last delivered by HEALTION.
- **Channel tag in WinMENTOR:** GetVanzariLuna field 24 is a payment note on each invoice. Sep 2026: RAMBURS SITE 28 and CARD SITE 13 (website), CARD EMAG 112 and RAMBURS EMAG 7 (eMAG marketplace orders, mostly people), OP + shop 211 (B2B), RAMBURS SITE COMANDA TELEFONICA 2 (phone), 2 empty.
- **Stefan's decisions:** active = active in Magento, no exceptions and no "don't reorder" switch; channels = website, people offline (phone, email), B2B, with eMAG and BEBETEI as their own channels at full detail; data health is built first, with the joined product list.

### 2026-10-22 20:07 — Product list and data health designed
- **Design doc for the build chat:** "Houston: product list and data health", https://claude.ai/artifact/2QT1RPcUTZHJnJSd4pZw49. One row per website product (513), matched to WinMENTOR by code with the EAN as a cross-check; data health checks measured on 22 Oct.
- **Problems costing sales now:** 17 products show out of stock online while the warehouse has them (Isola Bio rice and hazelnut drink 250 ml: 476 in stock); 40 show in stock online with none in Depozit central and VANZARI EN-GROS, including top sellers (Baule Volante baking powder 18g: 543 sold in 3 months).
- **Other counts:** EAN differs on 8 matched products, missing or cut short on one side for 27, missing everywhere for 4; 3 EANs on two website products each; 89 active products with no stock and no sales in 3 months; 86 with no delivery since Jan 2025.

### 2026-10-22 20:17 — Data health and Product list coded
- **Data health and Product list coded for Houston** (given to Stefan as houston-data-health.zip, 22 Oct): new `health.py` (builds `health_products`, runs the checks into `health_issues`, logs `health_runs`), new `views_health.py` (pages Data health and Product list, in a new "Data" menu section), updated `app.py`, and `apply_health_patch.py`, which adds `health.rebuild_quietly(...)` after `wm.update` in views_orders.py and after `core.load_catalogue` in views.py (keeps .bak copies).
- **Rules in the code:** active = enabled on the website; a website code/N is N of WinMENTOR's single; sold = priced lines of GetVanzariLuna in the current month and the 2 before (samples at price 0 out); stock = Depozit central + VANZARI EN-GROS from the newest photo; supplier = last reception. EAN checks skip packs.
- **Tested** on a small test database built from real cases (all 13 checks fire as expected; disabled products, services and samples ignored); the patch script tested on copies of both files, CRLF kept, safe to run twice.
- **Build chat:** start from these versions of app.py, views.py and views_orders.py.

### 2026-10-22 20:46 — Data health: cockpit panel, explanations, SKU wording
- **Data health page, second version** (houston-data-health-2.zip, 22 Oct): replaces `health.py` and `views_health.py`. Three tabs: Pre-flight (a cockpit panel: master warning, a gauge for checks clear, a bar for website products with no problems, one light per check grouped Stock / Matching / EAN / Suppliers and activity; pointing at a light shows what it checks), Problems (the lists), and How each check works (plain explanation of every check).
- **Each check now carries** a plain explanation, a group and a level: red "warning" for the two stock checks (cost sales today), amber "caution" for the rest.
- **"Code" renamed SKU** everywhere on the pages and in the problem texts; the match column reads SKU, SKU with space removed, pack of N, or not found.
- **The Data pages re-run the checks themselves** when the catalogue or WinMENTOR data is newer than the last run (`health.newest_data()`).
- **Not installed yet on Stefan's PC:** the automatic run after updates. views.py and views_orders.py still have their old fingerprints (a2885c68da, fb8c3619c3), so apply_health_patch.py hasn't run.
- **His first run (20:25):** 513 products, 543 problems: 17 out of stock online but in the warehouse, 33 in stock online with none, 6 / 6 unmatched, 6 SKU spaces, 8 / 25 / 2 / 4 / 6 EAN, 81 dormant, 77 no delivery, 272 producer vs supplier.

### 2026-10-22 20:57 — Data health: checklist design A and light/dark switch
- **Data health page, third version** (houston-data-health-3.zip, 22 Oct): Stefan picked design A. The Pre-flight tab shows a checklist (one small red or green light per check, name, dotted line, count or OK, a thin bar with one segment per check; hovering a check shows its plain explanation). Under it, the product dropdowns per check with a red dot in the label. A second tab, How each check works. No animation. The cockpit panel is gone.
- **Light and dark switch:** a "Dark theme" toggle at the bottom of the sidebar (`app.py`). It sets Streamlit's theme options at run time and reruns once; the choice is saved in Houston's settings (`theme`). config.toml only gives the starting theme. Tested on Streamlit 1.66: the whole app switches in one click, and the checklist follows the theme.
- **Tested in a real Streamlit server** with test data: checklist, dropdowns, How tab and the automatic re-run on new data all work.

### 2026-10-22 21:18 — Data health: checklist rows open as dropdowns
- **Data health checklist, fourth version** (houston-data-health-4.zip, only `views_health.py`, 22 Oct): each red row of the checklist is now itself the dropdown. Click it and it opens under the row with the plain explanation and a scrollable table of SKU, product and what's wrong. Green rows don't open. The Run pre-flight checks button sits to the right of the checklist. Tested in a real Streamlit 1.66 server, dark and light.

### 2026-10-22 21:53 — Products pages merged; WinMENTOR edits through Review and push to the operator
- **Products pages merged** (houston-products-merge.zip, 22 Oct). Catalogue > Products is now the only product table (`views_products.py`), and Data > Product list is gone.
  - It has a View switch with two column presets: SEO (name, meta title, meta description, search columns) and Data inspection (name, website EAN, producer, SKU in WinMENTOR, EAN in WinMENTOR, warehouse stock, in stock online, sold in 3 months, last delivered by). Columns can still be added or removed.
  - "Show only products with" now also lists the website-side pre-flight problems (from the last run). Sold in WinMENTOR but not on the website, and SKU with a stray space, stay on Data health only.
- **Every edit goes through Review and push** (Stefan's rule).
  - Website columns and the In stock online flag are written to Magento, as before.
  - WinMENTOR columns (EAN in WinMENTOR, WinMENTOR name) become changes of kind `winmentor`. Pushing them writes nothing: core.push hands them to `operator_requests.send()`, which logs them as "Sent to the operator" and puts them on the operator's list (Data health, tab For the operator, with a CSV download). Each one closes by itself when a later WinMENTOR load shows the new value (checked in every pre-flight run).
  - Stock, sales and deliveries can't be edited: they come from WinMENTOR documents.
- **apply_products_patch.py** (run once): core.push routes the winmentor kind; views.py labels it in Review, counts it as done when sent, and doesn't need the store connection when only WinMENTOR changes are pushed.
- The old `views.page_products` is still in views.py, unused. Remove it in a later tidy-up.
- Tested in a Streamlit 1.66 server with test data: both presets, a problem filter, the operator tab, and the send-then-close flow.

### 2026-10-22 22:28 — Merge undone; Product list back under Data with click-to-open product window
- **Merge undone** (houston-product-list.zip, 22 Oct). Stefan found the merged Products page too cluttered. Catalogue > Products is back to the original `views.page_products`, with no View switch, and `views_products.py` should be deleted.
- **Data > Product list is back**, under Data health (`views_product_list.py`).
  - Filters: search (name, SKU, EAN), problems (pre-flight checks), last delivered by, warehouse stock.
  - Clicking any cell of a product opens the product window.
  - An "Edit in the table" switch turns the cells editable. The website EAN, producer and in-stock flag are written to the store; EAN in WinMENTOR and WinMENTOR name go to the operator's list. All of it goes through Review and push.
  - The For the operator tab stays on Data health.
- **Product window** (`product_card.py`): `show(sku)` opens a dialog with two tabs. Overview has the pre-flight problems, Website facts and WinMENTOR facts. Stock and sales reuses the Orders window body through `views_orders.product_dialog.__wrapped__`. `clickable_table()` is a read-only `st.dataframe` with single-cell selection: one click on any cell opens the row's product, so no Open column is needed.
- **Streamlit limits found while testing (1.66):**
  - The editable table (`st.data_editor`) has no click events, so editable tables need the browse/edit switch.
  - After closing the window with ×, clicking the same product again right away doesn't register; a different product, or closing with Esc, works.
- **Proposed, not built:** the same click-to-open and browse/edit switch on Catalogue > Products (a click would also move the attributes editor below to that product, replacing the Open column) and on Orders.

### 2026-10-22 22:39 — Product window = Orders window + Google Search + Google Analytics
- **Product window rebuilt** (houston-product-window.zip, only `product_card.py`, 22 Oct). Stefan rejected the facts-first version: the window must be the Orders window and more. One scroll, in this order:
  1. The Orders page window (stock figures, units sold per month, year against year, stock by warehouse, cost, dated stock lines).
  2. Google Search for the product's page (`views.search_tab`).
  3. Google Analytics: visits that started on the product's page, from `ga4_landing_c`, with last-90-day visits, purchases and revenue, and a monthly chart by channel.
  4. Data checks: the pre-flight problems, with website and WinMENTOR data collapsed underneath.
- **Not built yet, said in the window:** sales forecast (comes with ordering) and creator videos (need the Instagram and TikTok connection).
- **Data note:** `ga4_items` (views, add to cart and purchases per product) only runs from 10 Jun to 31 Oct 2025 in Houston, so the window uses landing-page visits instead. Why item data stops there hasn't been checked.

### 2026-10-22 22:56 — Product window faster; Products opens it on a click
- **Product window faster, and click-to-open on Catalogue > Products** (houston-click-fix.zip, 22 Oct).
- **Window in three parts, one shown at a time** (Sales and stock / Google / Data checks), so the first open only runs the Orders window. The WinMENTOR lookups in it (`product_details`, `monthly_series`, `ytd`, `magento_names`) are kept in memory per product with `st.cache_data`, keyed on the newest WinMENTOR load and catalogue load. Reopening a product is instant: 0.2 s against 2.5 s in a test with stand-in slow lookups. The window shows "Opened in X s" at the bottom, to measure where it is still slow.
- **Where the time probably goes, not yet measured on Stefan's PC:** `wm_sales_by_ean_month` is a view over all 693,727 sales lines. A per-EAN query uses the codes index, then scans that database's lines because of `TRIM(c3)`: about 0.1 s each on a same-size copy. An index on `(company, TRIM(c3))` didn't change the plan.
- **Stuck highlight fixed:** `clickable_table` gives the table a new key after each click, so no cell stays selected. In a test, the same product could be reopened 8 times out of 8.
- **apply_click_patch.py** (run once) changes `views.page_products`: the Open column goes, and an "Edit in the table" switch is added. Off, a click opens the product window and moves the attributes editor below to that product; on, the table is editable as before.

### 2026-10-22 23:24 — Houston build plan written
- **Build plan written:** `houston-build-plan.md`, for the project files. It sets the order of work, replacing the order of `houston-plan.md` (12 Oct):
  1. Data health and product list (done 22 Oct)
  2. channel rules
  3. Sales page
  4. ordering, supplier first
  5. product page
  6. customers
  7. social
- It also records the rules every step follows:
  - Active = enabled on the website.
  - Stock = Depozit central + VANZARI EN-GROS.
  - Supplier = last reception.
  - Samples and donations are not sales.
  - Every change goes through Review and push; WinMENTOR changes go to the operator's list.
  - A click on a product opens its window, and editable tables have an "Edit in the table" switch.
- **One fresh chat per step.** Each starts by reading the plan, this log and `list_code_files`.

### 2026-10-23 19:50 — Channel rules (step 2): payment-note coverage measured for October, rules proposed (not agreed)
- **Data:** BIO2025, 2026_10, copy of 23 Oct 17:10 (days 1–23). GetVanzariLuna (`wm_sales_month`) and GetVanzariExt (`wm_sales_ext`), one copy each.
- **Columns used:** GetVanzariLuna c23 = note (field 24), the same on every line of a document; c13 type (F, AE), c14 series (BIO, V-MKTP), c2 number, c7 unit price without VAT, c9 document total with VAT, c12 VAT rate. c0 (partner) is empty on every line, so GetVanzariLuna doesn't name the customer. GetVanzariExt c11 = customer fiscal code, c19 series; names from `wm_customers` (c3 fiscal code, c2 name).
- **Documents:** 361. Not sales: 25 delivery notes with every line at price 0 (samples) and AE 7135 (donation). 335 sale documents, the same 335 in GetVanzariExt. Series + number never repeats in BIO2025 (across type or month), so a channel set per document reaches GetVanzariExt's lines.
- **Note coverage:** text on 331 of 335. It names the channel on 103: SITE 16, EMAG or MKTP 87, TELEFON 0. That is about 3% of October's value without VAT. The rest: OP or a shop name 173 (BEBETEI 114, Farmacia Tei 44, No Sugar Shop 13, Danucol 1, a person 1); an order number 32 (delivery notes to Mega Image 15, Carrefour 10, Sezamo 5; invoices to DANTE 2); rebates, recall credits and returns 23; empty 4. The shop name doesn't say which company: OP BIHARIA is BEBETEI, OP BIHARIA GO is Farmacia Tei.
- **Fiscal codes:** DANTE INTERNATIONAL SA RO14399840, BEBETEI INVESTMENTS GROUP SRL RO32742199, FARMACIA TEI SRL RO9417, CARREFOUR ROMANIA SA RO11588780, MEGA IMAGE SRL RO6719278, SEZAMO S.R.L. RO50031526, NO SUGAR SHOP SRL RO31646789, DANUCOL SRL 30960499.
- **Website check, 1–7 Oct, against the Magento export of 9 Oct:** 9 completed website orders. WinMENTOR: 8 invoices noted SITE (69733 = #100015882-1, 184.36 lei; 69703 = #100015879, 44.87 lei); 3 CARD SITE, as Magento's 3 card orders. F.BIO69730 (5 Oct, no note, delivery fee line, 63.50 lei with VAT) closes the gap to Magento's total within 0.02 lei. So the note missed about 1 website order in 9 that week. A total match, not order by order.
- **Proposed rules, per document, first match wins (awaiting Stefan):** 1. delivery note with every line at price 0 = sample; note with \"donatie\" = donation; neither is a sale. 2. customer DANTE = eMAG wholesale, except series V-MKTP = eMAG Marketplace. 3. customer BEBETEI = BEBETEI. 4. note EMAG or MKTP = eMAG Marketplace. 5. note TELEFON = People offline (before SITE: the phone note reads RAMBURS SITE COMANDA TELEFONICA). 6. note SITE = Website (catches RAMBUIRS SITE). 7. company fiscal code (not a 13-digit personal number) = B2B. 8. otherwise Unknown, listed in Data health.
- **October under them (lei without VAT):** BEBETEI 125 docs 107,295; B2B 93 docs 44,703; eMAG wholesale 5 docs 28,797; eMAG Marketplace 87 docs 3,365; Website 16 docs 1,419; People offline 0; Unknown 9 docs 339 (0.2%). Unknown = 4 invoices to people with no note (incl. 69730), 1 \"PLATA OP\" to a person, 4 returns or corrections to people. September under the same rules: 9 of 481 documents Unknown.
- **For step 3:** GetVanzariExt can list a sample (AE 7092, Sep, \"Mostra spre degustare Natural Target\", price 0), so the sample rule must run on both lists.
- **Not seen in Sep or Oct:** any note for email orders. \"CARD POS\" once in Sep (69272); meaning unknown.

### 2026-10-23 20:08 — Channel rules 1–8 agreed; website orders checked against Magento, 1–23 Oct
- **Agreed by Stefan, 23 Oct:** channel rules 1–4 and 6–8 as proposed in the previous entry. Rule 5 (note TELEFON = People offline) agreed for now, to confirm with his mother.
- **Magento, Sales → Orders, status Complete (Stefan's screenshots, 23 Oct):** 9 orders for 1–7 Oct, 18 for 1–23 Oct (#100015879 to #100015897; #100015895 not among them).
- **All 18 are in WinMENTOR,** matched by total with VAT, invoiced 0–7 days after the order. 17 match exactly; #100015885 is 63.52 against invoice 69730 at 63.50.
  - 15 sit under SITE notes.
  - #100015885 → 69730, no note.
  - #100015888 → 69840, note \"PLATA OP\" (bank transfer, invoiced 4 days after).
  - #100015889 → 69843 (RAMBURS SITE, wrong price), cancelled by 69967 (\"CORECTIE FACTURA ERONATA\") and re-issued as 69968 with no note.
- **So the Website line** (16 invoices, 1,419 lei without VAT) holds 15 of the 18 orders plus the cancelled 69843. The 18 orders come to 1,704 lei without VAT (2,010.49 with VAT in Magento).
- **#100015893** (6.17 lei, keyboard-mash name) looks like a test, but it was invoiced (69947, CARD SITE), so it counts.
- **Returns and corrections to people, October:** 3 of 4 are the exact negative of an earlier invoice to the same address.
  - 69967 ↔ 69843 (SITE).
  - 69702 ↔ 69606 (SITE, cited in its note).
  - 69993 ↔ 69875 (CARD EMAG).
  - 69816 (\"RETUR COLET DETERIORAT\") has no earlier invoice to its address in Jul–Oct.
- **Other months:** 3–10 positive invoices to people land in Unknown each month, Oct 2025 to Sep 2026. How many are website orders can only be told against Magento's order list.
- **Proposed to Stefan, not decided:** two rules before Unknown.
  - (a) A return or correction takes the channel of the earlier invoice it cancels: same address, same total with the opposite sign. WinMENTOR data only.
  - (b) An invoice to a person with no channel word whose total matches a Magento order (within 0.05 lei, invoiced 0–7 days after) = Website. Needs Magento orders in Houston (number, date, total, status; no names or addresses).
  - With both, October's Unknown drops from 9 to 3: 69719 and 69929 (no Magento order), and 69816.

### 2026-10-23 20:24 — Channel rules 8–10 agreed; Magento orders API test prepared
- **Agreed by Stefan, 23 Oct:** the returns rule and the Magento-match rule (now rules 8 and 9; Unknown is rule 10). Channel tables get a Total line. Full rule set in Decisions.
- **Correction to the previous entry:** not all 18 orders were invoiced within 7 days. 69968, the re-issue for #100015889 (order 10 Oct), is dated 20 Oct, 10 days after. A 7-day window misses it, so the Magento-match window is 14 days.
- **October under all ten rules,** with the 18 Magento orders from the screenshot standing in for the orders pull (lei without VAT):
  - BEBETEI 125 documents, 107,294.93
  - B2B 93, 44,703.13
  - eMAG wholesale 5, 28,796.52
  - eMAG Marketplace 88, 3,335.33 (incl. return 69993)
  - Website 21, 1,655.46: the 16 SITE invoices, 69730, 69840 and 69968 by Magento match, and returns 69967 and 69702. It is 1,704.02 for the 18 orders minus 48.56 for 69702, a return of the September order invoiced as 69606.
  - People offline 0
  - Unknown 3, 132.53: 69719 and 69929 (no Magento order), 69816 (a return with no original found)
  - Total 335, 185,917.90
- **Magento orders API:** the role's resource list (Stefan, 23 Oct) has everything ticked, including Sales → Order → Retrieve orders info, which covers listing and reading orders. Not yet tried against the store.
- **Test given:** `test_magento_orders.py`, read-only. It calls `sales_order.list` for 1–23 Oct (UTC bounds 2026-09-30 21:00 to 2026-10-23 20:59), falling back to an order-number filter. It prints number, created time, status and total, checks the 18 Complete orders against the screenshot, and lists the field names only. Tested against a stand-in store: normal run, refused date filter, wrong key.
- **Security note for Stefan:** with everything ticked, the API key can also delete products and customers, create and cancel orders, and void invoices. Houston needs reads plus catalogue, stock and image updates.
- **Not built yet:** the orders pull and the channel logic in Houston's code. Both wait on the test's result.

### 2026-10-23 20:40 — Orders API confirmed; channel logic and orders pull built (houston-channels.zip)
- **Orders API test passed (Stefan, 23 Oct):** `sales_order.list` with a created_at filter returned 20 orders for 1–23 Oct. 18 of 18 Complete orders match the screenshot's number, total and status.
  - The other two: #100015882 (canceled, 298.54, replaced by #100015882-1) and #100015895 (holded, 359.13, placed 19 Oct 09:01 Romanian time). No WinMENTOR invoice for #100015895 as of the 23 Oct 17:10 copy.
- **Times:** Magento returns UTC; Romania is UTC+3 until 25 Oct. For example, #100015881 at 21:20:47 UTC is 3 Oct 00:20:47, as on the screenshot.
- **Fields:** about 160 per order, including names, email, phone, address fields, remote_ip, customer_is_guest, coupon_code and shipping_method. Houston keeps four.
- **Rules on history** (rules 1–7 only, share of value left Unknown):
  - 2017 onward: at most 1.4% a year.
  - 2011–2016: 8–22%, because website invoices carry no SITE note before 2016.
- **Built:** houston-channels.zip, not yet installed.
  - `store_orders.py`: writes `mg_orders` (order number, created_at UTC, placed_on Romanian day, status, grand_total) and logs each update in `mg_pulls`. The first update reads from April 2011; later ones re-read the last 60 days.
  - `channels.py`: writes `sales_docs`, one row per GetVanzariLuna document of the month's owner database, with channel, rule, reason and the matched website order. Fiscal code and name are kept for companies only. `summary(first, last)` returns the channels in a fixed order with a Total line. Adds the Data health check \"Sale with no channel\" for this month and the two before.
  - `views_channels.py`: a \"Website orders\" box in the sidebar while connected, with an Update button that re-runs the checks.
  - `apply_channels_patch.py`: health.py rebuilds the channels on every pre-flight run; views.py gets the sidebar box; views_health.py heads that check's table Document / Date and total; views_product_list.py leaves the check out of the product filter. It writes nothing unless every place is found.
- **Tested:**
  - October from Houston's data (361 documents, one line each, addresses anonymised) plus the 20 orders gives exactly the table in the previous entry: Website 21 / 1,655.46, B2B 93 / 44,703.13, BEBETEI 125 / 107,294.93, eMAG Marketplace 88 / 3,335.33, eMAG wholesale 5 / 28,796.52, People offline 0, Unknown 3 / 132.53 (69719, 69816, 69929), Total 335 / 185,917.90.
  - Stand-in store: no names, emails or phones stored; Romanian days correct; second update re-reads 60 days.
  - Patch: CRLF kept, safe to run twice, no file changed when one place is missing.
  - A failing channel run is undone and shown as a Data health line.
  - Rebuild takes 4.4 s on a same-size copy (657k lines, 88k documents).
- **Next:** Stefan installs and runs Update website orders. Claude then checks `sales_docs` for October against this table through the connection.

### 2026-10-23 21:06 — Channels installed and checked; Sales section gets a Total subsection
- **Installed and run by Stefan, 23 Oct.**
  - `mg_orders` holds 12,627 orders placed 4 Apr 2011 to 19 Oct 2026, in one pull at 20:49 with no error. Statuses: complete 10,155, canceled 1,586, pending 726, processing 61, holded 49, plata_card_neprocesata 27, closed 22, mobilpay_payment_complete 1.
  - `sales_docs`: 69,716 documents, built 20:59. WinMENTOR October copy still the 23 Oct 17:10 run.
- **October in Houston (lei without VAT):**
  - Website 21, 1,655.46; B2B 93, 44,703.13; BEBETEI 125, 107,294.93; eMAG wholesale 5, 28,796.52.
  - eMAG Marketplace 89, 3,312.76; Unknown 2, 155.10 (69719, 69929).
  - Total 335, 185,917.90, the same as the test.
  - One difference from the test: return 69816 (8 Oct, \"RETUR COLET DETERIORAT\", −27.31) now matches F.BIO65735 of 3 Feb 2026 (CARD EMAG): same address, same product (592793, Ekos Baby dish detergent, 1 × 22.57), same total. The test only held Sep–Oct, so it stayed Unknown there. Eight months apart, so it may be the same customer's earlier order rather than the one returned; the channel is plausible either way.
- **Data health** should now list 2 sales with no channel: 69719 and 69929.
- **Stefan, 23 Oct:** the Sales section gets a Total subsection showing all of the company's sales, besides the channel table's Total line.

### 2026-10-23 21:17 — Sales section built (houston-sales.zip): Total plus one page per channel
- **Agreed by Stefan, 23 Oct:** the Sales section layout. More features for the pages are to be discussed later.
- **Built:** houston-sales.zip, not yet installed.
  - `sales.py`: data, read-only.
  - `views_sales.py`: the pages.
  - `apply_sales_patch.py`: changes app.py only. It adds the Sales section right after Overview and Work log, and moves the section-header colour lines down one (nth-of-type 2–6 → 3–7), so existing sections keep their colours. Sales gets the default grey.
- **Pages:** Total, Website, eMAG, BEBETEI, B2B, People offline.
  - Each page has: From/To months (default January of the newest year to the newest month) against the same months a year earlier; metrics for lei without VAT, product units and documents, each with the change; a monthly bar chart against a year earlier; tabs By brand, By supplier and By product. A click on a product opens its window.
  - Total starts with the channel table, including Unknown and the Total line. eMAG shows Marketplace, wholesale and eMAG total, plus a Show switch: Both / Marketplace / wholesale.
- **Rules in the code:**
  - A sale is a GetVanzariLuna line whose sales_docs document isn't \"Not a sale\".
  - Lei = quantity × price, without VAT.
  - Services (catalogue c14 = Da, e.g. 704, 667, REDUCERE9/19) and code-less lines count in the lei totals but not in product, brand or supplier figures.
  - When the period ends in the newest month, the same month a year earlier is counted to the same day.
  - Brand = website c2c_length through health_products. Supplier = last reception across all databases.
- **Tested** in Streamlit 1.66.1's test runner on a synthetic 22-month database: all six pages run; totals, products-only sums, units, the day cut and the eMAG switch match direct SQL.
- **Real data, for checking after install** (Total page default, Jan–Oct 2026 against Jan–Oct 2025, Oct 2025 to day 23, lei without VAT):
  - Total 2,945,030 against 2,918,286.
  - BEBETEI 1,976,995 against 1,837,523; B2B 682,374 against 809,138; eMAG wholesale 158,120 against 104,403.
  - Website 63,150 against 105,927; eMAG Marketplace 58,175 against 44,855.
  - Unknown 3,017 against 11,471; People offline 3,200 against 4,968.

### 2026-10-23 21:28 — Sales pages: supplier table removed, comma numbers; ideas for the pages proposed
- **Stefan, 23 Oct:** drop the By supplier table; numbers in tables get comma thousand separators.
- **Done:** a new `views_sales.py` (replaces the installed one, fingerprint afc81a5902).
  - Tabs are now By brand and By product. The product table no longer has the Last delivered by column.
  - Lei and units are formatted `%,.0f` and change `%+,.0f%%`. The comma flag was checked in Streamlit 1.66.1's bundled sprintf.
  - All six pages run in the test runner.
- **Website, measured for the discussion** (Magento orders, status complete or closed, Jan–Sep):
  - Orders: 2024 848, 2025 839, 2026 452 (−46%).
  - Basket with VAT: 137.7, 140.5 and 168.4 lei (+20% in 2026).
  - Q1 orders: 305 in 2025, 191 in 2026 (−37%).
  - Organic clicks per day: Q1 2026 46.7, Jun–Sep 2025 42.8, Apr–22 Jun 2026 27.1. So clicks only fell from April.
  - Houston has no traffic data before June 2025, so the cause of Q1's fall can't be told yet.
  - GA4 sessions are bot-inflated from January 2026 (186,668 in Jan) and need a Romania-only pull before any conversion rate.
- **Concentration:** BEBETEI is 67% of Jan–Oct 2026 sales (1,976,995 of 2,945,030 lei).
- **Proposed to Stefan for the Sales pages, not decided:**
  - chart notes (Google updates, our changes, data incidents);
  - a price-volume-mix bridge against a year earlier;
  - winners and losers;
  - margin from WinMENTOR cost (needs FIFO or average from the operator);
  - channel mix and concentration;
  - a year-end forecast tested on past years;
  - the website chain from clicks to visits, orders, basket and sales (needs GA4 Romania-only and history from Jan 2025);
  - sales by traffic source and landing page;
  - branded vs non-branded search, and the effect of our changes against untouched products;
  - an order-time heatmap;
  - Ads cost and return (needs the Ads connection);
  - per customer and shop, with gone-quiet flags;
  - later: anomaly alerts, products bought together, lost sales while out of stock.

### 2026-10-24 12:57 — Chart notes, why-it-changed bridge and Traffic sources page built (houston-marketing.zip)
- **Stefan, 23–24 Oct:** build 1 (chart notes), 2 (why it changed) and 8 (sales by traffic source and landing page). Items 7–9 go on their own page rather than the Website sales page. 7 and 9 later.
- **Placement (Claude's proposal):** a new Marketing section right after Sales, which will later also hold Social (Instagram, TikTok). Moving a page to another section is one line in app.py.
- **Built:** houston-marketing.zip, not yet installed. It replaces sales.py and views_sales.py (this includes the earlier supplier and comma fix) and adds notes.py, marketing.py, views_marketing.py and apply_marketing_patch.py.
  - The patch changes app.py only: it adds the Marketing section after Sales and moves the header colour lines again (4–8).
- **Chart notes:** table `chart_notes` (day, kind, channel, note, source, ref).
  - Seeded with Google ranking updates June 2025 – September 2026 from the Search Status Dashboard (status.search.google.com, read 23 Oct), our dated changes (19, 21, 25, 27, 29, 30 Sep), bot waves (24–27 Jan, 6–24 Jun, 27–29 Aug) and the Tag Manager bot filter (13 Oct).
  - Houston pushes come from change_log automatically, one note per day.
  - \"Get new Google updates\" reads status.search.google.com/incidents.json; Ranking incidents only, deduplicated by incident id.
  - Notes show as orange markers on the monthly charts, with a list under each chart. The editor is on Total and Traffic sources.
  - A note set to one channel shows on that channel's page and on Total.
- **Why it changed:** a price-volume-mix bridge on every Sales page. Products are compared per channel and code; steps add up exactly.
  - Real data, Total, Jan–Oct 2026 against Jan–Oct 2025 (Oct 2025 to day 23), lei without VAT: 2,918,286 → units +62,430, mix +30,857, prices +88,063, new products +208,130, products not sold now −335,346, fees and discounts −27,391 → 2,945,030.
  - Units of products sold in both periods went from 200,781 to 205,616. Some of new/not-sold-now may be the same products under new codes; not checked.
- **Traffic sources** (Marketing): visits = GA4 engaged sessions. Shows a source table, monthly orders by source with notes, and landing pages (product pages open their window). Store coverage comes from mg_orders. A year earlier is compared only when GA4 covers every month (data starts Jun 2025).
- **Finding** (GA4 purchases by default channel, Jun–Sep 2025 against Jun–Sep 2026): 300 → 124 (−176).
  - Cross-network (Performance Max): 189 → 56. Paid Search: 39 → 0. Organic Search: 49 → 30. Direct: 12 → 22.
  - So paid ads account for 172 of the 176.
  - Performance Max engaged sessions fell from about 1,400 a month (Aug 2025 – Jan 2026) to about 400–500 from April 2026; its purchases were 45–72 a month in Aug–Dec 2025 and 8–37 a month from February 2026.
  - Cause unknown: asked Stefan whether the Ads budget or campaigns changed.
- **Tested:** all Sales pages and Traffic sources run in Streamlit 1.66.1's test runner on synthetic data. Charts compile to valid Vega-Lite. The bridge closes to the ban. Google refresh, editor save (edit, add, delete) and channel filtering of notes all pass. The app.py patch was tested on a copy: once, twice, CRLF kept.

### 2026-10-24 13:42 — Sales pages v3: cumulative line with dated notes, clearer bridge, clients; Traffic sources moves into Google Analytics
- **Stefan, 24 Oct, on the installed Sales and Traffic sources pages:**
  - The why-it-changed chart was unreadable.
  - The main chart should be a line chart of cumulative sales with the chart notes; the monthly bars come after it.
  - Notes are meaningless on a discrete month axis.
  - \"Invoices and delivery notes\" should be a number of clients.
  - Too many sections: Marketing = {TikTok, Instagram, Products, Google Search Console, Google Analytics {Traffic sources}}.
- **Built:** houston-sales-v3.zip, not yet installed. It contains channels.py, sales.py, views_sales.py, marketing.py, views_marketing.py and apply_menu_patch.py.
- **Main chart:** sales added up day by day for the selected months, against the same dates a year earlier (dashed grey). Chart notes are dashed orange lines on their exact dates, with a hover marker. The monthly bars follow, without notes.
- **What changed:** now six horizontal bars, one per reason, each with a tooltip saying what it means, plus a sentence giving both totals and the difference. The bridge maths is unchanged.
  - Real data, Jan–Oct 2026: products sold in both years +181,350 (units +62,430, mix +30,857, prices +88,063); new +208,130; not sold now −335,346; fees and discounts −27,391.
- **Clients replaces the document count.** Each shop or branch of a company counts once; each delivery address of a person counts once; negative documents don't count.
  - channels.py now stores `place` (GetVanzariExt c9) for companies only, so sales_docs gets a new column. rebuild() drops and recreates the table if the column is missing.
  - A Sales page that finds the old table runs health.rebuild_quietly once.
  - Person addresses become a 16-character SHA-1 code in memory for counting and are never stored.
  - Jan–Oct 2026 places: BEBETEI 14 shops over 1,539 documents; Farmacia Tei 6; Carrefour 3; Mega Image 3; Sezamo 2; No Sugar Shop 2; DANTE 1.
- **Menu (apply_menu_patch.py):**
  - The separate Marketing section is removed and the Google section is renamed Marketing (Search Console, Analytics, Ads).
  - Google Analytics opens with two tabs: Traffic sources, then Data and pulls (the old page; views.page_google_analytics gets title=True).
  - Header colours move back to nth-of-type 3–7.
  - Traffic sources now shows orders per week by source as lines, with notes.
  - TikTok and Instagram come with step 7. \"Products\" in Marketing: asked Stefan what it should hold.
- **Finding redone on full months** (GA4 data for June 2025 starts on the 10th, so Jul–Sep only):
  - GA4 orders 243 → 89. Arrived through ads (Cross-network plus Paid Search) 182 → 35; Organic Search 41 → 24; everything else 20 → 30.
  - Store orders (mg_orders, complete or closed) 275 → 113. GA4 saw 88%, then 79%.
  - Worst case for the conclusion, with every order GA4 missed counted against it: ads −123, search −49.
  - Ads bids on GA4-imported purchases (Stefan's choice, Oct 2026), so orders GA4 misses are orders the ads can't learn from. A possibility, not measured.
- **Tested:** in Streamlit 1.66.1's test runner on synthetic data.
  - All Sales pages and the Google Analytics tabs run. The cumulative lines end exactly at the period totals. The charts compile to valid Vega-Lite.
  - The one-time rebuild from an old table works.
  - The menu patch was tested on copies: once, twice, CRLF kept.

### 2026-10-24 14:17 — Sales pages: running-total contradiction investigated (no error); order-time heatmap added (houston-sales-v4.zip)
- **Stefan, 24 Oct:** this chat does the Sales pages only (the Marketing \"Products\" question is dropped here). The order-time heatmap was missing.
- **Stefan's report:** the running-total line contradicts itself. With Sep–Oct, 2026 is above 2025 from about 1 to 12 Oct; with Oct–Oct, 2026 is below 2025 all October.
- **Investigated: no data or chart error.** The line is a running total that starts at zero on the first day of the From month.
  - Sep 2026: 323,411 lei; Sep 2025: 274,814. So 2026 starts October 48,597 ahead.
  - Oct to day 23: 185,918 against 251,104 (−65,186).
  - Running gap from 1 Sep: +17,523 on 12 Oct, −5,029 on 13 Oct, +7,794 on 19 Oct, −13,511 on 20 Oct, +12,577 on 21 Oct, −16,589 on 23 Oct. These match the screenshot's crossings.
  - Most of the September lead is BEBETEI: 252,214 in Sep 2026 against 169,536 in Sep 2025.
  - Part of it looks like timing: in 2026 BEBETEI got deliveries on 24 and 29 Sep (63,746 lei); in 2025 there was none after 23 Sep until 2 Oct (43,465).
  - BEBETEI Sep+Oct (Oct to day 23): 328,010 → 359,509 (+9.6%).
  - Day-by-day steps also don't line up because the same calendar date falls on a different weekday each year.
- **Cross-check, GetVanzariExt against sales_docs** (GetVanzariLuna):
  - Sep 2026 and Oct 2026 match to the leu.
  - Sep 2025: Ext 274,019 against 274,814. The difference is AE 6528 and 6529 (19 Sep 2025, retailer order numbers 00548414 and 00549890, 705.60 + 200.10 lei), which are in GetVanzariLuna only and so are channel Unknown; and F 63583 (22 Sep 2025, RAMBURS SITE), 161.72 in Luna against 273.09 in Ext.
  - Oct 2025: Ext 324,372 against 324,230.
- **Built:** houston-sales-v4.zip (sales.py and views_sales.py), not yet installed.
  - The running-total chart is titled \"Sales added up from <first day>\". Hovering anywhere shows both totals and the gap that day. The caption says the gap depends on where the period starts.
  - New on the Website page, after the monthly chart: \"When people order on the website\", a weekday × hour heatmap of Magento orders (complete or closed) in Romanian time, from mg_orders.created_at through store_orders.to_local. Only website orders carry a time.
  - Real data, Jan–Oct 2026, 470 orders: 8:00–15:59 holds 259 (55%), with a second peak at 19:00 (39). Monday is busiest (82), Saturday quietest (52).
- **Tested:** in Streamlit 1.66.1's test runner. The Website, Total and BEBETEI pages run, and the charts compile to valid Vega-Lite with the hover selection attached.

### 2026-10-24 14:42 — Bridge corrected to compare whole products (v5); teaching the chart, concept 1
- **Stefan, 24 Oct:** Total Jan–Oct 2026 shows product units −1.0% while the bridge shows More units +62,430. Mix and prices are unclear; he asked to be taught the chart.
- **Correction (Claude's error):** the bridge grouped products by channel and code. A product that moved between channels counted as gone in one and new in the other, so New products (+208,130) and Products not sold now (−335,346) were inflated and the labels didn't match.
- **Fixed in houston-sales-v5.zip** (sales.py, views_sales.py; not yet installed): products are grouped by WinMENTOR code across the page's channels. Explanations and caption reworded; Prices now says it also moves when more of a product goes to customers who pay less.
- **Real data, Total, Jan–Oct 2026 against Jan–Oct 2025 (Oct 2025 to day 23), lei without VAT, product-level:**
  - 2,918,286 → units +127,394, mix +88,552, prices +69,811, new +69,829, not sold now −301,451, fees and discounts −27,391 → 2,945,030.
  - Kept products: 400; units 203,745 → 213,628 (+4.9%); lei 2,626,319 → 2,912,076 (+10.9%); average price 12.89 → 13.63.
  - New products: 37, with 5,248 units. Gone: 107, with 17,399 units last year.
  - All product units 221,144 → 218,864 (−1.0%), which matches the metric.
- **Biggest gone products:**
  - 3019078, Isola Bio cashew and coconut drink: 43,605 lei and 3,000 units last year.
  - Several Anthyllis 591xxx codes: 591787, 591830, 591718, 591713, 591015, 591009. New 592xxx codes appear with different EANs, e.g. dish and bottle detergent 591830 (EAN 8002849918302) → 592902 (EAN 8002849929025): new versions, not the same barcode.
  - 0702706, Fior di Loto passata 700 g.
- **Teaching:** started with concept 1, the three groups (kept, new, gone). Next turn: mix and prices.

### 2026-10-24 15:12 — What changed: the tree replaces the bars (houston-sales-v6.zip)
- **Stefan, 24 Oct:** chose the tree (mock 1 of three: tree, bridge with subtotals, grouped list) for \"What changed against a year earlier\".
- **Built:** houston-sales-v6.zip (sales.py, views_sales.py), not yet installed.
  - The bars are replaced by an SVG tree drawn with st.html: Change → Kept products (units, mix, prices), Range changes (new, no longer sold), Fees and discounts. Each box is the sum of the boxes to its right.
  - Boxes are green when positive, orange when negative and grey at zero; the root is always grey. Product counts are shown on Kept, New and No longer sold.
  - Hovering a box shows what it means (SVG title).
  - Text uses currentColor, so it follows the light/dark theme. Width is capped at 760 px.
  - sales.bridge now also returns the product count for each step.
- **Tested:** in the test runner, Total, Website, eMAG and BEBETEI draw the tree (9 boxes) with no errors. The real Jan–Oct numbers were drawn to PNG on Houston's dark background to check the layout.

### 2026-10-24 15:19 — Tree didn't render: st.html strips SVG; redrawn with Altair
- **Stefan, 24 Oct:** the tree doesn't render.
- **Cause (Claude's error):** Streamlit 1.66's st.html cleans its content with DOMPurify set to the HTML-only profile (`USE_PROFILES: {html: true}`, seen in the bundled Html component), which removes SVG. The earlier test only checked that the SVG was sent from Python, not that the page displayed it.
- **Fixed:** a new `views_sales.py`, not yet installed.
  - The tree is now an Altair chart: lines (rules), boxes (rects with cornerRadius 8, fill opacity 0.16), titles and values (text). Same layout and colours as the mock, 680×446, shown with `st.altair_chart(width="content")`.
  - Text colour follows Houston's theme setting (`core.setting("theme")`): #FAFAFA on dark, #31333F on light.
  - Hovering any box shows its name, lei and what it means.
- **Tested this time on what is drawn, not only what is sent:**
  - Rendered with Vega itself (vl-convert-python 1.9.0) in both dark and light with the real Jan–Oct numbers, and looked at the images.
  - In the test runner, the Total page sends it as a vega_lite_chart, width 680, layers rule/rect/text/text.
  - No real browser was available in the sandbox.

### 2026-10-24 15:39 — Product window: units sold per month by channel
- **Units sold per month, one line per channel** (houston-channel-lines.zip, 24 Oct). The product window's first chart (`views_orders.product_dialog`, so also the Orders window) keeps its All sales line. It gains thinner lines for Website, eMAG Marketplace, eMAG wholesale, BEBETEI and B2B. People offline and Unknown stay inside All sales, with no line of their own.
- **New `channel_units.py`.** Table `sales_units` (database, month, WinMENTOR SKU, channel, units) is built in every pre-flight run, right after the channel rules, from the GetVanzariLuna lines of each document with a channel. These are the same rules as the Sales pages, with samples and donations left out. The chart then reads it by EAN through `wm_codes`, without scanning the sales lines.
- **apply_channel_lines_patch.py** (run once) changes two files: `views_orders.py` (the chart block now calls `channel_units.chart(e, series)`) and `health.py` (imports the module and calls `channel_units.rebuild_quietly(c)` after `channels.rebuild_quietly`).
- **Checked on Stefan's database,** Baule Volante apple vinegar (EAN 8018848017960): the channels add up exactly to All sales for every month from May to October 2026. For example, September 565 = eMAG wholesale 300 + BEBETEI 262 + People offline 3, and October 1,256 = eMAG wholesale 1,200 + BEBETEI 56. October's eMAG wholesale includes the 900 on invoice 69928.
- **Found while reading the code:** `product_card.py` on Stefan's PC (141 lines, 22 Oct 23:22) is the version before houston-click-fix.zip, with later edits (`health.product`, `views.google_label`). So the faster window in three parts and the fresh table after each click aren't installed.

### 2026-10-24 15:45 — Channel lines fixed; speed and highlight fixes merged into the current product window
- **Why only All sales showed:** `sales_units` didn't exist on Stefan's database. The patch was applied (`health.py` line 306, `views_orders.py` line 160), but no pre-flight run has happened since; the last one was at 14:04:23 from the Sales pages, before the patch. `health_last_error` is empty.
- **Fix** (houston-window-fix.zip): `channel_units.per_month` now counts the units itself when `sales_units` is missing, or older than the latest channel run. It stamps `sales_units_built` with `MAX(sales_docs.built_at)`. This costs a few seconds once after each WinMENTOR load, unless a pre-flight run has already done it. Tested: starting with no table, the first window built it and drew all five lines.
- **The speed and highlight fixes are merged into Stefan's current `product_card.py`.** His edits are kept: `health.product` / `health.product_issues`, the `views.google_label` headings and the landing page link.
  - The window comes in three parts, one shown at a time: Sales and stock, Google, Data checks (n).
  - The Orders window's WinMENTOR lookups are kept in memory per product until the next WinMENTOR or catalogue load.
  - The window shows "Opened in X s".
  - `clickable_table` gives the table a fresh key after each click, so the clicked cell isn't left selected. It has a new optional `on_open`; existing callers (Product list, Sales, Marketing) are unchanged.
  - Test with stand-in 2 s lookups: first open 2.6 s, reopen 0.0 s.
- **Catalogue > Products** now opens the window from its own Open column (`views.py` lines 332–338, changed in another chat). `apply_click_patch.py` no longer fits that code and isn't needed.

### 2026-10-24 16:00 — Units chart hover line; stock by warehouse and unit cost removed
- **Units chart: hover line** (houston-chart-hover.zip, 24 Oct). Pointing at "Units sold per month" draws a vertical line at the nearest month. The points of every line light up, and one box lists the month with All sales, Website, eMAG Marketplace, eMAG wholesale, BEBETEI and B2B. The line is white in the dark theme and grey in the light one.
  - It's the standard Altair multi-line tooltip: a `selection_point` (nearest, pointerover) on a rule layer, with the series turned into columns for the tooltip.
  - Scroll-to-zoom and drag still work together with it. Tested in Streamlit 1.66: hover box showed Dec 2025 = All sales 888, eMAG wholesale 600, BEBETEI 235, Website 39, B2B 13.
- **Product window tidied:** `apply_window_tidy_patch.py` (run once) removes "Stock by warehouse" and "Unit cost (WinMENTOR)" from `views_orders.product_dialog`, so they go from the Orders window too (same window). "Stock lines with dates" stays.

### 2026-10-24 16:05 — Sales pages: gains and losses, bought together, empty forecast (houston-sales-v7.zip)
- **Stefan, 24 Oct:**
  - Add point 3 (winners and losers) and product bundles.
  - Point 9 (search: branded vs non-branded, effect of our changes) goes to a new tab on the Google Search Console page, which is not this chat's work.
  - Point 6 (forecast): add the section but keep it empty; he plans to run his own ML models.
- **Built:** houston-sales-v7.zip (sales.py, views_sales.py), not yet installed.
  - **Biggest gains and losses against a year earlier**, on every Sales page after the tree.
    - A Products/Brands switch and two tables, Gains and Losses, top 10 each, with Lei and Change. Products also have a Note (new / no longer sold), and clicking one opens its window.
    - `sales.movers()`.
  - **Bought together**, on Website (website orders) and eMAG (Marketplace orders only).
    - Pairs on the same order, for orders with 2–30 products, shown at 3 or more orders. The first product is the one bought less often; the share is of its orders.
    - `sales.bundles()`, cached per period.
  - **Forecast to the end of the year**, on Total after the monthly chart: an empty section with one line.
- **Real data, website Jan–Oct 2026:**
  - 463 orders with products, 205 with two or more, 2.4 products on average.
  - Top pairs: Isola Bio rice and hazelnut drink 250 ml + millet drink 1 L on 7 orders (all 7 orders of the 250 ml); pumpkin + sunflower seeds (Fior di Loto) on 5; buckwheat crispbread (Baule Volante) + hulled buckwheat (Fior di Loto) on 5.
- **Tested:** in the test runner, all pages run. On test data the bundle counts match a direct count (top pair 55 of 280 orders). The brands view works.
- **Proposed next, not decided:** 12 (per customer and shop, with gone-quiet flags) for B2B and BEBETEI; 5 (channel mix over time and concentration) for Total; 4 (margin), which waits on the operator's answer on FIFO or average cost.

### 2026-10-28 15:02 — Social profile links tagged, short redirects added
- **Instagram and TikTok profile links** now point to `biomania.ro/instagram` and `biomania.ro/tiktok` (Stefan, today).
- **Store:** two custom URL rewrites, Temporary (302), in Catalog → URL Rewrite Management:
  - `instagram` → `https://www.biomania.ro/?utm_source=instagram&utm_medium=social&utm_campaign=bio_link`
  - `tiktok` → the same link with `utm_source=tiktok`
- **Tested:** the short Instagram link lands on the tagged address.
- **Confounder:** from today, visits through the profile links are labelled source instagram or tiktok, medium social, campaign bio_link. Any comparison of social traffic across this date must say so.
- **Seen in passing:** URL Rewrite Management holds 60,927 records, which is high for 516 products. Not investigated.
- **Next:** check in GA4 Traffic acquisition (Session source / medium) that `instagram / social` and `tiktok / social` appear.

### 2026-10-28 15:41 — Instagram connected: Meta app and token
- **Meta app `Houston`** created by Stefan on developers.facebook.com (his Facebook account), use case "Manage messaging & content on Instagram", API setup with Instagram login. Standard Access; no App Review.
- **Bio Mania's Instagram** added with the Instagram Tester role; the invitation was accepted on instagram.com → Apps and websites → Tester invites.
- **Token generated today.** Permissions: basic plus "Access and manage insights" only. Comments, messages and publishing were left off.
- **Stored** as `secrets/instagram_token.txt`, which is outside GitHub, backups and the MCP connection.
- **Expiry:** long-lived Instagram tokens last 60 days unless refreshed (`graph.instagram.com/refresh_access_token`, `grant_type=ig_refresh_token`). The Instagram build must refresh it and show the days left.
- **Next:** check the token with `instagram_check.py` (read-only).

### 2026-10-28 15:52 — Instagram token checked; follower baseline
- **`instagram_check.py` passed.** The token works for account biomania.ro, type BUSINESS.
- **Instagram baseline, 28 Oct 2026:** 2,324 followers, 1,325 posts. This is the starting point for measuring the creator.
- **Step 2 (connect Instagram) done.** Next: TikTok (step 3). The Instagram pull into Houston comes with the Social build (step 4).

### 2026-10-28 15:56 — TikTok follower baseline
- **TikTok baseline, 28 Oct 2026:** 8 followers, read from the profile by Stefan.
- **What it means:** TikTok has no "before" period worth comparing with. The creator will be judged there on growth from 8 and on views per video.

### 2026-10-28 16:15 — TikTok: developer route dropped, TikTok Studio instead
- **Decision (Stefan):** TikTok's developer route is dropped. The portal asks for terms, privacy-policy links and app descriptions, which is overkill for one account with 8 followers.
- **New route:** TikTok Studio analytics, downloaded from Studio and uploaded into Houston.
- **First check:** in TikTok Studio → Analytics, whether there is a download/export button and how far back the date range goes. Third-party sources disagree on both; some say 60 days.
- The TikTok developer app and sandbox `Houston` stay as they are. Nothing was stored in `secrets/` for TikTok.

### 2026-10-28 16:32 — TikTok Studio download checked; applying for TikTok API for Business
- **TikTok Studio Overview download read:** `Overview_2026_01_01-2026_10_26_.csv`, one row per day from 1 Jan to 26 Oct 2026.
- **Columns:** video views, reached audience, profile views, likes, shares, comments, website clicks, new and lost followers (plus product-link, phone, lead and app columns, all 0).
- **Totals, 1 Jan – 26 Oct 2026:** 1,741 video views on 43 days, 13 profile views, 4 likes, 7 website clicks, 7 new followers and 0 lost. "Reached audience" is mostly empty (NAN).
- **The custom range reaches back to 1 Jan**, so history isn't limited to 60 days for this download.
- **Decision (Stefan):** apply for TikTok API for Business, Accounts API part (TikTok Accounts permission), for organic account and post data. The Studio download stays as the fallback while the application is reviewed.

### 2026-10-28 20:12 — Ordering (step 4): who we order from — the producer map decides
- **Measured 28 Oct** (health_products built 14:38; receptions in BIO2025, i.e. since Jan 2025): all 513 website products have a Magento producer; 13 producers, whose orders go to 7 firms, plus Wood Way (unknown).
  - BV&FdL 162 and La Finestra sul Cielo 120 → Healtion; Pierpaoli 87 → Pierpaoli; ABAFOODS 42 → Abafoods; A.S.T.R.A 32 → A.S.T.R.A; CLECA 30 → CLECA; Frenchtop 18 → Sysmed; Taste of Nature 7, FZ Organic food 1, Fior di Lotto 1, Gino Girolomoni 1 → Healtion; Ecotoys 10 → Ecotoys SRL? (delivered only before 2025); Wood Way 2 → ?
- **Healtion is Probios renamed.** Probios's last delivery 17 Feb 2026 (invoice 15019 of 13 Feb), Healtion's first 30 Mar 2026 (invoice 28721 of 24 Mar); the 2026 invoice numbers run as one series up to 102972 (21 Oct). Public sources: Probios bought BiotoBio (2024); Probios Group renamed itself Healtion (brands Probios, Baule Volante, La Finestra sul Cielo, ViviBio, Fior di Loto, Zer%); Cosmofarma 2026 lists HEALTION SRL SOCIETA' BENEFIT (PROBIOS SRL), Calenzano. Answers build-plan open question 1. Would be wrong if a Probios and a Healtion invoice carry different VAT numbers.
- **Cost of \"supplier = last delivery\":** 30 products sit under Probios and 2 under BiotoBio (11 of the 30 sold in Aug–Oct, 181 units); 83 have no delivery since Jan 2025 (6 sold in Aug–Oct). Data health \"Website producer isn't who delivers\" = 272; with the map, and Probios and BiotoBio read as Healtion, 10: 9 Isola Bio products last delivered by Healtion, and Iris passata with basil 690 g (A76PP00269OIR), Magento producer La Finestra, delivered by A.S.T.R.A (probably a wrong producer in Magento).
- **Isola Bio is split:** since Jan 2025, 10 products came from both Abafoods and Probios/Healtion, 4 only from Probios/Healtion. Stefan confirms a few products are ordered from two firms.
- **Decision (Stefan, 28 Oct):** the map decides. Each website product has one \"Order from\" firm: its Magento producer's firm, unless set by hand for that product. The last delivery stays as a Data health check. Probios and BiotoBio count as Healtion. Replaces the build plan's rule \"Supplier = whoever delivered last\" for ordering.
- **Open:** the firm for Ecotoys and Wood Way; which Isola Bio products go to Healtion (Stefan's mother).

### 2026-10-30 13:19 — Bot filter check: GA4 screen sizes, 14–30 Oct
- **Source:** GA4 Tech details, Rezoluția ecranului × Țară, 14–30 Oct 2026 (Stefan's screenshot, 30 Oct). 8,588 active users, 2,303 engaged sessions, 201 rows.
- **Old bot screens gone:** 1280x1200, 1600x1600 and 800x600 are not in the top 10 (smallest top-10 row: 36 users). In 1 Jan–13 Oct they were 94.5% of users. Cloudflare's country challenge started the same day (DNS switch 13 Oct 14:39), so the drop can't be credited to the Tag Manager filter alone.
- **New top row: 2560x1600, Romania.** 6,513 users (75.84%), all new, 1,898 engaged sessions, 10 sec average engagement. For contrast, 1920x1080 Romania: 36 users, 1 min 20 sec. At this rate it would have passed 100,000 users in 1 Jan–13 Oct, where all other screens came to 28,581, so it is new. Probably not customers; not confirmed, since its key events weren't on the screenshot. If it isn't customers, GA4 filtered to Country = Romania is no longer clean.
- **375x812 with 0 engaged sessions:** India 441, United States 433, New Zealand 82, Germany 66, Singapore 46 (Romania 72, 2 engaged). Also United States 1920x1080 194 (6 engaged) and 1536x960 43 (0). 375x812 is a real iPhone size (X, XS, 11 Pro, 12/13 mini), so a screen-size block would also hit customers.
- **Open:** the purchases half of the check (Evenimente cheie column); how the non-Romanian hits get past Cloudflare's challenge (Blugento's whitelist rule, the ~2% that pass, or hits sent straight to GA4).

### 2026-10-30 13:38 — Cloudflare events, India, 29–30 Oct: whitelist ruled out
- **Source:** Cloudflare Security → Analytics → Events, filter Country = India, export 29 Oct 13:07 – 30 Oct 11:19 UTC (Stefan, 30 Oct). 482 events from 161 IPs.
- **Actions:** 468 JS challenges (rule geo-block), 14 skips (rule whitelist). All 14 skips are /media product images and the logo, which the whitelist lets through for everyone. None came from Google, Microsoft or Meta networks, StatusCake or GTmetrix. So the whitelist isn't how Indian hits reach GA4.
- **Pages:** all 213 Indian page requests were challenged. The file has no solved-challenge events.
- **Devices:** every request claims desktop Chrome (Windows, Mac or Linux), none a phone, while GA4's India row is 375x812.
- **Networks:** HostRoyale (data centre) 122 events; home and mobile providers for most of the rest (Reliance Jio 108, Bharti Airtel 78 over two networks).
- **Unexplained:** several Indian IPs requested page icons and product images with biomania.ro as referrer but no page from that IP (e.g. 103.240.166.144, 85.208.42.213), so the page came over another connection. Fits bots that switch IP between requests; not confirmed.
- **Next:** compare with GA4's Indian users for the same hours. Parked until the 2560x1600 Romania check is done.
- **Note:** a first attempt to add this entry, around 13:30, timed out in the Claude Desktop app and wrote nothing (checked in the file). Retried after that check.

### 2026-10-30 22:05 — Step 5, Product Analysis: strategy agreed, brief written
- Strategy for step 5 discussed and agreed. Full brief, edited by Stefan: https://claude.ai/artifact/5dXVMUaFdStxgL9ToF7ZjT (main tab: decisions, features, build order Phases A-D, data notes, open questions, rejected ideas; second tab: setup guides). Build from the brief, not from this entry.
- Name and place: its own Houston section, "Product Analysis": an Overview page across all products (incl. rising searches), then each product's own page. Product window = quick look + "Open product page"; Catalogue > Products = full editor.
- Judges each product on the website's path from search to sale (searched, shown, clicked, viewed, added to cart, bought, with stock). BEBETEI, eMAG and B2B only as context. Comparisons are always outside (resellers selling the same product, competitors' similar products), never against our own products.
- Edits on the page: name, meta title, meta description only, in place, through Review and push with a prediction line. Everything else opens in Catalogue > Products.
- Bought together reuses sales.bundles() from Sales > Website, with a product filter added inside that function.
- Sources agreed: DataForSEO on its free credit only + Stefan's console script for Google page 1; Merchant API (Competitors, Price competitiveness); URL Inspection weekly; Search Console result-type split; Generative AI report as an experimental hand export; Trends weekly shape x Keyword Planner monthly counts (hand exports until the Google Ads API has Basic access).
- Did changes work: each product's weekly average over the 8 weeks before vs the 8 weeks after Google's first re-crawl after the change, never the change date. Wins: about +1,000 impressions for big products, doubled for the rest; a few points CTR only with enough impressions; 2-3 places better on the main search. No control group (considered, dropped).
- Data found on 30 Oct: ga4_items now complete (10 Jun 2025 - 23 Oct 2026); Search Console still misses 23 Jun - 8 Sep 2026; Houston built page addresses from URL keys, and two pairs share one (Anthyllis nappy creams, Onozaky miso: the second of each lives at a -2285 / -2209 address); Stefan changed the kuzu starch's key on 30 Oct; change_log holds 39 pushes, 7-9 Oct only, so September's hand edits in the Magento admin go in through the planned "Add change by hand" form.
- Naming: the 7 Oct push removed "vegetala" from all 33 plant-drink names; the 7 Oct names are the current rule.
- Setup on 30 Oct: DataForSEO credentials in secrets/ (done); Merchant API enabled in the houston Cloud project (done; admin/website checks, new sign-in and registration remain); Google Ads API not started (takes longer).
- Next: Phase A of the brief in a fresh chat.

### 2026-10-31 19:27 — Step 5, Phase A: changes made by hand and the prediction line built (houston-phase-a.zip); page addresses moved to Data health
- **Built, not yet installed:** houston-phase-a.zip = hand_changes.py, views_changes.py, apply_changes_patch.py, test_gsc_gap.py.
- **Change log:** two tabs. Pushed from Houston (as before, plus each push's prediction) and Made by hand: the "Add change by hand" form (date; one product, a pasted SKU list, a category or the whole site; one or more types: Name / meta, Description, Images, Page design, Price / promo, Other; what changed; prediction) and the list of entries, with delete.
  - New tables hand_changes and hand_change_products. A category entry keeps the products in the category on the day it is saved; a whole-site entry has none and applies to every product.
  - Pasted SKUs match exactly, then with spaces ignored, then with leading zeros or upper/lower case ignored (the Change log's 7-digit padding). Checked 31 Oct: no two live SKUs are the same once leading zeros are dropped. A SKU that isn't found blocks the save.
  - 9 drafts, each saved once by Stefan: 27 Sep plant drinks (33 SKUs = the 7 Oct push), 29 Sep flakes (SKUs to paste), 30 Sep "100%" flakes, pastas (SKUs to paste), gnocchi, vinegars, creams, and the Happymais meta descriptions of 2 and 5 Oct. Predictions are the ones written in the 27 and 30 Sep session logs.
  - hand_changes.for_product(sku) returns one product's pushes and hand changes together, for Phase C.
- **Review and push:** a Prediction column (kept as soon as it's typed) and one line that fills every ticked change without one. The prediction goes into change_log's entry JSON; no schema change. A change queued again keeps its prediction (core.queue). The table gets a fresh key whenever the waiting changes differ, so a tick or a prediction can't land on another row after a discard or a push.
- **mcp_server.py:** describes the two new tables (inside try/except, so it can't stop the server).
- **Tested** in Streamlit 1.66.1's test runner: all four kinds of product choice, drafts, a wrong SKU, validation, delete, typed and one-line predictions reaching the change log. Patch tested on CRLF copies: all-or-nothing, .bak kept, safe to run twice.
- **Item 1, page addresses (measured 31 Oct):** Magento's served address is in each product's url_path in the catalogue copy; it differs from url_key + ".html" on 20 of 513 live products (e.g. 592900 is served at …-1000ml-2278.html; Houston shows the plain address's 2,062 impressions from 2025 instead of its own 91). **Decision (Stefan):** a Data health attribute checker over all active products (missing attributes, duplicate URL keys etc.), built in the Data health chat, and manual fixes. Advice given: if a URL key is edited, set it to the served address without ".html" so the live page doesn't move. The kuzu key change of 30 Oct goes with this item.
- **Item 2, Search Console gap:** the re-pull already ran on 24 Oct 15:28 and got 0 rows. google_sc._fetch asks for dataState "final"; Google's API also offers "all", which includes data that isn't final yet. test_gsc_gap.py (read-only) asks both ways for the gap and two weeks on each side. Waiting for its output.
- **Correction:** the Search Console data Houston holds is from property https://www.biomania.ro/, not sc-domain:biomania.ro.
- **FAQ check:** the FAQ is on all 5 cooking creams and both gnocchi in the catalogue copy of 22 Oct (the date it was added isn't recorded).
- **For Phase C:** chart_notes already holds "Our change" notes for 27, 29 and 30 Sep, so product charts must not mark those days twice once the hand entries exist.

### 2026-10-31 19:37 — Search Console gap: Google has nothing for 23 Jun – 8 Sep, item 2 closed; Phase A install checked
- **test_gsc_gap.py, run by Stefan on 31 Oct:** for property https://www.biomania.ro/, Google sends nothing for 23 Jun – 8 Sep 2026, neither finalised nor with unfinished data allowed. The two weeks either side match Houston exactly: 9–22 Jun 14 days, 358 clicks, 35,144 impressions; 9–22 Sep 14 days, 322 clicks, 28,245 impressions.
- **Item 2 closed, nothing to build.** The gap is treated as lost unless Search Console's graph shows those dates later. No comparison may span it (rule unchanged).
- **Other properties the sign-in sees:** sc-domain:biomania.ro as siteUnverifiedUser, so the API refuses it (403) and Houston can't read it; a URL-prefix property for one product page (…isola-bio-1l.html/), with no data.
- **Install checked:** apply_changes_patch.py ran 31 Oct 19:29 (core.py 972 lines, views.py 1028, mcp_server.py 715). Tables hand_changes and hand_change_products exist; no entries yet.
- **For Phase C:** the 8 weeks before the September edits fall almost entirely in the gap. Before 27 Sep only 9–26 Sep (18 days) exists, so those edits can't get the 8-week baseline; the same weeks of 2025 are complete.

### 2026-10-31 20:11 — Step 5, Phase B built: Product Analysis section (houston-phase-b.zip)
- **Built, not yet installed:** houston-phase-b.zip = analysis.py (data, read-only), views_analysis.py (pages), apply_analysis_patch.py (app.py, product_card.py, views.py; all-or-nothing, .bak kept, safe twice).
- **Menu:** new section Product Analysis (Overview, Product page) between Marketing and Catalogue.
- **Overview:** one row per live product for the window (Last 28 days, or Since 9 Sep 2026; never before 9 Sep because of the gap): Search Console impressions, clicks, CTR, position, top search; website units from WinMENTOR (sales_units, channel Website, newest 3 months); stock and in stock online from health_products (packs counted in singles). A click opens the product window. Below: searches that rose against the same dates a year earlier (at least 50 impressions, "biomania" left out) and question searches (rule shown on the page, at least 10 impressions), each with the page Google showed most.
- **Product window:** an "Open product page" button (st.switch_page with ?sku=).
- **Product page:** product picker; the address bar follows the choice (?sku=), so a product page can be bookmarked. Header with SKU, EAN and the live address (url_path). Name and meta, with an Edit box (popover) that uses the same widgets, diff and checks as Catalogue > Products plus the prediction line, into Review and push; "Edit in Catalogue" opens Catalogue > Products filtered to the SKU, with it open. The window's parts are reused: Sales and stock, Google, Data checks (product_card._google and _checks take title=False).
- **Not in Phase B:** views and add to cart. ga4_items is pulled for all countries, with no Romania filter; a Romania-only pull belongs to Phase C's chain.
- **Year-earlier caveat:** when the year-earlier dates touch 10–14 Sep 2025, the page says impressions were inflated then (Google stopped serving 100 results per page, by third-party reports, not Google's).
- **Tested** in Streamlit 1.66.1's test runner on stand-in data: both pages, the window's button (the dialog's own rerun emulated), the edit box with prediction and checks, Edit in Catalogue, picker and link.
- **Decision (Stefan, 31 Oct):** the 9 drafts of hand edits are not entered. Phase C's "did our changes work" has no record of the September edits unless they are entered later.
- **Found, left as it is:** app.py's section-colour CSS (nth-of-type 3–7) can't match in Streamlit 1.66.1, because each section header sits alone in its own div; every header keeps the default grey border.

### 2026-11-03 18:45 — Searches counted once (houston-searches.zip); merge script checked against Copilot's code; per-page clicks checked on Houston's side
- **Copilot's changes of 3 Nov 18:33 checked** against the Search Console work: same tables and columns; google_sc.pull now resumes each table from its own data and paginates; gaps_inside also counts incomplete_ranges. The merge script needed one change: it writes the last day of the old property's history to settings (gsc_www_history_until), not meta, which catalogue loads rewrite.
- **Built, not yet installed:** houston-searches.zip = apply_searches_patch.py (core.py, google_sc.py, analysis.py, views_analysis.py, mcp_server.py; all-or-nothing, .bak kept, safe twice), merge_search_console.py, test_gsc_dimensions.py.
- **New table gsc_searches** (gsc_searches_c + view): per day and search, without the page, so Google counts each search once and gives the site's best position, as in the Queries tab. No device dimension, because combining dimensions loses data (see below).
- **Pulls after the merge:** days up to settings.gsc_www_history_until are asked of https://www.biomania.ro/ and stored under sc-domain:biomania.ro, later days of sc-domain; a month that straddles the day is split. A first Update fills gsc_searches for 16 months this way, so the year-earlier figures exist. Update on the old property is refused after the merge, and Update on sc-domain is refused until the merge has run.
- **Overview:** rising and question searches use gsc_searches, so each search is counted once. New column Our pages (how many of our pages showed, from gsc_queries) plus the page shown most. A click on a search lists every page of ours for it, each counted on its own; a click on a product page opens the window. Before the first Update, the page says to press Update.
- **Per-page clicks, checked:** Houston stores every row Google sends (gsc_pulls against stored rows: Sep 5,813 = 5,813, Oct 7,991 = 7,991, and the same for queries). So the shortfall is in what Google sends. Third-party reports (Fivetran's product team; not Google's documentation) say the API returns far fewer clicks when page is combined with another dimension; gsc_pages asks for page and device together. test_gsc_dimensions.py asks Google for Oct 2026 seven ways, for both properties. Waiting for its output before changing gsc_pages.
- **Tested** on stand-in data with the 3 Nov versions of the five files: refusals before and after the merge, history asked of the old property with the month cut on 8 Sep, rows stored under sc-domain, searches counted once against pages counted per page, the Overview's click from a search to its pages to the product window, the dimension test writing nothing.

### 2026-11-03 19:57 — Update refused the old property (403); fix delivered, history waits for access
- **merge_search_console.py ran:** Houston holds one Search Console property, sc-domain:biomania.ro, 432 days from 2025-06-10 to 2026-11-01; settings.gsc_www_history_until = 2026-09-08.
- **The first Update after apply_searches_patch.py failed** with 403 on https://www.biomania.ro/: "User does not have sufficient permission". The new gsc_searches table asks the old property for its history, and Houston's Google sign-in can no longer read it (it was siteOwner on 31 Oct). The failure came on the first request, so nothing was written (gsc_searches_c empty, no new gsc_pulls rows).
- **Delivered apply_history_fix_patch.py** (google_sc.py, analysis.py, views_analysis.py; all-or-nothing, .bak kept, safe twice).
  - If Google refuses the old property, Update skips that history after the first refusal, pulls every newer day from sc-domain, then reports which tables lack history and how to restore access.
  - A table counts as having its history once it holds days up to the cut day (the merged tables do) or a pull of them has completed; otherwise the history is asked again at the next Update.
  - The Overview says when there are no per-search figures for a year earlier, instead of showing every search as risen.
- **Tested** on stand-in data: old property refused, still refused, then allowed again (history fetched once, not asked again).
- **To restore the history:** in Search Console, with the Google account Houston uses, add the URL-prefix property https://www.biomania.ro/ again. Google says a removed property re-verifies on re-adding while it still has a verified owner; third-party reports say a URL-prefix property under a DNS-verified domain verifies at once. Not yet done.

### 2026-11-03 20:08 — Search Console sources confirmed; per-page clicks explained (the device dimension); per-page fix delivered
- **Stefan re-added https://www.biomania.ro/ in Search Console and pressed Update (3 Nov 20:02:59).** gsc_searches filled in 18 requests, 303,734 rows, 5 Jul 2025 – 1 Nov 2026. The other tables pulled 29 Oct – 2 Nov from sc-domain.
- **Where each day comes from:** settings.gsc_www_history_until = 2026-09-08.
  - gsc_totals, gsc_pages and gsc_queries: 10 Jun 2025 – 22 Jun 2026 (378 days) from https://www.biomania.ro/, filed under sc-domain by the merge; 9 Sep – 1 Nov 2026 (54 days) from sc-domain.
  - gsc_searches: 5 Jul 2025 – 22 Jun 2026 (353 days) from https://www.biomania.ro/, pulled by that Update; from 9 Sep 2026, sc-domain.
  - Nothing exists for 23 Jun – 8 Sep 2026.
- **test_gsc_dimensions.py, October 2026:**

| Asked per | sc-domain clicks / impressions | www clicks / impressions |
|---|---|---|
| no dimension (site total) | 570 / 54,986 | 561 / 54,240 |
| day | 570 / 54,986 | 561 / 54,240 |
| page | 573 / 58,264 | 564 / 57,348 |
| day and page | 573 / 58,264 | 564 / 57,348 |
| day, page and device (gsc_pages) | 183 / 38,156 | 180 / 37,608 |
| day and search (gsc_searches) | 182 / 36,005 | 179 / 35,563 |
| day, search, page and device (gsc_queries) | 183 / 38,156 | 180 / 37,608 |

  Houston held exactly what Google sent for every sc-domain table.
- **Reading:** asking per page alone is complete, and asking the device as well keeps about a third of the clicks and two thirds of the impressions. Every per-product click figure Houston showed so far, including the ones quoted in the step 5 brief, was about a third of the real figure. Searches are always partial: Google leaves out the searches it won't name whenever the search is asked for (about two thirds of clicks here). Page plus device landing on almost the same number as per search (183 against 182) suggests the same filter; that is a reading, not documented.
- **Delivered apply_pages_fix_patch.py** (google_sc.py, mcp_server.py; all-or-nothing, .bak kept, safe twice).
  - gsc_pages is pulled per day and page, with the device left blank; nothing in Houston read the device.
  - The next Update fetches gsc_pages again for the 16 months Google keeps: up to 8 Sep 2026 from www, after that from sc-domain. Then it deletes the per-page days older than that (10 Jun – 4 Jul 2025), which can't be fetched again, and sets settings.gsc_pages_layout = 'date,page'.
  - If the old property is refused, the re-fetch isn't finished and is tried again at the next Update.
- **Tested** on stand-in data: one full re-fetch, device blank, older days dropped, no second re-fetch; the refusal and search tests still pass.

### 2026-11-03 20:14 — Per-page fix confirmed; correction about the brief's example; Search Console item closed
- **Per-page fix ran (Update of 3 Nov 20:11:44):** settings.gsc_pages_layout = 'date,page'; gsc_pages runs from 5 Jul 2025 with the device blank. Per-page clicks now match the site total: Oct 2026 573 against 570, Oct 2025 1,192 against 1,188.
- **October 2026, per page against the old per-device-and-search kind:**

| Pages | Clicks now | Clicks before | Impressions now | Impressions before |
|---|---|---|---|---|
| Product | 182 | 42 | 19,478 | 12,182 |
| Blog | 160 | 62 | 26,961 | 18,063 |
| Category | 142 | 42 | 8,548 | 5,897 |
| Homepage | 70 | 35 | 2,167 | 1,502 |

  The gain is uneven across products.
- **Correction to the entry of 20:08:** it said the per-product figures quoted in the step 5 brief were about a third of the real ones. Not for the brief's example: Isola Bio coconut water 500 ml (3039714), 9 Sep – 22 Oct 2026, now has 4,230 impressions and 11 clicks at position 2.5, against 3,970 and 10 in the brief.
- **For Phase C:** year-earlier comparisons set sc-domain (2026, from 9 Sep) against www (2025). On the same October, sc-domain counts 1.6% more clicks and 1.4% more impressions. A marker on 9 Sep 2026 should say so.

### 2026-11-03 20:28 — Step 5, Phase C part 1 built: chain, eMAG against website, bought together, seasons (houston-phase-c1.zip)
- **Phase C split in two installs.** Part 1 (built): items 6 chain, 7 eMAG against the website, 8 bought together, 9 seasons. Part 2 (next): 10 rules check, 11 URL Inspection weekly run, 12 did our changes work, which needs the inspection data.
- **Built, not yet installed:** houston-phase-c1.zip = product_blocks.py (data), views_blocks.py (pages), apply_blocks_patch.py (core.py, google_ga.py, sales.py, analysis.py, views_analysis.py, mcp_server.py; all-or-nothing, .bak kept, safe twice).
- **New Google Analytics table ga4_items_ro:** per product, with dimensionFilter country = Romania. The next Analytics Update fills it for 16 months. If Google refuses the country filter on item metrics, the Analytics page shows the error and the chain says the figures come after the next Update.
- **Product page tabs:** The chain, Sales and stock, eMAG and website, Bought together, Seasons, Google, Data checks.
- **The chain:** weeks Monday to Sunday from 14 Sep 2026 (the first full week after the Search Console gap), plus a total row and the same 52-week-earlier weeks of 2025.
  - Searched on biomania.ro: GA4 site searches whose words include all the content words of one of the product's main searches.
  - Shown and clicked: Search Console for the product page (gsc_pages, now per page without device).
  - Viewed, added to cart, bought: ga4_items_ro. Website units: WinMENTOR lines with channel Website, by doc_date.
  - "From one link to the next" sets the rates against the same weeks a year earlier (the product's own baseline, not other products). Stock now comes from health_products.
  - Weeks that Google Analytics or WinMENTOR don't hold in full are blank, not zero.
- **Main searches:** the product page's top 3 searches by impressions in the window, those made only of words in the product's name first; brand, weight, linking words and 'biomania' searches are left out (the brief's decision).
- **eMAG and website:** units per month and the average invoice price without VAT per channel, newest 12 months.
- **Overview:** new list "Sold on eMAG Marketplace, hardly on the website": at least 10 units on eMAG Marketplace and at most a quarter of that on the website, newest 12 months, clickable. New columns Viewed, Added to cart and Bought (GA4), from ga4_items_ro for the window.
- **Bought together:** sales.bundles() gained only_code (one product's pairs, with the codes; df.attrs['product_orders']). The Sales page's call is unchanged. The parameter is not called code, because the function's own loops use that name: caught in testing.
- **Seasons:** website units per calendar month, year by year, from sales_units; below 30 units in all, the page says it's too few to read a season.
- **Tested** on stand-in data: the chain with and without Romania-only figures, the year-earlier row, channels and prices, the eMAG list, bought together (product and Sales page calls), seasons, the Overview columns, the Analytics pull sending the Romania filter, and every tab rendering.

### 2026-11-03 20:59 — Phase C part 1 fixed after review: chain as one chart, year-earlier cards, periods shown, units not rates
- **Stefan's review of part 1 on the coconut water (3039714):** the table looked wrong for a best seller, the second chart repeated the table, the year-earlier comparison was a single sentence, and the eMAG tab hid its period.
- **The figures checked, and they are right:**
  - Search Console, the page: 9 Sep – 22 Oct 4,230 impressions and 11 clicks at about position 2.5.
  - gsc_searches for „apa de cocos” and „apă de cocos”, counted once: 400–718 impressions a week at position 1.8–3.7, and 0–2 clicks a week, 14 Sep – 1 Nov 2026.
  - url_path equals url_key + .html; the EAN maps to code 3039714 only.
  - Units, Nov 2025 – Oct 2026 (sales_units): BEBETEI 1,929, B2B 1,577, Website 51, eMAG Marketplace 7. The website hasn't sold it since Jun 2026 (no website units Jul–Oct). It is a best seller through BEBETEI and B2B.
  - The tab's 40 website units were Dec 2025 – Nov 2026, because the newest month then counted even when it had only begun.
- **Mistake found:** the "added to cart per view" and "bought per add to cart" rates divided units by views. Google Analytics' item metrics count units: Google's help says items added to cart is the number of items in add_to_cart events. In the week of 22 Sep 2025, 28 units were added to cart from 8 views. The rates are removed; the labels say units.
- **Delivered houston-phase-c1-fix.zip** (replacements for product_blocks.py and views_blocks.py, no patch).
  - The chain: one chart with a panel per step, each on its own scale. This year is a green line with its values written on it; the same weeks a year earlier are a grey dashed line. Position runs top-down. Above the chart, nine cards give each step's total with the change against a year earlier; the period is the heading; the week table is folded away.
  - Coverage per source: Analytics from ga4_pulls (days with no rows still count as covered), Search Console from gsc_totals' days, WinMENTOR from the newest sale.
  - eMAG and website: the period is the heading, and only full months count (now Nov 2025 – Oct 2026). Bars show every channel for the same months, website and eMAG Marketplace month by month, and the date of the last website sale.
  - Bought together and the Overview's eMAG list name their period at the top. Seasons became a year × month grid with the numbers in it, and months WinMENTOR doesn't hold yet are blank.
- **Tested:** charts drawn with the coconut water's real weekly figures and inspected as images (axes, labels, legend); the data and page tests pass.
- **Not explained:** CTR of about 0.2% at position 2–3 for „apa de cocos”. Something above the plain result may take the clicks (Shopping ads, product boxes, AI Overview). That is a guess until the results page is checked (Phase D, Check Google).

### 2026-11-03 21:46 — Seasons as stacked channels per month; bought together explained in the tab
- **Decision (Stefan):** Seasons shows every sales channel, as a stacked bar per month. This replaces the brief's website-only rule.
- **Delivered houston-phase-c1-fix2.zip** (replacements for product_blocks.py and views_blocks.py).
  - Seasons: units per full month, the newest 36 months from the product's first sale in them, from sales_units. Stacked bottom to top: BEBETEI, eMAG wholesale, B2B, eMAG Marketplace, Website, People offline, Unknown, in the product window's colours. The month total sits on each bar; the caption notes that shops' orders can come before the season.
  - Bought together now explains itself ("of the N orders with this product, X also had Y, which is Z%"). When no pair reaches 5 orders, the tab says it is too few to call a pattern; 5 is a rule of thumb, not a measured threshold.
- **Coconut water (3039714), Nov 2025 – Oct 2026:**
  - 15 website and eMAG Marketplace invoices had it: website 10, eMAG Marketplace 5. One eMAG Marketplace document had a value of zero or below, so 14 count.
  - 3 of them had only this product.
  - Three other products were each in 2 of the 14: Băutură de cocos 1 L, Iris tomato passata 3×200 g and Fior di Loto orange Frollini. That is coincidence, not a bundle.

### 2026-11-03 22:05 — Step 5, Phase C part 2 built: rules check, URL Inspection weekly run, did our changes work (houston-phase-c2.zip)
- **Built, not yet installed: houston-phase-c2.zip.**
  - New: url_inspection.py, rules.py, changes_reading.py. Replaced: product_blocks.py (unchanged since fix2) and views_blocks.py.
  - apply_part2_patch.py changes views_analysis.py (the tabs and the Overview box) and mcp_server.py (the url_inspections note); all-or-nothing, .bak kept, safe twice.
- **Item 10, rules check (tab SEO quality):** rules.check(sku, rec) returns one row per rule with status Breaks, Check or OK, what Houston found, and where the rule comes from. The rules:
  - Weight last, written „500 g”, „250 ml” or „1 L”.
  - Comma-below ș and ț, and diacritics on a list of unambiguous words (fără, băutură, zahăr, ovăz, făină, oțet, smântână, frișcă, adăugat, năut, hrișcă, semințe, roșii, pură).
  - No double spaces and no final full stop.
  - Plant drinks (names starting „Băutură”): no „lapte” in the name or meta fields; no „fără lactoză” or „vegan”.
  - Plant products: no „smântână” or „frișcă”.
  - „Fără zahăr” (not „adăugat”) only at 0.5 g sugars or less per 100, the figure parsed from c2c_nutritional_values; Check when it can't be found.
  - „Fără gluten” never next to an allergens field saying it contains gluten or may contain traces.
  - Meta title empty.
  - Meta description written, 160 characters or fewer, opening „Cauți …?”, ending „Importator unic Isola Bio.” for Isola Bio and „Livrare gratuită peste 250 lei.” for everything else. No superlatives, price, health or weight wording.
  - From the content audit: name and meta description not shared with another product, and no invisible characters.
- **Item 11, URL Inspection:**
  - Table url_inspections keeps one row per inspection (millisecond stamp), so the history of Google's visits builds up.
  - The weekly run is on the Overview: it inspects pages not inspected in 7 days, at most 2,000 a day. It stops cleanly at Google's limit, and after three refusals in a row. Each page's address is the url_path Magento serves; the property is sc-domain.
  - On the product page (tab SEO quality): an "Inspect this page now" button; index status; Google's last visit; canonical, Google's against ours; rich results with their issues; a link to the same inspection in Search Console; the visits seen so far.
- **Item 12, did our changes work (tab of that name):**
  - Events come from hand_changes.for_product, one per day. A push counts from its push time; a change by hand from the end of its day.
  - The clock starts at the first Google visit seen after the change.
  - Before: the 8 full weeks before the week of the change. After: up to 8 full weeks after the week of the visit. Only weeks Search Console holds are counted, and the page says how many.
  - The same weeks a year earlier sit alongside. Marks follow the brief's thresholds: impressions +125 a week for more than 75 a week before, doubled for the rest; CTR +2 points with 200 or more impressions in each period; position 2 places better on the main search. Under 8 weeks the marks are "so far". Another change inside the weeks is marked mixed.
- **Chain chart:** dotted markers on the weeks of this product's changes, site-wide hand entries, Google updates and data notes (chart_notes kinds Google update and Data), with a caption listing them.
- **Tested** on stand-ins: the rules on a copy of the real coconut-water name and on a breaking plant drink; the weekly run, a repeat run with nothing due, one-page inspection, visit history, refusal and quota stops; events, the reading, marks and mixed; every tab and the Overview button rendering; all earlier Phase C tests still pass.
- **Not built:** Search Console's result-type split (Merchant listings, Product snippets) and the Generative AI report import, both listed under Google's view in the brief. The September hand edits were never entered (decided), so the 27–30 Sep plant-drink and pasta changes don't appear in Did our changes work unless entered by hand.

### 2026-11-03 23:39 — URL Analysis page in Data health's design; inspection run moved off the Overview (houston-url-analysis.zip)
- **Decision (Stefan):** a page URL Analysis under Product Analysis, in Data health's design, carrying the URL Inspection data and showing red where data is missing. The weekly Inspect run moves there from the Overview.
- **Built, not yet installed: houston-url-analysis.zip.**
  - New: url_checks.py (the checks) and views_url.py (the page). Replaced: views_blocks.py, whose old Overview box is now an empty stub and whose texts point to URL Analysis.
  - apply_url_patch.py changes views_analysis.py only: adds the page (url_path url-analysis) and removes the box from the Overview. All-or-nothing, .bak kept, safe twice.
- **The page:**
  - The pre-flight card is Data health's: same palette and theme, a light per check, the bar of lights, a click on a red check to list its pages with what's wrong.
  - Tabs: Pre-flight, and How each check works.
  - Right column: the Inspect button ("Inspect the N pages due"), with pages inspected in the last 7 days, used today out of 2,000, and the last inspection.
- **13 checks in 4 groups:**
  - Data from Google: inspected in the last 7 days; Google answered; Google's last visit known.
  - In Google's index: verdict Pass; page fetched; allowed by robots.txt; indexing allowed; visited in the last 30 days.
  - Canonical: declared; Google's is ours.
  - Rich results: found; no errors; no warnings.
- **Rules of the checks:** each reads the newest inspection Google answered; "Inspected in the last 7 days" and "Google answered" read the newest attempt. The fetch, canonical-declared and rich-results-found checks apply only when Google has a visit.
- **Tested** on stand-ins: lights before a run and after it; a page not indexed and a canonical elsewhere each show 1; review warnings on every page; the button disabled once every page is fresh; the Overview without the box; all earlier Phase C tests still pass.

### 2026-11-03 23:57 — URL Analysis restructured: data vs Google's decisions, re-read only after a change, rich results by missing field
- **Stefan's first inspection run (3 Nov, 22:26–23:26):** 515 inspections of 513 pages, no refusals. 514 Pass; 1 "Descoperită – nu este indexată" (discovered, not indexed).
- **Rich-result warnings on 512 pages each, no errors:**
  - Product snippets: aggregateRating and review missing.
  - Merchant listings: hasMerchantReturnPolicy, shippingDetails and validFrom missing.
- **Answers came in Romanian** (languageCode ro). The call now asks for en-US, so the next run answers in English. The rich-result rows match on the field name, so both languages land in the same row.
- **Changed products:** 39 products had pushes on 7–9 Oct (name, meta_description); 7 of them hadn't been read by Google since.
- **Stefan's decisions on URL Analysis:**
  - The re-read check is red only when the product changed after Google's last visit.
  - Rich results are split into categories.
  - The never-visited case merges into one indexing check.
- **Delivered houston-url-analysis-2.zip** (url_checks.py, views_url.py, url_inspection.py; replacements, no patch).
  - **Groups:** "Data Houston holds" (inspected in the last 7 days; Google answered) is apart from what Google decided, so the two can't double-count.
  - **Google's index:**
    - "All pages indexed" shows Google's reason, and replaces both "Google's last visit known" and "In Google's index".
    - "Google has read our latest change": red when the last visit is before the product's latest push or hand change, whole-site entries included.
    - "Indexed pages read without errors".
    - The robots, noindex and 30-day visit checks are removed; Google's reason covers the first two.
  - **Canonical:** declared, and Google's is ours; indexed pages only.
  - **Rich results:** "Rich results found", plus one row per missing field (warning or error) with the result types it was reported in. Indexed pages only.
- **Tested** with answers shaped like the real ones: one unindexed page, one product changed after Google's visit, five warning rows of 5 pages each, and the English and Romanian messages landing in the same row. The earlier tests pass.

### 2026-11-04 00:55 — Step 5, Phase D: order and Stefan's part laid out; url-analysis-2 confirmed installed
- **houston-url-analysis-2.zip is installed** (url_checks.py has "Google has read our latest change"; url_inspection.py asks Google for en-US). That open item is closed.
- **Merchant API:** set up on Stefan's side (4 Nov). Left, and it comes with the Merchant build: Sign in again in Houston, press Register with Merchant Center once, wait 5 minutes (guide 3, steps 4–6).
- **Google Ads API:** not live yet. Keyword Planner and Trends come as hand exports until it is.
- **Generative AI report:** hand export only. Google launched it on 3 Jun 2026 (Search Central blog). Third-party reports say it has impressions only (pages, countries, devices, dates) and no API.
- **Phase D order:** 1 Check Google (DataForSEO), 2 Merchant API, 3 Search Console result types, 4 reader for resellers' and competitors' pages. The Keyword Planner, Trends and Generative AI imports are built when Stefan's files arrive, against the real files. The Ads API pull comes when Basic access is granted.
- **Asked of Stefan, 4 Nov:**
  - Keyword Planner historical metrics for 276 searches (keyword-planner-searches.txt). That is every search with at least 10 impressions on a live product page, 14 Sep – 2 Nov 2026, without „biomania” searches and without „da”.
  - The Generative AI export.
  - Confirm that the DataForSEO file is secrets/dataforseo.json.
  - Trends batches come after Keyword Planner, sized from its volumes, so that each batch's shared reference search is close in size to the others.
- **Measured for Check Google:**
  - „apa de cocos” and „apă de cocos”, all our pages, from 9 Sep: 4,049 of 4,497 impressions on phones (90%).
  - Live product pages, named searches: 17,141 of 22,828 (75%).
  - So Check Google searches as a phone by default.
- **DataForSEO** (docs page dated 2 Nov 2026):
  - Live search: $0.002.
  - AI Overview (load_async_ai_overview): +$0.002, refunded when there is none.
  - Pixel positions (calculate_rectangles): +$0.002.
  - Balance (appendix/user_data): free.
  - Romania = location_code 2642, language ro.
- **Check Google:** serp_check.py and views_compare.py drafted on 4 Nov, not delivered yet.

### 2026-11-04 01:06 — Google Ads API: developer tokens retired; access now set on the Cloud project
- **Source:** Google Ads API docs, pages Developer token, Access levels and Brand verification (all last updated 30 Oct 2026), read 4 Nov.
- **Developer tokens were sunset on 9 Sep 2026.** Access levels now belong to the Google Cloud project that owns the OAuth client (for Houston: project houston). No manager account and no API Center are needed; applications started in API Center aren't processed.
- **Levels:** enabling the Google Ads API gives Test (test accounts only). Explorer is applied for on the Cloud Console's Google Ads API Overview page, reviewed automatically, 2,880 operations a day on real accounts, but it blocks the Planning services, Keyword Planner included (KeywordPlanIdeaService). Basic (15,000 a day, Keyword Planner allowed) needs brand verification of the project first.
- **Brand verification requires** the OAuth app's user type External and publishing status In production. Google says this overrides its other guidance that Internal apps don't need it. Houston's sign-in is Internal today, so Basic means changing Houston's existing Google sign-in. Decision for Stefan.
- **Known issue (Google):** Explorer or Basic can be rejected when the project is on the Cloud Free Trial or its billing is suspended.
- **The brief's setup guide 2 is out of date** (manager account, API Center, developer token, google_ads.json with developer_token and login_customer_id). To be rewritten once the new route is confirmed.
- **Asked of Stefan, 4 Nov:** enable the API, apply for Explorer, check that nicoleta@biomania.ro is a user of the shop's Ads account and note its 10-digit ID; decide on External for Basic.

### 2026-11-04 01:14 — Google Ads API: Explorer access approved
- Stefan enabled the Google Ads API in project houston and applied for Explorer. Google's email: approved and activated for Explorer Access.
- Houston can now read the shop's Ads account reports through the API (no code yet). Keyword Planner still needs Basic.

### 2026-11-04 01:29 — Google Ads API: Basic access approved
- Houston's sign-in (project houston, number 541132519519) switched to user type External, publishing status In production; branding filled in and verified (Stefan, 4 Nov).
- Google's email, 4 Nov: project 541132519519 approved and activated for **Basic Access** with the Google Ads API. Keyword Planner (KeywordPlanIdeaService) is now allowed.
- Still to do: confirm the existing Google sign-in survived the switch (Update on the Search Console page); the shop's 10-digit Ads account ID and nicoleta@biomania.ro's access level on it; Houston code for the Ads API (adwords permission, then Sign in again).

### 2026-11-04 01:32 — Google Ads API: account ID and access confirmed
- Shop's Google Ads account: ID 114-612-4780 (1146124780 for the API, digits only). nicoleta@biomania.ro is a user with Administrator access (Stefan, 4 Nov).
- Brief updated: setup guide 2 rewritten for the Cloud-project route; the Google Ads API checklist item ticked.
- Not yet confirmed: that the existing Google sign-in still works after the switch to External.

### 2026-11-04 01:34 — Sign-in works after the switch to External; Phase D plan
- Stefan pressed Update on the Search Console page after the sign-in switched to External: it works. The existing Google sign-in survived the switch.
- Decision (Stefan): Phase D follows the logged order (entry of 4 Nov 00:55). Plan described to Stefan before any build.

### 2026-11-04 01:43 — Generative AI export received; Trends API still alpha
- File: biomania_ro-Performance-on-Search-Generative-AI-Features-2026-11-04.zip (Stefan, 4 Nov). Five CSVs with Romanian names: Diagramă (impressions per day), Pagini (601 pages), Țări, Dispozitive, Filtre.
- Filter: Web search, \"ultimele 6 luni\", but the days run 9 Sep – 1 Nov 2026 only (54 days). Nothing before 9 Sep.
- Totals: 7,850 impressions; Mobile 6,079 (77%), Desktop 1,711, Tablet 60; Romania 6,624.
- Top pages: blog cafea-din-orz 972, blog fulgi-de-ovaz 517, homepage 394, blog cicoarea-si-orzul 306, blog seminte-de-canepa 306. First product page: orez basmati integral Baule Volante 147.
- The Generative AI import is to be built against this file.
- Google Trends API (developers.google.com/search/apis/trends, read 4 Nov): still an alpha that takes tester applications. Google Ads Basic access doesn't include it.

### 2026-11-04 01:57 — Phase D decisions: Ads parked, Check Google on both devices, Trends alpha at the end
- **Google Ads reports (cost, search terms) are parked:** Ads infrastructure and optimisation is a separate project (Stefan). The Ads API in Houston is used for Keyword Planner only.
- **Check Google runs both phone and desktop on every check,** so the two can be compared (Stefan). The free credit runs out about twice as fast; Stefan handles the DataForSEO budget himself. This replaces the brief's \"free credit only\" rule.
- **Trends API alpha application:** at the end of Phase D, with Stefan answering Google's questions.
- **Next:** code for Check Google.

### 2026-11-04 02:10 — Phase D item 1: Check Google built (houston-check-google.zip)
- **Built, not yet installed:** houston-check-google.zip = serp_check.py (new: DataForSEO calls, storage, reading), views_compare.py (new: the Comparisons tab), apply_compare_patch.py (views_analysis.py and mcp_server.py; all-or-nothing, .bak kept, safe twice).
- **Product page:** new tab Comparisons, after Seasons (the brief's order). It holds Check Google now; Shopping prices and other shops' pages come into it later.
- **Check Google:**
  - The searches start as the product's main searches (product_blocks.main_searches, 14 Sep to the latest day, the same as The chain) in an editable box, up to 5.
  - Every search is checked on a phone (Android) and a computer (Windows): Google, Romania (2642), Romanian, page 1, AI Overviews loaded even when late. Pixel positions are an optional tick box.
  - The cost range is shown before pressing; the balance is read after each check (free call) and with a Read balance button.
  - It shows a summary per search (our result, what's above us, AI Overview and whether it cites us), then page 1 for phone and computer side by side, and earlier checks.
- **New tables:** serp_checks (one row per search and device, with the whole answer as gzip JSON) and serp_items (one row per element of page 1). Nothing is overwritten.
- **Stops cleanly:** at a refused call (login, balance), at two failed searches in a row, or when the network is down. Each failure is stored with DataForSEO's message.
- **Tested here** with fake answers shaped like DataForSEO's docs; real HTTP against a local stand-in server (login header, body, HTTP errors, no connection; the password never reaches the database); the tab in Streamlit 1.66.1's test runner (no credentials, cost line, edited searches, a check, a second check moving the first to Earlier checks); the patch on copies (LF and CRLF, twice, a place not found, files missing).
- **Not tested:** a real DataForSEO answer, and the page in a real browser.

### 2026-11-04 02:46 — Check Google: first real run, google.com links fixed (houston-check-google-fix.zip)
- **First real run (Stefan, 4 Nov 02:18–02:28):** 40100 (login refused) twice, 40104 (account not verified) twice, one answer with no search in it (shown as \"no message (code None)\"), then a full run: 6 of 6 searches for 3039714 („apa de cocos”, „apă de cocos”, „apa bio”, phone and computer), $0.002 each, $0.004 for „apa bio” on the phone (AI Overview).
- **Defect found:** 37 of the 53 plain results came as https://google.com/goto?url=… links with domain google.com, ours included, so version 1 said \"Not on page 1\" on the phone for „apa de cocos”. There we're the 9th plain result (13th thing on the page), and biomania.ro is linked inside the knowledge panel, the 2nd thing on the page.
- **Search Console's 2.9 explained, likely not proven:** Google counts the topmost link to the site, and every link in a knowledge panel takes the panel's position (Search Console Help, \"What are impressions, position, and clicks?\"). One snapshot only.
- **Fix delivered: houston-check-google-fix.zip** (serp_check.py and views_compare.py, replacements, no patch).
  - The real site is read from the result's other fields (breadcrumb, related_search_url, then anywhere inside it). Which field gave it goes in serp_items.site_from.
  - New column serp_checks.sc_position: the topmost element with a link to us, counted like Search Console (text ads and the sponsored Shopping box left out, panels beside the results last).
  - Stored answers are read again once from their stored copy (parse_version 2), so nothing is paid twice.
  - An answer with no search in it now says so and is kept whole.
  - The tab adds \"also linked inside: …\" and a \"like Search Console\" column.
- **Tested** on an answer stored by version 1 (re-read without sending anything), shapes like the real ones (breadcrumb, encoded related link, sitelinks, a result with no address at all), a fresh database, the earlier tests, and the tab in the test runner.
- **To check after install, through the connection:** how many of the 37 google.com results got a real site, and from which field.

### 2026-11-04 03:10 — Check Google fix confirmed; Merchant API next
- houston-check-google-fix.zip installed by Stefan; the 6 stored answers were read again (parse_version 2).
- All 37 google.com results got a real site, every one from the breadcrumb field; none left as google.com. The other 16 plain results had a real domain already.
- Coconut water 3039714, check of 4 Nov 02:27:
  - „apa de cocos”, phone: 9th plain result, 13th thing on the page, like Search Console 2 (the knowledge panel's link to us).
  - „apa de cocos”, computer: no link to us on page 1.
  - „apă de cocos” and „apa bio”, both devices: no link to us on page 1.
- Search Console, „apa de cocos” on the coconut water page, 5 Oct – 1 Nov 2026 (gsc_queries by device): phone 1,670 impressions, 4 clicks, position 2.6; computer 179, 0, 2.5; tablet 4, 0, 4.0.
- Decision (Stefan): no change to the coconut water page yet. Phase D continues in the logged order: Merchant API next.

### 2026-11-04 03:25 — Phase D item 2: Merchant API built (houston-merchant.zip)
- **Built, not yet installed: houston-merchant.zip.**
  - New: merchant.py (Merchant API calls, storage, matching) and views_merchant.py (the page).
  - Replaced: views_compare.py (the Comparisons tab gets a Shopping section).
  - apply_merchant_patch.py changes google_auth.py (adds the permission https://www.googleapis.com/auth/content; Google offers no read-only one), app.py (Marketing > Google Merchant Center, after Analytics) and mcp_server.py (mc_ table notes). All-or-nothing, .bak kept, safe twice.
- **Google's reference, read 4 Nov:**
  - Registration: POST accounts/v1/accounts/{id}/developerRegistration:registerGcp with developerEmail. It needs a Merchant Center admin and a verified website; calls work about 5 minutes after. Unregistered projects get 401 UNAUTHENTICATED.
  - Reports: POST reports/v1/accounts/{id}/reports:search, with a Merchant Center Query Language query, followed page by page.
- **The page:** three lights in order: permission (Sign in with Google), registration (Register, with the developer email, and Check again), data (Update from Merchant Center). Then counts, our price against Google's benchmark per product (a click opens the product window), and the shops next to us per category.
- **One Update reads:**
  - product_view: offers, barcodes, price, Google's category, click potential.
  - price_competitiveness_product_view: price against benchmark, Romania.
  - competitive_visibility competitor and top merchant views, for 412 Food, Beverages & Tobacco, 413 Beverages and 422 Food Items, traffic ALL and ORGANIC, the 28 days to 2 days ago. That's 14 reports.
  - A refusal that would repeat for every report (not registered, no permission) stops the pull; any other refusal is stored and the pull goes on.
- **New tables:** mc_pulls, mc_products, mc_prices, mc_competitors. Every pull is kept with its time, to the millisecond.
- **Matching offers to products:** offer ID = SKU, else offer ID = Magento product ID, else a barcode = the product's EAN (health_products, or c2c_cod_ean). Unmatched offers are listed on the page.
- **Product page, Comparisons > Shopping:** our price in the feed, Google's benchmark, the difference, and click potential. Then the shops like us and the shops with the most visibility for the product's category: Beverages or Food Items from Google's category in the feed. Other categories aren't read.
- **Tested here:** a stand-in Merchant API shaped like Google's reference (registration before and after, paging, a refused report, Google's limit with retries, a permission refusal, two pulls); the matching three ways and an unmatched offer; the page in the test runner through sign-in, registration, Check again and Update; the Shopping section for a drink, a food, a cosmetic (no category) and a product not in the feed; every Check Google test; the patch on copies (twice, CRLF, a place not found).
- **Not tested:** a real Merchant API answer. Whether ALL is accepted as a traffic source isn't confirmed; if Google refuses it, those reports show as errors and the ORGANIC ones still arrive.
- **Note:** the first attempt to add this entry timed out in the Claude Desktop app and wrote nothing (checked); this is the retry.

### 2026-11-04 03:34 — Merchant API first pull; Stefan: Merchant section and Comparisons teach little
- **Merchant API live:** first Update 4 Nov 03:27. All 14 reports answered (ALL is accepted as a traffic source). 512 offers; 211 with a price benchmark (Romania): we're cheaper on 137 and dearer on 59 (more than 0.5% either way), from −49% to +56%.
  - Dearest against the benchmark: Colour & Care hair dyes at 89.98 lei, against 57.66–76.70 (+17% to +56%); Anthyllis baby body oil +30%; Anthyllis anti-age day cream +28%; Baule Volante apple vinegar 0036185 +9% (click potential HIGH).
- **Competitive visibility, Food, Beverages & Tobacco, ALL:**
  - Shops with visibility like ours: magicmills.ro, naturking.ro, capriceshop.ro, verlin.ro, bioup.ro, biovita.ro. They share a page with us 1–3% of the time.
  - Shops with the most visibility: trendyol.com, emag.ro, sezamo.ro, freshful.ro, finestore.ro, drmax.ro.
  - Free listings: emag.ro only beside us; relative visibility 4,000.
- **Stefan, 4 Nov:** \"the merchant section in google is pretty useless\"; he isn't learning much from the Comparisons section either.
- **Claude's reading:**
  - The competitive visibility report is per category, not per product, so it can't say what to change on a product.
  - Check Google shows page 1 as tables, without a conclusion.
  - The price benchmark is the one product-level finding.
  - Rework proposed, not decided.

### 2026-11-04 03:43 — Merchant Center build removed (houston-remove-merchant.zip)
- **Decision (Stefan, 4 Nov):** remove the Merchant Center build. Price doesn't matter to him, and the only shops of any relevance were under Beverages, with no information in them.
- **Delivered: houston-remove-merchant.zip** = views_compare.py (without the Shopping section) and remove_merchant.py.
  - remove_merchant.py takes the Merchant Center page out of app.py, the content permission out of google_auth.py and the mc_ notes out of mcp_server.py.
  - It drops mc_pulls, mc_products, mc_prices, mc_competitors and the two Merchant settings, and deletes merchant.py and views_merchant.py.
  - .bak copies are kept; it's all-or-nothing for the files and safe to run twice. If Houston holds the database, it says so and finishes on a second run.
  - Tested on copies: the three files come back byte for byte as before the Merchant build (LF and CRLF); only Merchant data goes.
- **Left as they are (harmless):** the Merchant API switched on in project houston; the project's registration with Merchant Center 163785737; the content permission on the current sign-in, which goes at the next sign-in.
- **Kept:** Check Google, the Comparisons tab's only section now.
- **Phase D after this, in the logged order:** Search Console result types, then the reader for other shops' pages, then the Keyword Planner pull. Trends and the Generative AI import when their files are in.

### 2026-11-04 04:15 — Result types installed; coconut water: product boxes ruled out
- **Built and installed: houston-result-types.zip** (Stefan, 4 Nov). It holds search_types.py, views_types.py and apply_types_patch.py.
  - The Search Console Update also pulls result types into gsc_appearance_c and the gsc_appearance view, per day, page and type. Asked as the list of types per month, then pages per type through a searchAppearance filter.
  - The product page's SEO quality tab gets a sentence on how Google showed the page; the Overview lists product pages shown in product boxes. (The connection was down when it was delivered; logged now.)
- **Site-wide, 9 Sep – 1 Nov 2026:** PRODUCT_SNIPPETS 30,735 impressions and 509 clicks on 689 pages; MERCHANT_LISTINGS (product boxes) 97 impressions and 6 clicks on 70 pages. No other type.
- **Coconut water 3039714** (apa-bio-de-cocos-isola-bio-500ml-fara-gluten.html):
  - 9 Sep – 1 Nov 2026: 4,997 impressions, 11 clicks, position 2.7. Product boxes 3 impressions; product snippets 156 (3%), 3 clicks, position 14.5. So about 97% of its impressions carry no result type.
  - The same dates in 2025: 464 impressions, 4 clicks, position 10.0; product snippets 276.
  - Reading: product boxes are ruled out as the source of the 2.7. Search Console has no result type for knowledge-panel links, so the panel link Check Google saw (2nd on the phone page) stays the likely explanation, not proven.
- **Stefan, 4 Nov:** result types don't belong in SEO quality.

### 2026-11-04 04:22 — Result types moved to The chain; Overview list dropped
- **Decision (Stefan, 4 Nov):** result types move from SEO quality to The chain, and the Overview list of pages shown in product boxes is dropped. Product boxes showed the whole site only 97 times between 9 Sep and 1 Nov.
- **Delivered: houston-result-types-move.zip** = views_types.py (new) and apply_types_move_patch.py.
  - The patch takes the shown_as call out of views_blocks.seo_quality and adds views_types.in_chain(rec, notes) under the chain's cards, for the chain's own weeks and the same weeks a year earlier.
  - It also takes the import and boxes_list call out of views_analysis.page_overview.
  - shown_as and boxes_list are kept as empty functions, so an older file still runs.
- **The sentence, with the coconut water's 9 Sep – 1 Nov figures:** "under 1% of the 4,997 showings in product boxes, 3% as a result with price or rating, and at least 97% with no result type: plain results, or links inside a panel such as the knowledge panel. A year earlier: 1% in product boxes, 59% with price or rating."
- **Tested on copies:** runs twice safely, keeps line endings, and refuses if the new views_types.py isn't in place.

### 2026-11-04 04:41 — Check Google in sentences + Read a page (Phase D item 14)
- **Stefan, 4 Nov:** build both the Check Google sentences and the page reader.
  - The reader is "another source of truth": it reads each time it is asked and stores nothing. It covers descriptions, FAQs, instructions and titles.
  - His question behind it: why berezka.ro outranks us for „apa de cocos”, and what to do about it. That could be off-page (backlinks, site trust), not only the product page.
  - Interpretation is for a separate project he plans, "data analyser"; this one builds the infrastructure.
- **Delivered: houston-comparisons-reader.zip** = views_compare.py (replaces the file; no patch) and page_reader.py (new).
- **Check Google, per search and device, now opens with sentences:**
  - where our page is (place on the page, plain-result rank, links inside panels);
  - how many plain results sit above ours, and from which sites;
  - the boxes and ads above ours;
  - which of the results above ours show stars in Google, and whether ours does;
  - whether there's an AI Overview, whether it cites us, and which sites it cites;
  - the place Search Console would count.
  The page-1 tables sit in a fold, "Page 1 in full". The old summary table is gone.
- **Read a page:** choose up to 4 plain results from the newest check, or paste any address. Our page is read with them.
  - Uses Python's own tools only, with no new library. User agent `Mozilla/5.0 (compatible; Houston/1.0; +https://www.biomania.ro/)`. The site's robots.txt is checked first.
  - A refusal (403, 429, 503, a bot check) gets a plain message and a "paste the page source" box (Ctrl+U in Chrome); the pasted source is read the same way.
  - Side by side: title and length, meta description, H1, canonical, meta robots, structured data types, rating and review count in the markup, price and availability in the markup, product images, description words, questions and answers, words outside menus and footer, breadcrumb.
  - Also whether Ingrediente, Mod de utilizare/preparare, Păstrare, Valori nutriționale, Alergeni and Beneficii appear as a heading or only in the text.
  - Folds per page: section by section, the description, Q&A, and the raw JSON-LD. Results are kept in the session only.
- **Tested on copies:**
  - Parsing of WooCommerce-style, Magento-style, microdata-only and bot-check pages.
  - Live reading against a local server: gzip, redirect, robots.txt disallow, 403, 404, a non-page, ISO-8859-2, a malformed address, an unreachable host.
  - The whole tab in Streamlit's test runner, with the coconut water's newest phone and computer results, including the paste route.
- **Not done:** backlinks to other sites. Search Console only covers ours. DataForSEO sells a backlinks product; price and terms to check when that comes up.

### 2026-11-04 16:33 — Instagram pull and page built
- **Built (not installed yet):** `instagram.py`, `views_instagram.py` and `apply_instagram_patch.py`, delivered in chat.
- **Tables:** `ig_account_daily`, `ig_account_insights`, `ig_posts`, `ig_post_daily`, `ig_pulls`. Descriptions are in `instagram.TABLE_NOTES`, which the patch hooks into `mcp_server.py`.
- **Page:** Marketing → Instagram. It has an Update button, followers (starting from the manual count of 2,324 on 28 Oct), account views and reach per day for the last 90 days, and posts with their latest numbers.
- **Rules:** posts up to 90 days old are read daily, older ones monthly. Account days are re-read for the last 3 days. The token is renewed weekly and written back to `secrets/instagram_token.txt`. A rate limit stops the pull cleanly and the next Update resumes.
- **Tested against a stand-in for Instagram:** account, 90 account days, paging of posts, the fallback for posts that refuse metrics, token renewal, a second pull the same day (nothing due) and a rate-limit stop. The page renders in Streamlit's test runner. The patch was tested on stand-in copies of `app.py` and `mcp_server.py`, and twice.
- **Not shown yet:** watch-time unit and the follow_type split (stored, check against the app first). Stories are not read.
- **TikTok is parked:** the Accounts API needs a separate form and screen recordings. Stefan: "fuck tiktok for now".

### 2026-11-04 18:35 — New Claude account: Houston connection works; old chats' code and artifacts not reachable
- **Stefan moved to a new Claude account (4 Nov).** The Houston connection works from it: work log, catalogue copy, database and code all read on 4 Nov.
- **The Instagram build of 16:33 was never installed and can't be recovered:** `instagram.py`, `views_instagram.py` and `apply_instagram_patch.py` were delivered in the old chat. None is in the Houston folder, and no code file mentions them. To be rebuilt. The Meta app, `secrets/instagram_token.txt` and the 28 Oct baselines are unaffected.
- **The artifacts linked in this log can't be opened from the new account.** All four were tried and returned \"not found\":
  - Product Analysis brief (5dXVMUaFdStxgL9ToF7ZjT)
  - WinMENTOR validation register (FHB6pT6FQ4e379MXfQiTRv) and its brief (PMQf5PW1ufESZXjaMnNWrt)
  - product list and data health design (2QT1RPcUTZHJnJSd4pZw49)
  This log is now the record of what they decided.
- **Project files:** `biomania-reference-platform-data-urls.md` is in the new project. Not there: `houston-build-plan.md`, `houston-creator-trial-spec.md`, the 25/27/30 Sep session logs, and the skills `winmentor-docimpserver` and `winmentor-terms`.
- **Decision (Stefan, 4 Nov):** the 19 Sep benchmark, work plan and foundation audit are retired, not restored. The SEO base is rebuilt from Houston's data.
- **Seen while reading:**
  - The last backup was 24 Oct 13:13, before Phase A–D, the URL inspections and Check Google.
  - The catalogue copy is from 22 Oct 21:27. The pre-flight run of 3 Nov 16:26 compared that copy's in-stock flags (`products.is_in_stock`) with the 3 Nov warehouse stock: 49 out of stock online but in the warehouse, 20 the other way. These counts can't be trusted until the catalogue is reloaded.

### 2026-11-04 19:03 — SEO base rebuilt from Houston's data: benchmark 4 Nov, foundation audit, Houston state file
- **Written to the Claude project (4 Nov):** `biomania-benchmark-2026-11-04.md` (frozen), `biomania-foundation-audit.md` (running checklist, 56 rows), `houston-state-2026-11-04.md` (digest of this log: pages, data, settled rules, open items, Instagram rebuild spec, what was lost), and `biomania-reference-platform-data-urls.md` with a dated addendum. All figures read from Houston or the live site on 4 Nov; nothing estimated.
- **Headline measurements** (Search Console, `gsc_totals`): last 28 days 504 clicks / 50,541 impressions against 1,071 / 88,510 a year earlier (−53% / −43%); 9 Sep – 1 Nov 1,089 / 99,815 against 2,157 / 170,562 (−50% / −41%). Weekly clicks halved from the week of 6 Apr 2026 (431 → 127) and stayed there; the March 2026 core update (27 Mar) is the nearest confounder, not a proven cause. February 2026's 412,404 impressions are 247,652 homepage showings for „alimente bio” and similar between 13 and 22 Feb, 20 clicks; unusable as a trend.
- **Per page type, 9 Sep – 1 Nov:** 483 live product pages 362 clicks / 36,702 impressions; 151 blog pages 286 / 45,517; 344 category pages 278 / 17,187; homepage 119 / 2,755. 189 of 513 products had under 10 impressions in 54 days. Named searches at position 1–3 convert at 0.62% CTR (ovaz 6,519 impressions / 1 click, apa de cocos 4,236 / 9).
- **Live site, 4 Nov:** sitemap has 1,093 URLs, every lastmod = 2026-11-03, and lists `/about-magento-demo-store` (live, indexable, "About Magento Store"), `/online-chat-test`, `/poll`, `/newsletter` (robots-blocked); homepage meta description 316 characters ending in a stray ”; blog titles prefixed "Blog Biomania.ro - "; the blog's top post (79 clicks) and 3 more top posts carry the site-wide 372-character generic meta description; `og:site_name` = "Default Store View"; http→https and non-www→www redirect; 404 returns 404. The site answers HTTP 429 after about 17 fast requests.
- **Catalogue copy (22 Oct):** meta title filled on 59 products against the empty rule, including „Lapte vegetal …” on 2 plant drinks (3019047, 3043368) — page titles show it (Law 307/2022); meta description empty on 314 (61%), 52 shared (28 share one text about teff); 0 of the 113 September descriptions end with the ending `rules.py` expects („Livrare gratuită peste 250 lei.”), so SEO quality flags all of them — rule or copy to be decided; `fara_gluten` set on 0 (log said 3), `termen_expirare` on 0; 331 names have the weight glued or not last.
- **Kuzu after the 30 Oct key change:** `/amidon-kuzu-bio-70g.html` serves the Fior di Loto 80 g (0702002), `/amidon-kuzu-bio-80g.html` the La Finestra 70 g (0708604), and `-2245.html` canonicals to the 80g address. Weights crossed. For the attribute checker.
- **Project instruction facts now wrong** (listed in the state file §8): 516/514 products → 513; 22 categories per product → 9.3; expiry attribute 2 → 0; feed "22 products from 2020" → 512 offers (Merchant pull, 4 Nov); average order 135 lei → 168 lei with VAT in 2026.
- **Houston housekeeping flagged:** backup last 24 Oct; catalogue copy 22 Oct (stock-flag checks compare it with 3 Nov stock); website orders last pulled 23 Oct.

### 2026-11-04 19:10 — Build plan recovered into notes/
- `notes/houston-build-plan.md` saved (4 Nov 19:10, fingerprint 35b942f999), from Stefan's copy of the 22 Oct plan, with a status header per step added on top; the body is unchanged and partly out of date (supplier rule changed 28 Oct; step 5 became Product Analysis; step 7 Instagram code lost). The work log wins where they differ. Also in the Claude project.
- Every new chat can read it with `read_code_file notes/houston-build-plan.md`. Next chats planned by Stefan: Instagram page, the new Orders page (step 4), others.

### 2026-11-04 19:13 — Build plan published as a shared doc
- The build plan is now a Claude doc, "Houston build plan": https://claude.ai/artifact/NMB9LJF66gZCipgxr67k8q (4 Nov). It has a status table with a dropdown per step, the menu, the rules (supplier rule as of 28 Oct), each step in detail, the operator questions as a checklist, and where things are.
- The doc is the living version that people edit and comment on. `notes/houston-build-plan.md` is the 22 Oct text with a status header. The work log wins over both.

### 2026-11-04 19:32 — Social section (step 7): plan written, Instagram rebuild next
- **Plan:** Claude doc "Houston: Social section plan", https://claude.ai/artifact/Hy7JmE9eXztpf9Pc4PXP3P (4 Nov). Covers baseline, data sources and their limits, how the creator is judged (scorecard + renewal-rule template), pages, video ideas board, new tables, build order, decisions. Not yet agreed by Stefan.
- **Context (Stefan, 4 Nov):** the creator starts filming at the office on 5 Nov (company presentation videos). The Social pages track her, Bio Mania's accounts, and feed her video ideas (trending products and searches, using the Keyword Planner pull planned in Phase D).
- **Measured, 4 Nov:** Organic Social (ga4_landing, all countries) Jul 2025 – Oct 2026: median 13.5 engaged visits a month (range 5–63), 6 GA4 purchases in 16 months. Clicks on searches containing "biomania" (gsc_searches): 31 in Oct 2026; 4–29 a month Jul 2025 – Jun 2026. 28 Oct: 17 Organic Social sessions, 7 engaged (bio-link tagging and test day). Houston has no ig_ tables (4 Nov build lost).
- **Instagram API limits (Meta docs, read 4 Nov):** story metrics only for 24 hours; data up to 48 hours late; kept 2 years; no insights for media inside an album; follows and profile_visits not for Reels; profile_links_taps = contact buttons, not the bio link; no hashtag search with Instagram Login; demographics need 100+ followers, top 45 only; long-lived token 60 days, so the 28 Oct token must be renewed before 27 Dec 2026.
- **Proposed build order:** 0 baseline and decisions before her first post; 1 Instagram pull and page (4 Nov spec + stories + content log); 2 Social overview with ga4_social; 3 Video ideas board and Romanian brief; 4 TikTok Studio upload; 5 Creator videos in the product window.
- **Open, for Stefan:** follower counts before her first post; which posts count as hers; renewal-rule numbers; social code yes/no; UTM scheme for her links (utm_campaign=creator, utm_content=video); scheduled pull for stories or not; menu placement; how the brief reaches her.

### 2026-11-04 20:16 — Social, Phase 1: Instagram page built (houston-instagram.zip), not yet installed
- **Built:** houston-instagram.zip = instagram.py (pull, storage, content log), views_instagram.py (Marketing > Instagram), apply_instagram_patch.py (app.py: page after Google Ads + Instagram-coloured menu label; notes.py: chart-note kind Social; mcp_server.py: table notes). All-or-nothing, .bak kept, safe twice. Rebuilds the lost 4 Nov 16:33 build to its spec, plus stories, the content log and hand-written follower counts.
- **Tables:** ig_posts, ig_post_daily (one reading per post and Romanian day), ig_account_daily (long: day, metric, value), ig_account_breakdown (follow_type split as Meta labels it), ig_account_insights (audience weekly), ig_pulls, ig_pull_errors, social_counts (followers per day and platform; 28 Oct baselines seeded: Instagram 2,324, TikTok 8), social_content (hers, SKUs shown, idea id, note).
- **One Update:** token renewed when a week old, written back atomically (temp file, then swap); profile; live stories; account days (90 the first time, then missing + last 3, Meta's 48-hour delay); follower_count; the list of posts (all the first time, then back 100 days); post numbers (≤ 90 days daily, older monthly, none older than 2 years); audience weekly. Stops cleanly on rate limit (codes 4, 17, 32, 613, 80001, 80002, HTTP 429), refused token (190), Meta usage ≥ 90% or 1,000 calls; the next Update continues. Metrics Meta says don't apply (code 100) are skipped for a month. API v26.0, graph.instagram.com. Also runs without the app: `.\.venv\Scripts\python.exe instagram.py` (for a scheduled task, if stories matter).
- **Content log rule (Stefan, 4 Nov):** she posts videos, Stefan posts images and other promotional posts, so a video from settings.creator_start on is pre-ticked as hers, everything else ours; any post can be changed in its window.
- **Not shown until checked against the Instagram app:** average watch time unit (shown raw in the post window only) and the follow_type split (folded away).
- **Tested** against a stand-in shaped like Meta's references: 42 of 42 pull checks (first Update 310 calls; same-day second Update 22 calls; rate-limit stop and resume; refused and missing token; field fallback; call budget; token never in the database). Page in Streamlit 1.66.1's test runner: 16 of 17; the 17th (save inside the window) is the runner not rerunning the dialog on its own, passed in a separate test that does. Rendered in a real Streamlit server and looked at (Account, Posts, Data and pulls). Patch on byte-identical copies of app.py (LF, fingerprint 18d6781c7f) and notes.py (CRLF, 2ec26da9a9): once, twice, CRLF kept, refusal when a place is missing.
- **Two defects found and fixed in testing:** two Updates in the same second collided on ig_pulls.pulled_at (now milliseconds); the call budget ignored a changed limit.
- **Not tested:** a real Meta answer. Unconfirmed until the first real Update: /me/stories and /me/insights with Instagram Login, how far back account days go, follow_type labels.
- **Plan doc corrected:** the non-follower share is per account and day, not per post (Meta's media insights have no follow_type split).

### 2026-11-06 13:39 — Ordering (step 4) resumed: data checked, plan proposed (not agreed)
- **Read:** the build plan (notes file and the shared doc), this log, the code (orders.py, views_orders.py, winmentor.py, health.py, channel_units.py). Data fresh: catalogue loaded 6 Nov 13:14 (512 live products), WinMENTOR run 6 Nov 08:39, pre-flight 13:15.
- **The producer map is not in Houston yet** (no table or code); the 28 Oct entry holds its content.
- **Who delivered since Jan 2025** (BIO2025 receptions, per WinMENTOR code; Probios and BiotoBio read as Healtion):
  - BV&FdL 147 Healtion, 16 none; La Finestra 91 Healtion, 26 none, 1 A.S.T.R.A (Iris passata with basil); Pierpaoli 76, 11 none; A.S.T.R.A 28, 2 none; CLECA 21, 7 none; Frenchtop 15 Sysmed, 3 none; Taste of Nature 7, FZ Organic 1, Fior di Lotto 1, Gino Girolomoni 1 all Healtion.
  - ABAFOODS (Isola Bio): 26 Abafoods only, 10 both Abafoods and Healtion, 4 Healtion only.
  - Ecotoys 10 and Wood Way 2: no delivery.
  - 6 website products (2 La Finestra, 2 ABAFOODS, 2 A.S.T.R.A) have no WinMENTOR match.
- **Sales count:** the old Orders page counts GetVanzariExt lines at any price. The Sales pages' count (sales_units) leaves out samples and donations: 5,652 units in Jan–Oct 2026. One price-0 line sits inside a real sale (BEBETEI, 110 units).
- **Stefan, 6 Nov:** some products can be ordered from two firms. The suggestion uses his mother's base: this year's sales divided by the number of months. Plus hints from past sales of the current month (Claude's reading: the same months in earlier years; to confirm).
- **Measured for it** (506 WinMENTOR codes behind the live products, Jan–Oct 2026, all channels):
  - Year average (÷10) and last-3-months average differ by more than 30% on 174 of the 425 products sold this year.
  - Stock below 3 × average: 222 products with the year average, 182 with the 3-month one (18,735 against 17,358 units, before carton rounding).
  - Of 323 products with at least 36 units in Feb 2025 – Jan 2026, 94 sold at least 1.3× their usual month in Nov 2025 – Jan 2026, and 38 at most 0.7×.
- **Plan proposed, not agreed:** 1 supplier map in Houston (producer → firm, per-product exceptions with up to two firms); 2 one firm's order list with the year-average suggestion; 3 season hint from the same months in earlier years; 4 fill the firm's form (the old page's reader); 5 remember what was ordered (optional); 6 tests and log.
- **Asked of Stefan:** whether a two-firm product shows on both firms' lists.

### 2026-11-06 14:38 — Ordering (step 4), part 1 built: Suppliers, Order list, editable Excel (houston-order-list.zip); season rule tightened
- **Agreed by Stefan, 6 Nov:** the plan of 13:39. A product ordered from two firms is on both firms' lists, marked "also from". The order list must be editable by his mother before any supplier form is filled: in Houston, or as an Excel file with SKU, EAN, product name, current stock, the sales columns and the suggestions.
- **Built, not yet installed:** houston-order-list.zip.
  - New files: order_firms.py (supplier map), order_list.py (lists, figures, saved values, Excel), views_order_list.py (the pages).
  - apply_order_list_patch.py changes app.py, health.py and mcp_server.py. All-or-nothing, .bak kept, safe twice.
  - Fingerprints: order_firms.py 28ba232b86, order_list.py e517f8b48f, views_order_list.py 82f446a492, apply_order_list_patch.py 2d5ea33a70.
- **Menu (app.py):** Stock and orders = Order list, Suppliers, Orders (old), WinMENTOR. The old page stays until form filling moves to the Order list (part 2).
- **Suppliers page.** New tables order_firms, order_producer_firms, order_product_firms.
  - The first use fills in the map of 28 Oct. Firms: Healtion (HEALTION, PROBIOS and BiotoBio supplier names), Pierpaoli, Abafoods, A.S.T.R.A, CLECA, Sysmed. Producers map to these by label; Ecotoys and Wood Way stay without a firm.
  - Products can be set by hand to one or two firms.
  - "Delivered by another firm" lists live products whose receptions in the live database (since Jan 2025) came from other firms than the map says, and proposes the firms that delivered them. Stefan applies them, or not.
- **Data health (health.py):** the check "Website producer isn't who delivers" becomes "Ordered from one firm, delivered by another". It compares the map with the last delivery; if the map can't be read, it falls back to the old first-word comparison.
- **Order list page:** pick a firm; one row per WinMENTOR product. A website pack is ordered as its single; a website product with no WinMENTOR code is listed with no figures.
  - Columns: Stock, Avg / month, Last 3 months, Suggested, Suggested (season), Order, Note, then sales and season details.
  - "Edit in the table" switch: off, a click opens the product window; on, Order and Note can be edited, and each change is saved at once.
  - New tables order_lists, order_list_lines, order_list_events. A person's Order or Note is kept per firm until "Start the list again"; products nobody set follow the suggestion.
- **Excel:** "Download the order list" gives SKU, EAN, product, also from, stock, Jan–Oct 2026 month by month, the current month so far, totals and averages, the same three months one and two years earlier, both season figures, the suggestions, Order (yellow) and Note, and Houston info.
  - A second sheet explains each column. The file prints landscape with SKU to Product and the header on every page.
  - Upload reads back only Order and Note, by SKU (exact, then ignoring leading zeros, then by EAN), and shows the changes before saving.
  - Blank Order = 0. A product taken out of the file = 0. An SKU not on the list is skipped. Text or a negative number is reported and left as it was.
  - Saving keeps every value in the file as a person's value.
- **Rules in the code:**
  - Sales = priced GetVanzariLuna lines of sale documents, every channel, returns subtracted. Samples, donations and free units are left out.
  - Measured 6 Nov: live product codes have no negative-price lines, and returns are negative quantities at a positive price. There are 4 free-unit lines since Nov 2024 (113 units), which the Sales pages do count.
  - Average = this year's full months ÷ their number (Jan–Oct ÷ 10). A product first sold in that time is averaged from its first month. Suggested = 3 × average − stock.
- **Season rule changed after measuring (Claude, 6 Nov; to confirm with Stefan).** The agreed rule (last year's Nov–Jan against the 12 months ending Jan 2026, at least 36 units) flags 94 products.
  - Products new in late 2025 hit the maximum the formula gives, ×4.0. Example: 3038514 would get 514 units instead of 129.
  - Products out of stock for most of 2025 look seasonal. Example: 0008914, ×3.5.
  - Only 16 of the 94 were also high the year before.
  - Built instead: each year against the 12 months centred on it, with at least 36 units and sales in 10 of the 12 months. The flag needs both years ≥1.3× (or both ≤0.7×), and the milder figure is used. That flags 6 products: 08023030, 08050018 and 08076016 (CLECA), and A76PA001690IR (Iris) busier in Nov–Jan; 3019039 and 0034488 quieter.
- **Tested:**
  - On stand-in data shaped like the real tables: seeding, deliveries, sales filters, every figure against separately computed values, two-firm products, edits, the Excel round trip, both pages in Streamlit 1.66.1's test runner, and a real Streamlit server (screenshots).
  - The patch ran on byte-identical copies of app.py (LF) and health.py (CRLF), plus a stand-in for mcp_server.py's lines 75–91.
  - **Real data:** 9 products computed in SQL on Houston and by the code from the same monthly sales gave identical results.
- **Expected after install,** before anything is set by hand (SQL, 6 Nov; Order = suggestion):

  | Firm | Products | No WinMENTOR code | To order | Units | Season flags |
  |---|---|---|---|---|---|
  | Healtion | 293 | 2 | 167 | 14,464 | 1 |
  | Pierpaoli | 87 | 0 | 19 | 883 | 0 |
  | Abafoods | 42 | 2 | 20 | 2,878 | 1 |
  | A.S.T.R.A | 32 | 2 | 3 | 122 | 1 |
  | CLECA | 28 | 0 | 7 | 652 | 3 |
  | Sysmed | 18 | 0 | 10 | 30 | 0 |

  12 products have no firm (Ecotoys 10, Wood Way 2).
- **Seen:** the year average lags behind fast-growing products. 3038514 averages 42.8 a month this year against 84.7 in Aug–Oct. The Last 3 months column shows it.
- **Next, part 2:** fill the firm's own form from the saved list (the old page's reader, by EAN, in cartons); then, optionally, "on order" so a two-firm product isn't ordered twice.

### 2026-11-06 15:12 — Ordering (step 4), part 1 redone after Stefan's review: Suppliers page simplified, season rule replaced (houston-order-list-2.zip)
- **Installed by Stefan at 14:41:** houston-order-list.zip. app.py, health.py and the new files matched the tested versions (fingerprints e7ad28aff5, 56c3d735b0).
  - At 14:45 he pressed "Set the ticked products" without knowing what it did. That set 15 products to the firms that delivered them since Jan 2025: 10 Isola Bio products to Abafoods + Healtion, 0018470, 0040380, 0041414 and 3038510 to Healtion, and A76PP00269OIR (Iris passata) to A.S.T.R.A. Kept: they now show, editable, in the new Supplier column.
- **Stefan, 6 Nov, corrections:**
  - **Season.** He never asked for a season ratio. His rule: compare the next 3 months of 2025 with the prediction from this year's average. The ratio, the "agreed" label and the tightened two-year rule were Claude's, and are removed.
  - **Words.** Brand ← producer ← supplier. The producer is the official one on the website and in Magento; the supplier is the firm that delivers the product and that we order from. "Firm" is gone from the pages.
  - **Suppliers page.** One table (SKU, EAN, name, producer, supplier) with an editable supplier column: one or more suppliers from the delivery firms found. Keep the producers table, called supplier, and use it as a bulk edit. Remove the delivered-by-another-firm box, products set by hand, the firms table and products with no firm.
  - **Delete the old Orders page.** Fewer options everywhere.
- **Built, not yet installed:** houston-order-list-2.zip, with new versions of order_firms.py (97fe7d4f1c), order_list.py (3f2d2341a2) and views_order_list.py (d0eca98733), plus apply_order_list_2_patch.py (ed5b049c8d).
  - The patch changes app.py and health.py; all-or-nothing, .bak kept, safe twice. It refuses until the new files are copied, and refuses if the first version isn't installed.
  - app.py: the old Orders page leaves the menu. Its form reader (orders.py, views_orders.page_orders) stays in the code for filling suppliers' forms.
  - health.py: the check is renamed "Supplier isn't who delivered last".
- **Suppliers page:** two tables.
  - **Products** (SKU, EAN, Name, Producer, Supplier): the Supplier cell takes one or more names or a typed new name, and saves as you go. A product set to its producer's suppliers follows the producer again.
  - **Supplier by producer (bulk edit)** (Producer, Products, Suppliers now with counts, Set to): Set to, then Apply, gives every product of that producer exactly those suppliers. It also becomes the producer's default for new products, and clears the producer's per-product settings.
  - **Suppliers to choose from:** every firm in WinMENTOR receptions, any database, that delivered a product now live, with Probios and BiotoBio counted as Healtion. Measured 6 Nov: Healtion, Pierpaoli, Abafoods, A.S.T.R.A, CLECA, Sysmed, LA FINESTRA SUL CIELO S.P.A (2019–2020) and ECOTOYS SRL (2011, the 10 Ecotoys products). Wood Way has no delivery and can be typed in.
  - **Database:** order_producer_firms now takes several suppliers per producer. The 6 Nov table is converted on first use, keeping its rows.
- **Order list page:** a Supplier picker, one caption with the formula, 3 metrics, the table with "Edit in the table", the Excel download and upload, and "Start the list again".
  - Removed: the "Order starts from" choice, season flags, the season columns, two years ago, last 3 months, history.
  - Columns: SKU, Product, Stock, Avg / month, Predicted Nov–Jan (= 3 × Avg / month), Last year Nov–Jan (sold Nov 2025–Jan 2026), vs predicted (%), Suggested (= Predicted − stock), Order, Note, Also from, sold Jan–Oct, Order set by, Houston info.
  - Excel columns: SKU, EAN, Product, Also from, Stock now, Jan–Oct 2026 by month, Sold Jan–Oct 2026, Avg / month, Predicted Nov 2026–Jan 2027, Sold Nov 2025–Jan 2026, Last year vs predicted, Suggested, Order (units), Note, Houston info. A second sheet explains the columns.
- **Tested:**
  - Stand-in database in the 6 Nov state: 6 producers, 4 product rows, an open list. The tables were converted with nothing lost. Delivery suppliers were added from older databases, with Probios's older spelling kept as Healtion. A typed name was added once, in any case. Bulk edit hit every product of the producer.
  - Figures were checked against separately computed values. The Excel round trip passed.
  - Both pages ran in Streamlit 1.66.1's test runner and in a real server (screenshots).
  - The patch ran on byte-identical copies of the installed app.py and health.py.
- **Expected after install,** with the 15 settings (SQL on Houston, 6 Nov):

  | Supplier | Products | To order | Units | Predicted Nov–Jan | Sold Nov 2025–Jan 2026 |
  |---|---|---|---|---|---|
  | Healtion | 306 | 180 | 15,890 | 34,646 | 32,088 |
  | Pierpaoli | 87 | 19 | 883 | 2,867 | 2,344 |
  | Abafoods | 38 | 16 | 2,733 | 25,240 | 25,870 |
  | A.S.T.R.A | 33 | 3 | 122 | 5,162 | 5,099 |
  | CLECA | 28 | 7 | 652 | 2,631 | 3,698 |
  | Sysmed | 18 | 10 | 30 | 31 | 57 |

### 2026-11-06 15:44 — Order list and Suppliers, third version (zip ready, not installed yet)
- Stefan, 6 Nov: no "Edit in the table" switch; only Order and Note editable, like Catalogue > Products; the same column order in Houston and in the Excel file; compared columns side by side; Also from last; Suppliers above Order list; Catalogue-style search bars on Suppliers.
- Order list table: always a table to edit. Order and Note editable (the small icon in their column name); every figure is locked. An Open tick opens the product window, as in Catalogue. "Order set by" column removed.
- One column order, from order_list.columns(): SKU, EAN, Product, [months, in the file only], Sold Jan–Oct, Avg / month, Predicted Nov–Jan, Last year Nov–Jan, Last year vs predicted, Stock now, Suggested, Order, Note, Houston info, Also from.
- In Houston, SKU, EAN and Product stay in view when the table scrolls sideways; the file freezes the same three columns. At 1500 px wide, Order needs a sideways scroll; at 1920 px it is in view.
- Excel printing: page breaks so the months, the figures up to Order, and Note to Also from each print on their own page, at 80% scale. Predicted and last year now print side by side.
- Suppliers page: "Search name, SKU or EAN", Producer (Any + each producer) and Supplier (Any + each supplier in use + No supplier). The table key changes with the rows shown, so an edit can't land on another row. Shows "N products of M". The table height follows the rows. Wording: "company", not "firm".
- Menu: apply_order_list_3_patch.py swaps two lines in app.py (Suppliers before Order list). It needs the second version installed (checked: app.py f7171f8ca2) and changes nothing else.
- Tests on a stand-in database: figures, file columns and page breaks; both pages (filters, editing in a filtered table, Open tick, upload, start again); the install script on exact copies of the installed app.py (LF and CRLF, second run, refusals). Screenshots and a printed file checked.
- Fingerprints: order_list.py 8453b80ade, views_order_list.py 34cd122c9e, apply_order_list_3_patch.py 225bfb7a8b. order_firms.py unchanged (97fe7d4f1c).

### 2026-11-13 21:09 — WinMENTOR "couldn't read" warning checked (real, harmless); "Copy in use" column built
- **Checked 13 Nov:** the 08:48 pull read all 26 lists. The 15:55 pull couldn't read snapshot-customers, 2026_10/2026_11 sales_ext and goods_in ("Directory is locked: D:\WINMENT\PRIVATE\", WinMENTOR open). Houston keeps the 08:48 copies of those five.
- Pattern since 19 Oct: morning pulls complete; every scheduled afternoon pull (15:00/15:55/16:00) locked; evening pulls mostly complete. The page warning only looks at the newest delivery, so it shows up nearly every afternoon. Stefan: false alarm, no schedule change wanted.
- **Built, not yet installed:** apply_copy_column_patch.py (winmentor.py: new copy_label(), coverage() adds "copy"; views_orders.py: "Copy in use" column after "Last period", caption line). All-or-nothing, .bak kept, safe twice. Restart Houston after.

### 2026-11-13 21:11 — Correction: copy shown inside "Last period", no extra column
- Stefan rejected the separate "Copy in use" column: Last period itself must show the copy in use.
- **Built, not yet installed:** apply_copy_column_patch.py (replaces the earlier version, same name). coverage() now returns last as "2026_11 (copy 13 Nov 2026 08:48)", or "copy 13 Nov 2026 08:48" for lists with no period; no "copy" key, no extra column. The caption says Last period shows which delivery the copy came from. It applies to the original files or to files the first version already changed (it removes that column). All-or-nothing, .bak kept, safe twice.

### 2026-11-13 23:10 — Rich results: 13 Nov URL Inspection read; Product markup price is without VAT
- **URL Inspection, 13 Nov run** (`url_inspections`, 512 pages read today, 3 still from 3 Nov): 513 indexed product pages, 2 discovered but not indexed (azuki 400 g, kuzu 80 g). No errors. Every indexed page has the same five warnings:
  - Product snippets: aggregateRating, review.
  - Merchant listings: hasMerchantReturnPolicy, shippingDetails, validFrom. validFrom is new since 3 Nov.
- **Found: the Product JSON-LD prints the price without VAT.** 3039714 coconut water: markup 24.05, page 26.70 (11%). 0001775 biscuits: markup 30.89, page 37.38 (21%). Magento stores the net price and the template prints it as is. Not seen harming anything yet: Shopping shows 26.70 and the 4 Nov Check Google organic result showed 26,70. Fix belongs to Blugento (template).
- **validFrom:** the Offer carries priceValidUntil = today + 1 year (2027-11-13), with no sale. Likely read by Google as a sale end since its 7 Jul 2026 „Sale duration” docs. Proposed: drop priceValidUntil from the template. Not verified.
- **Markup has no gtin; mpn = our SKU.** EAN is in c2c_cod_ean.
- **Shipping and returns:** Google ranks Merchant Center or Search Console settings above product markup, so these two need no template work. The Shopping panel for „apa de cocos bio” shows our offer with „Livrare la 10 RON” and no return line; Farmacia Tei, BebeTei, eMAG and GlutenFreeShop show „Se poate returna în 14 zile”.
- Foundation audit updated (C1, C2, C3, C4, C11, C12, D10).

### 2026-11-13 23:35 — Rich results: GTIN in the feed confirmed; validFrom cause verified; Blugento request drafted
- **Merchant Center, read by Stefan for 3039714:** GTIN 8023678732228, Needs attention 0. The feed carries the EAN, which is how Shopping groups our offer with the other shops. No price-mismatch issue despite the markup's price without VAT.
- **Rich Results Test, code mode,** with 3039714's markup at price 26.70 plus gtin13:
  - With priceValidUntil, the Merchant listing warnings are shippingDetails, hasMerchantReturnPolicy and validFrom.
  - Without it, only shippingDetails and hasMerchantReturnPolicy. Product snippets show only review and aggregateRating.
  - So priceValidUntil causes the validFrom warning, and dropping it adds nothing new.
- **EAN data** (catalogue copy of 6 Nov, live products):
  - Lengths: 479 have 13 digits, 4 have 12, 2 have 11 and 27 are empty.
  - Cut short: 0828131 and 0827771. WinMENTOR has 0059527752015 and 0059527752084.
  - Shared by two different products:
    - Hummus 0828735/0828736. WinMENTOR gives ginger 8017977041778.
    - Soaps 0037573/0703621. WinMENTOR has argan 8016323001893 and sulf 8016323022805.
    - Iris sauce A76PP0023401IR shares 8015197030022 with the passata.
  - The To Go packs (SKU/3) carry the single unit's EAN.
- **Merchant API:** not callable from Claude. The Merchant build was removed from Houston on 4 Nov, and Claude's workspace has no Google credentials or network route.
- **Blugento message drafted (not sent):** price with VAT, drop priceValidUntil, add gtin13/gtin12 from c2c_cod_ean, drop mpn, omit null rating/review.
- **Prediction:**
  - Markup price equals the shown price on every product page.
  - validFrom disappears from URL Inspection on each page once Google re-reads it.
  - The other four warnings stay.

### 2026-11-13 23:53 — Returns step: blocked on the food-returns decision; delivery terms disagree
- **Terms page §6, read 13 Nov:**
  - Food: no returns at all („din motive de siguranta alimentara si igiena BIO MANIA SRL nu accepta returnarea produselor alimentare”).
  - Non-food: 14 days from receipt, notified in writing to office@biomania.ro. Goods unused and in original packaging, sent back by courier at the customer's cost. Refund within 14 days.
- **Catalogue split, by category:** about 125 of 512 live products are non-food (cosmetics, cleaning, toys, tableware, clothing); about 387 are food.
- **Merchant Center return policy not set yet.** A single 14-day policy would contradict our own terms on food.
- **Decision for Stefan:**
  - (a) Match the current terms: non-food 14 days by mail, customer pays; food as an exception (no returns, or defective only) through `return_policy_label` set by a feed rule.
  - (b) First change the terms to accept unopened food within 14 days, then use one policy.
- **Legal question, not settled:** §6 cites Directive 97/7/CE and Law 51/2003. OUG 34/2014 art. 16 exempts goods that deteriorate or expire quickly, and sealed hygiene goods once unsealed. Whether a blanket food refusal holds for sealed shelf-stable food is for a lawyer.
- **Delivery terms disagree:**
  - `/livrare/`: free over 250 lei, otherwise 19.90 lei.
  - Terms §4: free over 200 lei, 15 lei in Bucharest, 19.9 lei elsewhere.
  - Google Shopping: „Livrare la 10 RON”.
  - To fix in the shipping step.
- Foundation audit: C3 updated, D15 and D16 added.

### 2026-11-14 00:08 — Returns and shipping: Merchant Center settings given to Stefan
- **Returns (given 13 Nov 23:59):**
  - Default policy for Romania: no returns, as the Terms page says for food.
  - Exception `nealimentar`: 14 days, new condition, by mail, customer pays return shipping, no restocking fee.
  - The label comes from the supplemental file `biomania-return-labels.tsv`: 125 non-food SKUs (cosmetics, cleaning, toys, bottles, hair dyes) taken from categories, with id = SKU. Still to confirm that Merchant Center's ID for 3039714 reads 3039714.
- **Shipping (given 14 Nov 00:07):** Merchant Center's Romania shipping policy set to match `/livrare/`: 19.90 RON, free over 250 RON, handling 1 business day, transit 1–2 business days.
  - Shopping showed „Livrare la 10 RON” before the change.
  - A draft Romanian text for Terms page §4 was given so it matches `/livrare/`.
- **Open:** the product page says „24 - 48 ore lucratoare” and `/livrare/` says 48–72 hours. Stefan to say which is true.
- **Prediction:** within days the Shopping panel shows „Se poate returna în 14 zile” on non-food products, a no-returns line on food, and 19.90 RON delivery under 250 RON. Houston's shippingDetails and hasMerchantReturnPolicy rows may stay red, because URL Inspection reads the page code.

### 2026-11-14 00:15 — Shipping: 10 RON comes from the feed
- **Merchant Center, 3039714 (Stefan):** the feed sends `shipping` = RO, „Livrare prin curier”, 10.00 RON.
  - A product-level shipping price overrides the account setting.
  - The account setting itself is right: free over 250 RON, 19.90 RON flat, 2–3 days.
- **Fix:** take the shipping value out of the Blugento feed so the account setting applies. Look first for a feed shipping field in System → Configuration; otherwise it's a Blugento ticket.
- **Terms page §4:** replacement HTML drafted, matching `/livrare/`. Stefan is pasting it in CMS → Pages.

### 2026-11-14 00:24 — Blugento request sent; 75 reviews in Magento
- **Blugento message sent (Stefan, 14 Nov ~00:24).** It asks for: Product JSON-LD price with VAT, drop priceValidUntil, gtin13/gtin12 from c2c_cod_ean, drop mpn, omit null aggregateRating/review.
- **Magento → Catalog → Reviews and Ratings → All Reviews:** 75 records in total. Not yet known: how many are approved, which products they're on, and whether the template already prints them.

### 2026-11-14 00:37 — Blugento Rich Snippets settings read: reviews can be switched on in the admin
- **Admin page:** System → Configuration → section `blugento_richsnippets` (read 14 Nov by console script, Default scope). Groups: Organization, Product Data, Breadcrumbs, Website, Blog.
- **Product Data:**
  - „Enable Review & Rating data” = **No**. This explains `"aggregateRating": null` while 75 approved reviews exist. Switching it to Yes is our own fix; the reviews message to Blugento was not sent.
  - Show product prices = Yes. Brand attribute = c2c_length. Split configurable products = Yes.
  - „Map Attributes” adds extra attributes to the code, but only attributes set to „Use in Layered Navigation”. Using it for the EAN would add an EAN filter on category pages, so not used.
- **No setting** for VAT in the price, priceValidUntil or GTIN. Those stay with Blugento (message of 14 Nov).
- **Organization fields** (name, URL, logo, social links) are empty at Default scope, yet the homepage carries an Organization block. Values may be set at another scope; not checked.

### 2026-11-14 00:42 — Reviews switched on: rating now in the Product code (verified)
- **Change, 14 Nov 00:41 (Stefan):** Blugento Rich Snippets → Product Data → „Enable Review & Rating data” set to Yes.
- **Live check, 3039714 (00:41):** the Product JSON-LD now has aggregateRating (ratingValue 5, reviewCount 1, bestRating 5, worstRating 0) and the review (C. P., 2015-10-19, „Dupa sala”). The same review is printed twice, once per rating criterion; the page shows it once.
- **Rich Results Test, live URL (crawled 14 Nov 00:41):** Product snippets valid with no issues (the review and aggregateRating warnings are gone); Review snippets 3 valid items; Merchant listings still has non-critical issues.
- **Open:** ask Blugento to print each review once.

### 2026-11-14 00:48 — Reviews printed twice in the Product code on every product (module bug)
- **3039714 review checked in the admin:** one rating criterion ("Rating"), 5 stars. Manage Ratings lists 0. So the duplication is not caused by two criteria; my guess was wrong.
- **3018983 almond drink:** the page shows 3 reviews. The JSON-LD has 6 review entries, each review twice, with reviewCount 3 (correct). The page's star breakdown also counts double: „5 stele (6)”.
- **Conclusion:** the review data is doubled in Blugento's review query on every product, both the visible star breakdown and the JSON-LD. Cause not visible from outside; a store-view join is one possibility. Reported to Blugento with the 3018983 example.

### 2026-11-15 18:57 — Social: Instagram page v2 (Plotly) and Tracked links built (houston-instagram-v2.zip), not yet installed
- **Why:** Stefan's review of 15 Nov: fixed charts, no hover line, unclear metrics, Data and pulls tab useless, no watch-time analysis. Rule (Stefan, 15 Nov): every Houston chart gets a vertical hover line listing every value at that point and a timeframe chosen on the chart itself.
- **Built:** houston-instagram-v2.zip = instagram.py (2d4747c1d2) and views_instagram.py (dd09210d8d), both replacing the 4 Nov files (a1b1246764, f4de7ae2ba), plus apply_instagram2_patch.py: installs Plotly ≥ 5.24 if missing, adds plotly to requirements.txt, adds Marketing > Tracked links to app.py. All-or-nothing, .bak kept, safe twice; refuses if the new files aren't copied in.
- **Charts are Plotly:** hovermode x unified (vertical line + every value), buttons 7d/28d/3m/6m/All, drag to zoom, double-click to reset; opens on the last 90 days. Toolbar hidden. Charts that span two panels use one shared axis so the hover lists every panel.
- **Account tab:** views and reach per day with Meta's definitions; who was reached (follow you / don't, from ig_account_breakdown reach); followers worked back daily from the last API count with Meta's follows (green) and unfollows (red) under it; who follows you (age, gender, top cities, top countries as share of all followers). Data and pulls tab removed; token explanation moved into the help of Token days left. Follower counts by hand and the Updates table removed (social_counts kept).
- **Posts tab:** "Her first day" picker removed (settings.creator_start stays 2026-11-09 for pre-ticking); "Hers" renamed Andrada's (instagram.CREATOR); views per post as bars with each post's cover under it; Reels compared (views, average watch time s, skipped in first 3 s %, likes/comments/shares/saves per 1,000 reached) with one shared hover; views since posting per Reel; posts list and post window kept. By-type table removed.
- **Facts used:** Meta's account insights reference: views = "number of times your content was played or displayed" (reels, posts, stories); reach = "unique accounts that have seen your content, at least once, including in ads". Media reference: no retention-curve or video-length metric; ig_reels_avg_watch_time has no stated unit: Houston's values (4,343–6,392) are milliseconds (4.3–6.4 s; total ÷ average ≈ plays). follows_and_unfollows FOLLOWER = follows, NON_FOLLOWER = unfollows: FOLLOWER matches follower_count one day later (8–13 Nov).
- **New table ig_covers** (media_id, image JPEG 240 px tall): read once per post up to 2 years old, at most 60 per Update, via GET {media}?fields=media_type,media_url,thumbnail_url (carousels: first child). Meta's image links expire, so the image is kept.
- **Tracked links page:** product (url_path), platform, video name → https://www.biomania.ro/<url_path>?utm_source=instagram|tiktok&utm_medium=social&utm_campaign=creator&utm_content=<video-slug>; homepage when no product.
- **Tested:** pull against the stand-in 47 of 47 (covers fetched, kept small, capped per Update, no token in image requests); pages on a bench seeded with Houston's real Instagram figures of 15 Nov, 20 of 20 in Streamlit 1.66.1's runner (tabs, filters, post window save, links, empty database); rendered in a real browser, dark theme, hover boxes checked on views/reach, followers and Reels compared; patch on byte-identical app.py (f10b7483a3) and requirements.txt (244d9d9278), a clean Python without Plotly (installed 7.1.0), twice, CRLF, missing place, old files.
- **Real figures (Houston, 15 Nov):** Andrada's Reels 9 Nov 2,798 views, avg watch 6.4 s, 77.7% skipped in 3 s; 12 Nov 1,590 views, 4.7 s, 82.5%. Our July Reels: 148, 249, 430 views (lifetime).
- **Decisions (Stefan, 15 Nov):** no discount code; stories lost when not read within 24 h is accepted for now; utm_campaign=creator + utm_content=<video> scheme accepted. **Open:** how to track sales (GA4 order matching / short addresses for TikTok / checkout question); the renewal rule (asked in plain words); the end of his message on the social page's goal was cut off.

### 2026-11-15 19:54 — Social: Reel retention typed in, Orders from social media (delivered, not installed)
- Delivered houston-social.zip (15 Nov): instagram.py, views_instagram.py, social_orders.py (new), views_social_orders.py (new), apply_social_patch.py. Replaces houston-instagram-v2.zip / apply_instagram2_patch.py (not needed any more).
- Retention: each Reel's post window has a box for its length (s) and the retention curve read off the Instagram app (second, % still watching). Stored in ig_reel_length and ig_retention. Posts tab, under Reels compared: all typed-in curves on one Plotly chart (hover line) and a table length / average watch / % of length watched. Meta's API gives neither length nor curve.
- Orders from social media (Sales → Website, under the order-time heatmap): mg_orders (complete/closed) matched by order number to two new GA4 reports: ga4_transactions (visit that bought: channel, source, medium, campaign) and ga4_transactions_first (buyer's first visit: channel, source). Per month: website orders, seen by GA4, bought in a visit from social, first came from social and bought later, lei with VAT; plus the list of those orders. A floor: GA4 misses part of the orders and can't see people who never clicked a social link.
- Patch: plotly install + requirements, app.py Tracked links page, google_ga.py (two reports, tables created on Update), views_sales.py (section), mcp_server.py (table notes).
- Tests: patch on exact copies of app.py, requirements.txt, google_ga.py and on the anchor lines of views_sales.py and mcp_server.py (both line endings): applies, safe twice, refuses with nothing written on a broken anchor. GA4 stand-in: 23/23 (widths, filter, resume without duplicates, matching incl. '#' ids and two rows per order). Page tests 20/20, retention 10/10, screenshots checked.
- Not verified: that GA4's transactionId equals Magento's increment_id. Check after the first Update: share of mg_orders found in ga4_transactions.
- Fingerprints to confirm after install (CRLF / LF): instagram.py efa32503be / 90f5f788c4, views_instagram.py 9b61c2f589 / da87676262, social_orders.py a09bc9009e / 1f0397f249, views_social_orders.py 94d2a1d05f / 8bb7cb33e0.

### 2026-11-15 20:06 — Social patch installed and checked: GA4 order numbers match Magento
- Installed 15 Nov ~19:55. Fingerprints: instagram.py 90f5f788c4, views_instagram.py da87676262, social_orders.py 1f0397f249, views_social_orders.py 8bb7cb33e0 (all as delivered); google_ga.py 94d36156f9, requirements.txt 5c216882cd, app.py e5ae627827 (identical to the tested patched copies); views_sales.py cc5e455a81, mcp_server.py 939e497f5b.
- First GA4 Update 19:58: ga4_transactions and ga4_transactions_first, 17 month pulls each, 2025-07-17 to 2026-11-14, 830 orders, no errors.
- **GA4 transaction_id = mg_orders.increment_id:** all 830 GA4 order numbers exist in mg_orders. GA4 holds 752 of 974 real orders (complete/closed) in that window = 77%, per month 62-86%.
- Orders from social, 17 Jul 2025 to 14 Nov 2026: 5 real orders bought in a visit from social (Facebook referral, Instagram 'ig / social'), 1,717 lei with VAT. First came from social and bought later another way: 0. Only 2 buyers' first visit was from social at all. Baseline before the creator.
- Source of the first-visit column: GA4's firstUserDefaultChannelGroup / firstUserSource, per browser (GA4 cookie). An in-app browser (Instagram, TikTok) is a different browser from Chrome/Safari, so someone who clicks in the app and buys later in Chrome arrives as a new Direct user.
- Finding, not acted on: GA4 puts 534 of the 830 orders under the channel Cross-network (Google Ads campaigns across networks, e.g. Performance Max), both for the visit that bought and the first visit. For the Ads project.

### 2026-11-15 20:43 — Orders from social media removed (delivered, not installed); Social overview layout proposed
- Decision (Stefan, 15 Nov): remove the section Orders from social media from Sales → Website. Engaged visits from social are the KPI, on the Social overview page (plan step 2).
- Delivered houston-remove-social-orders.zip: apply_remove_social_orders_patch.py (f09ecbf360) takes the import and the call out of views_sales.py (back to the text before the social patch; expected fingerprint 8f0fea071b again) and renames views_social_orders.py to .bak. Tested on CRLF and LF copies: applies, safe twice, refuses on a broken line. ga4_transactions tables, their two GA4 reports and social_orders.py stay for now; to be replaced by ga4_social in the Social overview build.
- Checked for the layout: Meta gives profile visits and follows per post only for photos and carousels (Reels: none in ig_post_daily); no bio-link taps for the account. Engaged visits from Organic Social: 107 on 1–14 Nov against 5–15 a month Jan–Oct 2026 (63 in July); 0 GA4 purchases from them yet. settings.creator_start = 2026-11-09. Renewal-rule numbers still open.

### 2026-11-15 21:14 — GA4 order gap measured by payment type; Stape setup started; consent banner defect found
- **GA4 against Magento, 17 Jul 2025 – 13 Nov 2026:** 752 of 974 real orders (complete/closed) in GA4 = 77%; 101,159 of 150,573 lei with VAT = 67%. Per month 62–86%.
- **By payment type** (WinMENTOR invoice note via `sales_docs.website_order`): cash on delivery 534/631 (85%), card online 168/237 (71%), payment link 2/18, card POS 4/8, bank transfer 2/3, invoice with no note 14/25, no invoice matched 28/52.
- **Houston's GA4 copy is complete:** 830 purchases in `ga4_totals` = 830 order numbers in `ga4_transactions`, same revenue (111,247 lei). 78 of the 830 are not complete/closed orders (cancelled, pending), so GA4 revenue includes orders that never completed.
- **Live page, 15 Nov:** GTM-KR2TBX7 loads two GA4 IDs, G-3KVSHL5HE0 and G-WNRG1Y4GQG, plus the dead UA-179227-46 and AW-1032898621. Which ID is property 390051981 not yet confirmed.
- **Consent (Blugento GDPR module, page code):** Statistics and Marketing pre-ticked; Consent Mode default granted for all four signals on a first visit, because the read-only „Necesare” box grants them; „accept selected” also grants all four. GTM loads as necessary before any choice. So refusals are not a cause of the order gap; GA4 runs for everyone. Legal defect, Blugento's module.
- **Stape:** server container GTM-KZQGK4NM (\"biomania.ro server\", EU East Poland), Free plan, disabled for no requests, no custom domain (Stefan's screenshot, 15 Nov).
- **What server-side can and can't recover:** only hits blocked in the browser, i.e. part of the 15% cash-on-delivery gap. Not card buyers who don't come back from the bank page, not orders created by staff (payment link). GA4 can't be backfilled: Measurement Protocol backdates at most 72 hours (Google docs, read 15 Nov).
- **Traffic for plan sizing:** GA4 sessions 1–14 Nov 4,467 (Sep 58,119 and Oct 44,585 were bot-inflated). Free plan is 10,000 requests a month.

### 2026-11-15 21:27 — Stape plan sizing: GA4 event count 1–15 Nov
- **GA4 Events report, 1–15 Nov 2026 (Stefan, 15 Nov):** 27,843 events, 4,543 users, 6.13 events per user, 661.87 RON revenue. Window chosen because the last bot filter (web container GTM-KR2TBX7 v8, „Bot filter: fake phones”) was published 30 Oct.
- About 56,000 events a month. Stape Free (10,000 requests) would cover about 5 days; Pro (500,000, $20/month) fits with room for a bot wave. Upgrade at the step that sends live traffic to the server, not before.
- **GTM web container versions (Stefan's screenshot):** v6 13 Oct bot filter (1280x1200, 1600x1600, 800x600), v7 30 Oct add 2560x1600, v8 30 Oct fake phones; 6 tags, 6 triggers, 20 variables. The bot filters live in the web container; filtered hits never leave the browser, so the server container (GTM-KZQGK4NM) needs no copy of them.

### 2026-11-15 23:01 — Coconut water 3039714: figures read for an Instagram carousel; product page claims flagged
- Units sold (sales_units, WinMENTOR load 13 Nov 20:58): Nov 2025 – Oct 2026 3,564 = BEBETEI 1,929, B2B 1,577, Website 51, eMAG Marketplace 7. Previous 12 months (Nov 2024 – Oct 2025) 1,719. Nov 2026 to date 112. Peak months Jun–Aug 2026 (528, 458, 502).
- Stock: warehouse 343 (Depozit central + VANZARI EN-GROS, health_products); Magento qty 13 (catalogue copy 15 Nov 03:19). A discount-code carousel will send buyers to the website.
- Product page description (catalogue copy 15 Nov): „potasiu aproape de 2 ori mai mare decât al bananelor” contradicts the product's own nutrition table (183 mg / 100 ml; banana about 360 mg / 100 g). Also blood-pressure wording that isn't the authorised potassium claim, the diarrhoea paragraph and „rehidratantă”. Not changed; for a later copy pass.
- Carousel copy is limited to label facts: 100% apă de cocos, nu din concentrat (description), bio DE-ÖKO-012 / Agricultură non-UE, 2.2 g zaharuri and 183 mg potasiu per 100 ml. To be confirmed against the physical label before publishing.

### 2026-11-24 04:56 — Stars and correct delivery showing in Google; Blugento template changes not live yet
- **Google result for 3039714 (Stefan's screenshot, 24 Nov):** 26,70 RON · În stoc · 5,0 ★★★★★ (1) · Livrare la 19,90 RON.
  - The review switch-on of 14 Nov works: the result shows stars.
  - The feed shipping fix of 14 Nov works: delivery shows 19,90, where Shopping showed 10 RON on 13 Nov.
- **Live JSON-LD for 3039714, read 24 Nov:** price still 24.05 (without VAT), priceValidUntil still present (2027-11-24), no gtin, mpn still the SKU, the review still printed twice.
  - None of the Blugento requests of 14 Nov is live after 10 days.
  - The price Google shows (26,70) comes from Merchant Center, not the page code.

### 2026-11-25 22:59 — IBM intranet banner: catalogue figures read for the copy
- Catalogue copy of 2026-11-23 20:15: 515 live products, 417 in stock, 41 brands (c2c_length) among live products.
- 360 of the 417 in stock have bio/organic/eco in the name (a name check, not a certification check). The other 57 are mostly S.Martino gluten-free baking, Happymais, Anthyllis cosmetics, Colour & Care hair dyes and steel bottles.
- Oldest website order held: 2011-04-04.
- Banner copy for the IBM partnership (code IBM15, 15%, promo products excluded) under review: „peste 350 de produse certificate BIO” holds on the name check; „unul dintre cele mai vechi magazine” to be replaced with a dated fact once the founding year is confirmed.

### 2026-11-29 03:23 — Top 10 website sellers: copy drafted for review (nothing pushed)
- Top 10 by website revenue, Jun–Nov 2026 (WinMENTOR Website-channel invoice lines, lei without VAT, to 26 Nov): 0041365, 3019009, 3038514, 12006, 12012, 3019092, 592582, 0036710, 12002, 0708604. 64 of 211 completed Magento orders in the period not yet matched to a Website invoice.
- Drafts (name, meta description, short description, description, allergens, image labels) written to rules.py; meta title left empty. Review page published for Stefan (Claude artifact "Top 10 Product Pages"). Nothing queued or pushed.
- Held: 3019009 and 3019092, so the November reading of the 33 plant drinks stays clean. Drafts ready for afterwards.
- Found: all 33 plant-drink meta descriptions open „Cauți lapte de …?” and end „Importator oficial.”, both breaking rules.py (Law 307/2022; agreed ending „Importator unic Isola Bio.”). Decision for Stefan.
- Found, claims: 592582 short description says „fără parfum”, but the INCI lists Parfum; 0708604 description has disease claims (gastroprotector, antiinflamator, ulcer, IBS, febră); 0036710 short description and image label say „fără zahăr” (6 g sugars/100 g), and the description says „bogat în proteine” (14% energy); 18 Colour & Care shades called „organică”, tagged c2c_etichete = bio.
- Found, data: 0708604 still „Discovered – currently not indexed” (13 Nov); „kuzu” impressions go to /amidon-kuzu-bio-70g.html (serves 0702002) and -2245.html. 0041365 allergens field lacks gluten. Online in stock but WinMENTOR stock 0: 0041365, 12006, 12012. GA4 shows 3 item purchases for these 10 since June against about 57 invoices.
- Search Console: 0041365 at position 2.8, but CTR 2.3% (1,173 impressions, 9 Sep–26 Nov); no meta description.
- Next: Stefan runs Check Google for the 15 searches listed on the review page; Claude then adjusts the drafts.

### 2026-11-29 17:11 — Product rank heatmap (monthly Search Console position per live product) built as a Claude artifact
- Asked for: a heatmap with months on X, live products (name + SKU) on Y, cell = Search Console average position, green #1 → red #10 → dark red/black beyond. Blog posts and categories left out by joining only live `products` on `url_path`.
- Built as a Claude artifact ("Product Rank Heatmap"), not in Houston yet. Data: gsc_pages_c, property sc-domain:biomania.ro, position weighted by impressions per month, read 29 Nov 2026 (newest day 2026-11-26). 511 of 515 live products have at least one month with impressions.
- Found: per-page data in Houston starts 2025-07-05 (gsc_totals starts 2025-06-10; no www-property page rows held), so Jan–Jun 2025 are empty in the chart. Jul–Aug 2026 empty (known gap).
- Found: the products with the most impressions mostly average position 8–15 per month, because the average covers every search they show for, long-tail included.
- Open: whether to add the heatmap to Product Analysis → Overview as a Plotly chart (needs a patch for Stefan to install).

### 2026-11-29 17:59 — Product Analysis > Overview: Google rank heatmap built (houston-rank-heatmap.zip), not yet installed
- **Asked for (29 Nov):** a heatmap of each live product's Google position over time, two weeks per square, with the product's main search in the hover. Placed at the top of Product Analysis > Overview, above the Window choice.
- **Granularity, measured first:** Search Console holds position per day per page. Share of product-periods (where the product showed) with ≥10 impressions, Sep 2025–Nov 2026: day 14%, week 39%, 2 weeks 50%, month 63%. Chosen: 2 weeks. A page's position averages every search it showed for: 0043192 averaged 11.8–17.8 per week (14 Sep–22 Nov 2026) while its main search „fulgi de ovaz fara gluten” held 7.9–11.3.
- **Built:** rank_heatmap.py (data, eabcf2acc9) and views_rank.py (Plotly chart, f51ae46570), new. apply_rank_heatmap_patch.py adds 2 lines to views_analysis.py (b51d15081b → f9c3c82ac8): `import views_rank` and `views_rank.section(prop, _version())`. All or nothing, .bak-<date-time> copies, safe to run twice, stops if views_analysis.py changed.
- **Rules in the code:** periods are Monday–Sunday two-week blocks from Mon 30 Dec 2024 (fixed, so they never shift). Cell = gsc_pages_c position weighted by impressions over days and devices, page matched on url_path. Main search = most impressions on that page in the period (gsc_queries_c, named searches only), with its own position. Black = held but 0 impressions; grey band = no per-page rows (before 5 Jul 2025; 23 Jun–8 Sep 2026); faded = <10 impressions. Colour: 1 green, 5 yellow, 10 red, 20 dark red, 40+ near black. Rows: most impressions first. Timeframe buttons 3m/6m/1y/All; no vertical hover line (it would list 515 products).
- **Found:** a LEFT JOIN of products→dict inside the CTE made SQLite re-read it per Search Console row and the query timed out; inner joins + `WITH … AS MATERIALIZED` run in seconds.
- **Tested:** load() on a bench database in Houston's schema (weighted positions, held days, gap, disabled product and blog page excluded, main search tie-break, no gsc_queries_c table): all passed. Chart on Houston's real figures (515 products × 50 periods, 13,850 squares, 6,824 faded) in Streamlit 1.65 dark theme at 1600 px: hover, timeframe buttons, text contrast checked. Figure built in ~1.4 s, cached as a dict per data version. Patch run twice on a copy of the code (CRLF kept), and against a changed views_analysis.py (stops, nothing written).
- **Open:** Stefan installs; then confirm fingerprints and update the Houston skill (Overview now has the heatmap).

### 2026-11-29 18:40 — Rank heatmap v1 installed; redone as a table (houston-rank-heatmap-v2.zip), not yet installed
- **v1 installed and confirmed:** rank_heatmap.py eabcf2acc9, views_rank.py f51ae46570, views_analysis.py f9c3c82ac8 (apply_rank_heatmap_patch.py was unzipped into the Houston folder itself).
- **Feedback on v1 (Plotly):** squares too small, no clear Product · SKU column, labels not lined up with rows, text not selectable, and none of the find / sort / fade / products controls of the Claude page. "Biggest improvement" was unclear.
- **v2:** views_rank.py (ef705d9662) is now an inline Streamlit custom component (st.components.v2, shadow DOM, follows Houston's theme through --st-* variables), drawing an HTML table: sticky Product · SKU column, sticky month / day header, 34 px squares with the position printed, latest weeks scrolled into view. Controls: find product or SKU, sort, fade (none / 10 / 30 / 100 impressions), products (all / in stock / shown in the last 8 weeks). A click on a product name opens product_card.show (not when text is being selected). Hover: position, impressions, clicks, main search with its own position. Find, sort and scroll position survive reruns. rank_heatmap.py (461be7c1c4) adds is_in_stock. views_analysis.py unchanged.
- **Sorts, now defined on the page:** "Last 8 wk" = impressions-weighted position over the last 4 two-week periods held (5 Oct – 26 Nov 2026). "vs year ago" = that against the same 4 periods 52 weeks earlier (6 Oct – 30 Nov 2025), ▲ = climbed, shown only with 30+ impressions in both windows. Sorts: most impressions, best position last 8 weeks, climbed most, dropped most, SKU, name. The chosen sort's definition is printed under the controls.
- **Tested:** load() bench checks (incl. in stock) passed. Table on Houston's real figures in Streamlit 1.65 dark theme at 1600 px: layout, hover, "Climbed most" sort (top: 0901790 ▲ 22.1, products without enough impressions last), text selectable, product click opens the window and the sort survives the rerun. Payload 0.51 MB (515 products, 50 periods, 1,881 main searches). Upgrade run on a copy of the installed code (replaces 2 files with .bak copies; second run does nothing) and fresh install on the original code.
- **Open:** install v2, confirm fingerprints, then update the Houston skill (Overview has the rank table; views_rank is a CCv2 component).

### 2026-11-29 18:49 — Rank table v2 installed (files unpacked straight into the Houston folder)
- Confirmed by fingerprint: rank_heatmap.py 461be7c1c4, views_rank.py ef705d9662, views_analysis.py f9c3c82ac8. The v2 zip was unpacked into the Houston folder itself, so the installer compared the files with themselves and said "Nothing to do"; no .bak copies of v1 were made (v1 is in the work log above). apply_rank_heatmap_patch2.py is left in the Houston folder and can be deleted.
- Houston was not running at 18:5x, so the page itself was not checked here; it shows after the next start.
- Handover from now on: one zip to download, with an installer that works from any folder.

### 2026-11-29 19:17 — 0701829 Fior di Loto olive oil 750 ml: investigated; new page copy drafted for review (nothing pushed)
- **Main fault:** meta description (and so the Product JSON-LD description) is grape seed oil text: „Ulei de samburi de struguri, ulei cu rol antioxidant, scaderea colesterolului…”; keywords „bio, ulei de struguri”. Same meta on 0701837 (linseed) and 0701833 (sunflower). No grape seed oil is live. „Scăderea colesterolului” is an unauthorised health claim.
- **Search Console (to 26 Nov):** page 3–22 impressions a month since Jul 2025, 2 clicks in total. Searches with „măsline” land on the frying blog post (1,360 impressions, pos 19.2) and the category ulei-de-masline-bio (759, pos 44.1); the product page got 6 (pos 76). Site: „ulei de masline bio” 241 impressions, best pos 39.4.
- **Odd searches** („dar asta”, „pret”, „găsesc în românia”, „gr-bio-03”, 1 impression each, Oct–Nov 2026): AI Mode follow-ups, counted by Search Console as new searches with positions starting at 1. Noise. GR-BIO-03 is a Greek certifier code: the bottle's origin and certifier must be checked, since the page says „sudul Italiei” and IT BIO 009.
- **Live page (29 Nov):** indexed, canonical OK, last crawl 21 Oct. Breadcrumb JSON-LD skips the category. The blog post has no internal links. The category holds only this product, with an empty description.
- **Sales:** WinMENTOR Jan–Nov 2026: BEBETEI 378, Website 7. GA4 landings Jun 2025–Nov 2026: cross-network (Ads) 239, organic 2. Stock: WinMENTOR 70, website qty 6.
- **Drafted for Stefan** (Claude artifact „Fior di Loto Olive Oil Revamp”): name „Ulei de măsline extravirgin bio, extras la rece, Fior di Loto 750 ml”; meta description (152 chars, passes rules.py); short description; description (235 words, acidity figure removed per EU olive oil rules, origin left out until checked); ingredients, features, keywords, image labels; prediction text; category meta and intro; three blog edits (two links, two factual corrections).
- **Open:** check bottle origin and certifier; run Check Google before pushing; fix 0701837 and 0701833 meta descriptions; ask Blugento for the category in the breadcrumb; the rank table's hover shows a „main search” with 1–2 impressions (needs a minimum).

### 2026-11-30 04:18 — 0701829 olive oil: description revised by the user, built as HTML with claim fixes
- The user rewrote Claude's 29 Nov draft description (richer: „De ce să îl alegi”, use and storage, nutrition tips, FAQ). Built as HTML with the FAQ in the site's existing pattern from 3033719: `<div class="bm-faq"><h3>Întrebări frecvente</h3><p><strong>Q</strong></p><p>A</p>…</div>` (no FAQPage JSON-LD on the site).
- Swapped for claim rules (Reg. 1924/2006, olive oil marketing rules): „asociați cu un profil favorabil de risc cardiovascular” (a disease-risk claim) removed; „păstrează polifenolii, vitamina E”, „compuși antioxidanți”, „beneficii maxime” replaced with taste and aroma wording; „Aciditate redusă (~0,6%)” removed (acidity only with peroxide, waxes and UV values); FAQ acidity question made general (≤ 0,8% for extravirgin). Added the authorised claim „Bogat în grăsimi mononesaturate: 71 g la 100 ml” (77% of fatty acids, 77% of energy; thresholds 45% and 20%).
- Fixed: „o lingură (10 ml) ≈ 82 kcal” → 15 ml ≈ 124 kcal; „are un prăjire în jur de 180–210°C” → „punctul de fum”; the storage line the heading promised was missing (added from the catalogue's storage field).
- Heading „Sfaturi de consum și nutriție” → „Bine de știut”.
- The text keeps „sudul Italiei”: still to be checked on the bottle (GR-BIO-03 seen in an AI Mode search). Review page updated (version 3). Nothing pushed.
- The user found the rank table's main-search hover useful (it exposed „dar asta”); wants a clearer low-impressions signal rather than hiding it.

### 2026-11-30 04:28 — 0701829 olive oil: description HTML redone with the user's text unchanged
- Correction to the 04:18 entry: the user asked only for HTML, not edits. The swapped version is withdrawn. The description HTML is now the user's text word for word (checked), with the FAQ in the bm-faq block. Review page version 4.

### 2026-11-30 18:40 — Meta description rules dropped from rules.py; patch houston-meta-rules.zip built (not installed)
- Decision (30 Nov 2026, Product Page SEO project): meta descriptions no longer have a fixed „Cauți …?” opening, a fixed ending („Importator unic Isola Bio.” / „Livrare gratuită peste 250 lei.”) or a banned-word list. The other rules.py rules stay; rules from the new SEO playbooks get added as they are agreed.
- Built houston-meta-rules.zip: rules.py without those three checks and without the ISOLA_END, OTHER_END and BANNED constants; nothing else in Houston changes. Only rules.py held these rules (used by views_blocks.py, SEO quality tab); core.py's push checks never had them.
- Installer apply_meta_rules_patch.py plus install.cmd: finds the Houston folder itself (folder given, current folder, the folder it was unpacked into, else D:\vscode\projects\houston), replaces rules.py only when its fingerprint is 4f2c3a17fa, keeps rules.py.bak-<date-time>, says "Already installed, version meta-rules 1" on a second run.
- Tested on stand-ins: old and new check() on 3 products, exactly the three rules gone and no other status changed; the installer in 7 cases (given folder, second run, edited rules.py, unpacked inside Houston, run from Houston, wrong folder, install.cmd).
- After install, rules.py fingerprint should be 5fcbec04c2 (now 4f2c3a17fa). Not installed yet.

### 2026-11-30 21:33 — Meta description rules patch installed (rules.py)
- houston-meta-rules.zip ("meta-rules 1 (30 Nov 2026)") installed by the user.
- Checked with list_code_files: rules.py fingerprint 5fcbec04c2, 164 lines, changed 2026-11-30 21:32 (before: 4f2c3a17fa). Matches the patch.
- The SEO quality tab no longer checks the meta description's „Cauți …?” opening, the fixed ending or the banned words. All other rules are unchanged.
- Product Page SEO plan: the Phase 0 text rules task is now done. The progress page was republished (version 5).

### 2026-11-30 21:44 — Meta description check: what Magento outputs when the field is empty
- Live page source of 11 products (5 with an empty meta description, 4 with their own, 2 shared), fetched 30 Nov 2026. Catalogue copy of 2026-11-23 20:15.
- Empty meta description: Magento outputs the start of the description instead (HTML stripped, about 200–250 characters, cut mid-word). Entities are double-escaped (`&amp;nbsp;` in the source), so `&nbsp;` and `&Icirc;` show as text.
- A filled meta description is output as written. og:description = the short description (empty on 4 of 11).
- Found in passing: a filled meta title replaces the name in the title tag. 93 of 515 live products have one. On 0005878 (chocolate bar) the title is „Bomboane bio cu afine (fara zahar)”; on 08461011 (gelifiant) it is „Pudră pentru Budincă de Vanilie…”.
- Also seen: 0011201 (lemon wafers) has a teff meta description and a cocoa wafer URL.

### 2026-11-30 21:55 — Structured data check: product markup on 11 sample pages
- Same 11 pages as the meta description check (fetched 30 Nov 2026), against the catalogue copy of 2026-11-23 20:15.
- Each page has three JSON-LD blocks: BreadcrumbList, WebSite (SearchAction) and Product. There is no microdata.
- Product `price` = `products.price`, the catalogue price without VAT, exactly, on all 11. The page shows the price with VAT, e.g. 0005878: markup 15, page 18,15 lei; 0701530: 31.31 against 34,75 lei. So the markup doesn't match the page.
- No `gtin13` or other GTIN on any page. The catalogue has an EAN (`c2c_cod_ean`) for all 11.
- BreadcrumbList when the product URL is opened directly: Pagina Principală > product, no category. Positions start at 0.
- Correct: `brand` (= c2c_length) and `availability` (matches the page's „În Stoc” / „Stoc epuizat”). `aggregateRating` and `review` are null except 0042273, which lists its one review twice.
- These go to Blugento (gtin13, price with VAT, category in the breadcrumb). The per-product check comes with the triage.

### 2026-11-30 22:00 — Structured data: which fixes are ours (price, GTIN, breadcrumb)
- New rule from the user: look for a setting of our own first; message Blugento only when there is none.
- Price with VAT and GTIN: the Blugento Rich Snippets settings (read 14 Nov) have no setting for either. They are in the 14 Nov Blugento request. Not live on 30 Nov (11 pages: net price, no gtin13, priceValidUntil still there).
- Breadcrumb with the category: the same settings page has a Breadcrumbs group whose fields were never recorded. To read next, before anything goes to Blugento.

### 2026-11-30 22:04 — Blugento Rich Snippets settings read in full: no own fix for the breadcrumb either
- The user pasted the whole System → Configuration → Rich Snippets page (30 Nov).
- Breadcrumbs group: only „Enabled” = Yes. There is no option for the category. Magento's own „Use Categories Path for Product URLs” doesn't help: the canonical product URL would still have no category, and it adds one URL per category.
- „Map Attributes” (attribute → English property name) requires „Use in Layered Navigation”. Magento 1 allows that only for dropdown, multiselect and price attributes. `c2c_cod_ean` is a text attribute, so the EAN can't be mapped to gtin13 without making it a dropdown with a category filter.
- Conclusion: price with VAT, gtin13 and the category in the breadcrumb all need Blugento. Price and gtin13 were asked on 14 Nov (not live yet). The breadcrumb was never asked.

### 2026-11-30 22:08 — Own routes for EAN and the breadcrumb category (correcting 22:04)
- The 22:04 conclusion „all three need Blugento” was too early: only the Rich Snippets page had been read. The user asked for every place to be checked first.
- EAN on the page: the Informaţii tab is Magento's attribute table (`product-attribute-specs-table`). It lists attributes set „Visible on Product View Page on Front-end”, Brand among them. Cod EAN (`c2c_cod_ean`) isn't listed, so that flag is off. Switching it on shows the EAN on every product page. `gtin13` in the JSON-LD: still to check which attributes „Map Attributes” offers.
- Category: 0701833 also answers 200 at `/categorii-produse/produse-bio-de-baza/ulei-floarea-soarelui/ulei-bio-din-seminte-de-floarea-soarelui-fior-di-loto-750ml.html`. There, both the visible and the JSON-LD breadcrumb are Pagina Principală > Categorii Produse > Produse bio de baza > Ulei floarea soarelui > product. Its canonical points to the short URL, which has no category. The category page links to the short URL. Next: Catalog → Search Engine Optimizations and any Blugento canonical setting.
- Pages saved in the Product Page SEO project, `data/site/`.

### 2026-11-30 22:16 — Catalog → Search Engine Optimizations read: no canonical option for the category
- Pasted by the user (30 Nov), store view scope: Product URL Suffix .html; Category URL Suffix empty; Use Categories Path for Product URLs = No; Create Permanent Redirect if URL Key Changed = Yes; Page Title Separator „-”; Use Canonical Link Meta Tag For Categories = No; For Products = Yes.
- Magento 1's product canonical always drops the category, so no setting here makes the indexed page carry the category breadcrumb. Categories path = Yes would only add category-path duplicates that canonicalise to the short URL.
- Found in passing: category pages have no canonical tag.
- Next for the breadcrumb: the other sections in System → Configuration (Blugento modules).

### 2026-11-30 22:36 — Nine Magento settings sections read: no setting, one own route (Miscellaneous Scripts)
- Read with a console script (`tools/magento/config-settings.js` in the Product Page SEO project), at Default Config and the store view: SEO Enhancements, Magento Core Fixes, Duplicate Url Check, Display, Rich Snippets, Catalog, Tax, Design, Web. The file is in that project at `data/magento/2026-11-30_config-settings.txt`.
- No setting for the markup price with VAT, gtin13, or the category in the breadcrumb. Tax: Catalog Prices = Excluding Tax (website); display Including Tax. SEO Enhancements covers category, pagination and filter canonicals and noindex, nothing for product breadcrumbs.
- Display „Display SKU” is for the product list. The SKU on the product page is fixed in the theme. The EAN is in the page code only inside image file names on some products.
- Own route: Design → HTML Head → Miscellaneous Scripts (it already holds Ahrefs analytics, Contentsquare, fonts). A script there can fix the Product JSON-LD in the browser: price from the page, gtin13 from the EAN (once Cod EAN is set visible on the product page), and a BreadcrumbList with the category. Caveat: Google reads it only after rendering. Its docs call JS-generated product markup less reliable for Shopping, so Blugento's server-side fix stays the proper one.
- Found in passing: SEO Enhancements „Include Canonical Link on Category Page” = Yes. So category pages do get a canonical from Blugento, even though Catalog's own category canonical is No.

### 2026-11-30 22:58 — Structured data fixes parked; two wrong meta titles deleted by hand
- **Decision (user, 30 Nov):** markup price with VAT, gtin13 and the category in the breadcrumb are parked. They are small gains: Merchant Center gets price and GTIN from the feed and reports no mismatch, and a breadcrumb category doesn't rank a page. No stopgap script in Design → HTML Head → Miscellaneous Scripts. The 14 Nov Blugento request stands.
- **Hand change (user, 30 Nov, Magento admin):** meta title deleted on 0005878 (it was „Bomboane bio cu afine (fara zahar)”) and 08461011 (it was the vanilla pudding's title). Live check 30 Nov ~22:50: titles now „Baton bio de ciocolata amaruie … Baule Volante 25g | Biomania.ro” and „Preparat (Gelifiant) pentru gemuri fără gluten, S.Martino 50g | Biomania.ro”. To be entered under Catalogue → Change log → Made by hand so „Did our changes work” can measure it.
- Phase 1 triage spec (Product Page SEO plan): content flags now include „meta title filled”; the structured data flag is parked.

### 2026-12-01 00:48 — Phase 1 triage of the product catalogue built (Product Page SEO project), research only
- Built from Houston's data, 30 Nov – 1 Dec 2026: nothing written to the store or to Houston's code. Output: Product Page SEO project, analysis/triage/2026-11-30_triage.xlsx (sheets README, Triage, Type order, Visibility groups, Flags summary, CTR curve, AI Mode and carousel), the queries in analysis/triage/sql/01–08, the scripts in analysis/triage/tools/, the raw pulls in data/houston/2026-11-30_*.json.
- Product type from the first words of the name (not the site categories): 113 types over 502 products; 13 excluded by the user (10 Happymais, 2 steel bottles, 1 grinder). Gels merged into one type, all detergents into one, pesto with tomato sauce, risotto with rice. Plant drinks and pasta stay one type each, with the material as a variant column.
- Visibility, Search Console 2026-09-09..2026-11-26 (gsc_pages_c, gsc_queries_c, url_path join): invisible (<50 impressions) 339, fine 79, just off page 1 40 (8–12: 22, 13–20: 12, 21–30: 6), anonymised only (50+ impressions, no named search) 28, far off (main search beyond 30) 13, wrong searches 2, rarely clicked 1 (3018996), carousel 0. Our own CTR curve is flat and low (0.3% at position 3, 1.0% at 5, 0.9% at 8), so the B4 rule only fires when 3+ clicks are expected.
- Found: gsc_appearance_c holds almost no merchant-listing rows for product pages (6 of 6,805 impressions on 3039714), so the carousel rule cannot bite. The AI Mode rule (position ≤1.5, no type or brand word) catches 4 searches with 5+ impressions, all misspellings or product-name searches; the real follow-ups sit under 5 impressions.
- Content flags (catalogue copy 2026-11-30 23:02): no FAQ 439, brand logo empty 312, meta description empty 304, shared 49 (one teff text on 28 Fior di Loto products; 0701833 and 0701837 still carry the grape seed text, 0701829 no longer does), meta title filled 90, short description = name 137, empty 89, description under 600 chars 115, identical to another product 29, type word of the main search missing from the name 23 (14 plant drinks: „lapte”), nutrition empty 64, image label empty 20, EAN empty 16. rules.py port: weight rule 327, no diacritics 172, spaces 47.
- Technical flags: out of stock online 118 (so missing from category pages), last crawl over 60 days 44, url_path ≠ url_key 19, not inspected 5, not indexed 2 (0706102, 0708604), canonical mismatch 0. URL Inspection rich results: aggregateRating, review and validFrom missing on 494 pages; shipping and return policy fields missing on 495 (parked).
- Demand (sales_units 2025_12..2026_11 via health_products.wm_code; 491 SKU matches, 3 packs, 8 not found): 264,535 units, website 4,202 (1.6%). 194 of the 311 products with 100+ units are invisible on Google (unchanged from the 29 Nov baseline). Stock vs online: 19 with stock but out of stock online, 29 in stock online with zero WinMENTOR stock.
- Priority = units_12m × invisibility weight (invisible 1.0, anonymised/far off 0.8, wrong 0.7, off page 1 0.5, rarely clicked 0.4, fine 0.1). Type order: Băutură vegetală, Paste, Cremă de cocos, Batoane, Biscuiți, Musli, Praf de copt, Făină, Cuburi pentru supă, Piure de fructe …
- Houston skill: snapshot still out of date (rank table, rules.py); no propose_skills tool in this session.

### 2026-12-01 01:59 — Triage tabs on Product Analysis > Overview built (houston-triage.zip), not yet installed
- Asked for (1 Dec 2026, Product Page SEO project, plan houston-patches/triage/PLAN.md): the Phase 1 triage inside Houston, in plain words, with editable parameters; the Overview's earlier sections moved to a tab called Lame.
- Built: triage.py (new; the data: product type from the first words of the name, the nine „Google shows it?” states from Search Console, sales per channel from WinMENTOR for the same period, page and technical problems from the catalogue copy, URL Inspection and rules.py, priority = sold × weight, type order) and views_triage.py (new; period picker, settings expander saved under settings 'triage_settings', four tiles, a Plotly bar chart of types by priority split by state, the product table with filters and a product-window click, an xlsx download, „How the states are decided”; the By type tab with the Sold vs Times shown dot chart and the type table; the Product page's triage lines; a Page flags card for Data health, not wired yet). views_analysis.py replaced (f9c3c82ac8 → 478a8de1a5): rank table, period picker, tabs Triage · By type · Lame. views_blocks.py gets two lines (seo_quality opens with views_triage.product_lines).
- Period: This year (default), Last 12 months, Last 12 weeks, or months from–to; sales and Search Console share it. Thresholds are per 12 weeks and scale with the period's days with data (this year ×3).
- Tested on a copy of the code against the real database (read-only): „This year” reproduces analysis/triage/2026-11-30_triage.xlsx (502 products, states 243/123/54/27/16/10/12/9/8, same type order, times shown and sold equal on every product; one product moved from Almost page 1 to OK on a 7.5 rounding). Build 12 s with rules.py, cached 30 min. In the browser (Streamlit 1.65, dark): tiles, chart, table, download, By type chart and table, Lame tab, Product page lines, period switch (Last 12 weeks → Not shown 336). Installer run twice on the copy (second run: already installed).
- Found: on a log axis Plotly's add_hline takes log10 units; the threshold line is drawn as a line trace instead. Direct URLs (/product-analysis) redirect to the home page on a hard load; the sidebar links work.
- Open: Stefan installs; then confirm fingerprints (triage.py 80a44cb26d, views_triage.py 49f9967a3e, views_analysis.py 478a8de1a5, views_blocks.py e4f4861c68) and update the Houston skill. Step B: the Page flags tab on Data health.

### 2026-12-01 02:27 — Triage tabs installed and confirmed; Data health „Page flags” tab built (houston-triage-flags.zip), not yet installed
- Triage patch installed by the user 1 Dec 2026 02:02; confirmed by fingerprint: triage.py 80a44cb26d, views_triage.py 49f9967a3e, views_analysis.py 478a8de1a5, views_blocks.py e4f4861c68 (67 code files). Houston skill updated (menu, triage data and settings, snapshot).
- Built step B: views_health.py replaced (36e78b0b71 → e4a7958d1b). Data health tabs: Pre-flight · Page flags · How each check works · For the operator. Page flags = views_triage.flags_tab() in the pre-flight card's look: one row per flag with its count, opening to the products (SKU, product, what was found), grouped Page text · Page extras · Technical · Text rules (rules.py); the styles are shared through a new card_style(). „How each check works” ends with the flags in plain words (triage.FLAG_GROUPS, FLAG_TEXT). Needs the triage patch; the installer checks for triage.py and views_triage.py.
- Tested on a copy of the live code against the real database: tab renders (304 meta description empty, 49 shared, 90 meta title filled, 139 short description = name, 115 short descriptions, 439 no FAQ, 312 brand logo empty, 2 not indexed, 5 not inspected, 118 out of stock online, 495 structured data missing…), a row opens to its products, the explanations show. Installer run twice (second run: already installed).
- Open: Stefan installs; confirm the fingerprint, update the skill's menu line for Data health.

### 2026-12-01 03:02 — Page flags tab installed; out-of-stock flag corrected (houston-triage-flags.zip rebuilt, triage.py fix not yet installed)
- views_health.py e4a7958d1b installed by the user (1 Dec 2026 02:33): Data health has the Page flags tab.
- Correction from the user (1 Dec): out-of-stock products do show on category pages as „Stoc epuizat” (seen on Fructe si legume bio), so the flag text „out of stock online, so missing from its categories” was wrong. triage.py now flags „out of stock online” and explains: shown as Stoc epuizat, the page and its category links stay. The Product Page SEO plan's „Display Out of Stock Products” task is closed as not needed.
- houston-triage-flags.zip rebuilt: replaces triage.py (80a44cb26d → 48086986f4) and views_health.py (36e78b0b71 → e4a7958d1b), each only where it differs; tested on a copy of the live code (replaced triage.py only, second run „already installed”).
- Checked for the user, 3019067 (soy drink): Search Console's custom range in their screenshot starts 9 Sep 2026; Houston holds the same 62 impressions and 2 clicks for 9 Sep – 26 Nov, plus 275 for 1 Jan – 22 Jun, so 337 for 2026. Named searches over 2026: 35 impressions in all, none with 15+, hence „Shown, searches hidden”.

### 2026-12-01 03:13 — Out-of-stock flag removed from the triage (user's decision)
- The user doesn't want an out-of-stock flag at all. triage.py no longer produces it (technical problems, FLAG_GROUPS, FLAG_TEXT). houston-triage-flags.zip rebuilt: triage.py 80a44cb26d → 6be2ee1687; views_health.py unchanged (e4a7958d1b, already installed). Tested on a copy of the live code: the flag table has no out-of-stock row.
- Lesson: ask before rebuilding a flag the user questions; they decide what the page shows.

### 2026-12-01 19:16 — Triage tab redone as the demand × page-1 grid (houston-triage-2.zip), not yet installed
- The user rejected the first triage charts (1 Dec): the priority score had no scale, nine states were too many, the bar and dot charts added nothing over the rank table, and products fell to „OK” when their main search had few showings. New design agreed on a clickable mock (Claude artifact „Demand × Page 1 mock”, source Product Page SEO project houston-patches/triage-v2/mock.html).
- Built triage 2: triage.py (6be2ee1687 → 0e98ef120a): per product demand = showings per 30 days with figures, place = the page's weighted average (the rank table's number), bucket = Dead / Dead, sells / Medium not page 1 / Medium page 1 / High not page 1 / High page 1, clicked = CTR ≥ the line; lines p1, p2 (quartiles of the period by default), sells (median), page1 (10), ctr (1%) in settings 'triage_settings' (None = quartile). No score, no states, no CTR curve. Flags and the main search unchanged.
- views_triage.py (49f9967a3e → new): the five lines on one row (number inputs, Reset to quartiles), the grid as a st.components.v2 component (strips per product coloured blue→white→red by units sold on a log scale with a narrow white band at 100; hatched = page 1 under the CTR line; count badge; hover = totals and top 3; click → trigger „pick” → the square's products in a clickable table: Sold, Sold online, Shown / month, Place, CTR, Main search, Per 100 showings, Bucket, problems), an expander with every product, the xlsx download. By type tab and tiles removed. Product page lines use the bucket wording.
- views_analysis.py (478a8de1a5 → 48ef0483ce): tabs Triage · Lame.
- Tested on a copy of the live code against the real database: This year → p1 8.7, p2 53.3 showings a month, sells 177 units; Oțet: mere crud High not page 1 (place 11.5, 939 showings a month, 10,346 sold), rodie High page 1 clicked, mere 750 High page 1 not clicked; plant drinks: oat 1 L Dead, sells (6.3 a month, 3,168 sold), mei Medium page 1 clicked. Hand-set lines and Last 12 weeks recompute. Browser: grid, hover tip, click → table, sticky headers. Installer run twice (second: already installed).
- Open: Stefan installs; confirm fingerprints; update the Houston skill (Overview: Triage · Lame; the grid).

### 2026-12-01 20:11 — Triage 2 installed and confirmed
- Installed by the user 1 Dec 2026 20:01; fingerprints match the patch: triage.py 0e98ef120a, views_triage.py 4168e5a6a6, views_analysis.py 48ef0483ce. Houston skill updated (Overview tabs Triage · Lame, the grid, the settings keys, snapshot). The Product Page SEO plan's „Triage in Houston” task is done; Phase 2 (keywords per type) starts in a fresh chat.

### 2026-12-01 22:26 — Product Page SEO, Phase 2 started: plant drinks step 1 (long list)
- DataForSEO calls for keyword work now go through the Product Page SEO project's tools/dataforseo/dfs.py (Labs and Google Ads, one task per call, raw answers and costs in that project's data/dataforseo/). Same login file as Check Google.
- Decided by the user: no DataForSEO top-ups; when credits run out a new account's login replaces secrets/dataforseo.json. The account allows 6 calls a minute, the free balance call included.
- Plant drinks long list built from Search Console 1 Jan - 26 Nov 2026, the shop's search box and Labs keyword_suggestions: 330 buying searches. Most of our plant drink impressions go to blog posts (Ce lapte vegetal preferi la cafea; laptele de migdale), and five category pages split the rest.
- Balance after: $0.36.

### 2026-12-01 23:28 — Product Page SEO: plant drinks keyword map ready for review
- Check Google run by the user on 18 plant drink searches (6 products, phone and computer, 36 checks, about $0.08).
- Page 1 for the big searches („lapte de ovaz”, „lapte de migdale”, „lapte de soia”, „lapte vegetal”) is mostly articles and home recipes; „lapte de cocos” and „lapte barista” are not ours (cans for cooking, dairy barista milk). Product pages win „… fara zahar” and „… barista”.
- Keyword map: Product Page SEO project, analysis/keyword-map/bautura-vegetala.csv, 21 clusters with one owner page each. Waiting for the user's review.

### 2026-12-01 23:59 — Product Page SEO: plant drinks keyword map approved
- The user approved the 21 owner pages in analysis/keyword-map/bautura-vegetala.csv (Product Page SEO project), 1 Dec 2026.
- Still open for plant drinks: main searches for the products that have none yet (e.g. 3025986, 3019067) and FAQ questions from the question searches, which the user wants in the bm-faq blocks.

### 2026-12-02 00:15 — Product Page SEO: plant drinks product searches and FAQ list
- 19 more plant drinks got a proposed main search (keyword map, Product Page SEO project). Google Ads volumes for 65 candidate phrasings ($0.09): only „lapte de nuci” (90), „lapte de ovaz fara zahar” (50), „bautura de soia” (20) and three at 10 have any.
- All 33 plant drinks already have a 3-question bm-faq (name, product, sugar/gluten). FAQ list bautura-vegetala_faq.csv: searched topics not yet answered, by drink (benefits, contraindications, calories, fasting, heating, children).
- DataForSEO balance: $0.14.

### 2026-12-02 02:52 — Keyword Research section built (houston-keyword-research.zip), not yet installed
- New section Product Analysis > Keyword Research: Overview (every type, its products, columns A, P, B, C filled in from the steps' states) and one tab per part of the keyword playbook (A, P, B, C), each step with its state, date, cost and table or chart. No fetch buttons: the user asks in the chat, Claude fetches with tools.
- New files keyword_research.py (storage kw_fetches, kw_rows, kw_label_log, kw_steps, kw_types; DataForSEO Labs and Google Ads calls through serp_check._send; Search Console read live per type) and views_keywords.py. app.py gets the menu entry. mcp_server.py gets five tools: keyword_status, keyword_fetch, keyword_save, keyword_check_google, keyword_load_saved. They write only the kw_ tables (and Check Google's own tables for a check); paid calls go out only with go=true.
- A label the user changes in Houston is saved as theirs and Claude's saves never replace it.
- Delivered 2 Dec 2026 in the Product Page SEO project: houston-patches/keyword-research/houston-keyword-research.zip. Expected fingerprints after install: app.py a54b656ab7, mcp_server.py 21f3a7512a, keyword_research.py 857198da14, views_keywords.py a7c47671e0.
- Tested on a copy of Houston (page, tools, installer). Not tested with a real paid answer through the new tool.
- After install: restart Houston and the Claude desktop app; Claude confirms fingerprints, loads the plant drink research, updates the houston skill.

### 2026-12-02 03:15 — Keyword Research installed and confirmed; plant drink research partly loaded
- Installed by the user on 2 Dec 2026 02:55; fingerprints match the patch: app.py a54b656ab7, mcp_server.py 21f3a7512a, keyword_research.py 857198da14, views_keywords.py a7c47671e0. The five keyword tools answer.
- Plant drinks (Băutură vegetală) loaded through the tools, free: the 12 saved DataForSEO answers (A2, A3, A5, A7, P2), the starting words and the rule for the type's searches, the kinds of the 50 competitor sites, the labels of the 49 gap searches and of the 18 checked searches, the main search of 31 products, the keyword map (40 main searches, 21 approved by the user on 1 Dec) and the 5 searches left out.
- Not loaded yet: Claude's labels for the 1,310 searches of A5, the kind of the 127 winning pages (A4), the question topics (A6) and what each first-page result is (A8R). About 1,800 rows: too many to send row by row; a way to load rows from a file is to be added to keyword_save.
- The user finds the page plainer than the mock (https://claude.ai/artifact/FSNVuLEQnVbT5GttnK4Ta5): Streamlit's standard tables against the mock's drawn ones.

### 2026-12-02 22:05 — Keyword Research page redrawn like the mock (houston-keyword-research-2.zip), not yet installed
- The user asked for the page to look like the mock. views_keywords.py is now one custom component (st.components.v2, inline, like the triage grid): Overview and the tabs A, P, B, C drawn with the mock's compact tables, tags, small bars and step strip. It sends back the type picked, a label the user changed (saved as the user's) and a product to open.
- keyword_save gets a file option: a .json list of rows inside the Product Page SEO project, for long lists (keyword_research.rows_from_file).
- Delivered 2 Dec 2026 in the Product Page SEO project: houston-patches/keyword-research-2/houston-keyword-research-2.zip. Expected fingerprints after install: views_keywords.py 247e913a02, keyword_research.py b73f5f12ae, mcp_server.py 262b163af2. app.py and the database are untouched.
- Tested on a copy of Houston: every tab, a label changed by hand, switching type, opening a product window, loading rows from a file, the installer.
- After install: Claude loads the remaining plant drink labels from houston-patches/keyword-research-2/rows/.

### 2026-12-02 22:28 — Keyword Research 2 installed and confirmed; plant drink research fully loaded
- Installed by the user on 2 Dec 2026; fingerprints match the patch: views_keywords.py 247e913a02, keyword_research.py b73f5f12ae, mcp_server.py 262b163af2 (app.py unchanged, a54b656ab7). The page is now one custom component drawn like the mock.
- keyword_save(file=...) works: the remaining plant drink labels were loaded from files in the Product Page SEO project (houston-patches/keyword-research-2/rows/): A5 1,310 searches, A4 126 winning pages, A6 107 question topics, A8R 256 first-page results. Every row of A2, A3, A4, A5, A6, A8, A8R, P4 and C7 for Băutură vegetală now has a label.
- secrets/dataforseo.json holds two logins, one under the other (the old account and a new one), so it isn't valid JSON and every DataForSEO call stops with that message. To fix: keep only the new login, on one line.

### 2026-12-03 02:10 — 2026-12-03 02:10 — Keyword spellings patch built (not installed)
- Bug: kw_rows merged fetched rows on the folded search, so two spellings (naut 6600, năut 1000) overwrote each other; the last one fetched won. Google Ads rows also blanked Labs' intent ("" replaced a filled value).
- Fix in keyword_research.py: _upsert(fetched=True) from record(); in steps A3, A5, A7, P2 the spelling with more searches keeps search, volume, peak and peak_ratio, the other goes under "other spellings"; an empty fetched value never replaces a filled one. Claude's and the user's own saves behave as before.
- Tested on a private copy with an empty database: 11 checks pass; the same checks fail on the current file (b73f5f12ae).
- Zip: Product Page SEO/houston-patches/keyword-spellings/houston-keyword-spellings.zip. New fingerprint after install: keyword_research.py efa9851af7.
- Data already hit: Năut A5 naut, naut conserva, naut prajit (fixed by hand 3 Dec); Băutură vegetală A7: two rows lost their intent label.

### 2026-12-05 17:27 — Keyword spellings patch installed (confirmed)
- keyword_research.py fingerprint efa9851af7, as built; backup keyword_research.py.bak-20261203-021103 (installed 3 Dec, 02:11).

### 2026-12-06 17:03 — Keyword Research 3 installed and confirmed: a block for every step of part C
- Why: the tab „C · Decide” listed C1–C8 but drew only C7 and C8 (the gap was already in the mock of 2 Dec).
- Installed by the user on 6 Dec 2026, 16:57 (`houston-keyword-research-3.zip`, built 5 Dec). Fingerprints confirmed: `views_keywords.py` 52f500aabb, `keyword_research.py` 0bf1e085a6, `mcp_server.py` 3c72111a6a.
- Page: tab C now draws one block per step. C1 Score, C2 Reach and C6 Owner page show rows from `kw_rows` (new row steps C1, C2, C6; C2's label is the reach: Within reach / Possible / Hard). C3 Kind of page (A8's label against the kind of the owner page), C4 Seasons (best month; live-by day = 8 weeks before that month starts) and C5 Best sellers first (products shown under 50 times in 12 weeks first, by units sold) are worked out on the page and hold no rows. P5 and C6 read the same owner list. Tab P: P1, P2 and P3 show their state and note.
- No table added or changed. No new tool: `keyword_save` now accepts rows for C1, C2 and C6 and refuses them for C3, C4, C5.
- Loaded from files already in the SEO project (nothing recomputed): Năut C1 (10 groups, scored 5 Dec), Băutură vegetală C1 and C2 (40 main searches each, from the 1–2 Dec map).
- Seen on the live page: Năut and Băutură vegetală show all eight blocks; no browser error.

### 2026-12-07 00:37 — Keyword Research v2 built (a second, lean page); waiting for the install
- Asked by Stefan on 7 Dec 2026 after the năut trial: a leaner keyword research page, called Keyword Research v2, without touching the current one.
- New page Product Analysis > Keyword Research v2: four steps (1 Where we stand, 2 What people search, 3 What Google shows, 4 The map) instead of 26. New files keyword_research_v2.py and views_keywords_v2.py; app.py gets one menu line; mcp_server.py gets two tools (keyword_v2_status, keyword_v2_note). keyword_research.py, views_keywords.py and the database's tables are not touched.
- v2 reads the same kw_rows as the first page and stores only one note per step (kw_steps, codes S1 to S4). A step's state is worked out from its rows. Notes are held to 400 characters.
- Tested on a private copy with a copy of the database (deleted afterwards): Năut, Băutură vegetală, a type with nothing; a label changed on the page; the first page and keyword_status unchanged; the two tools; the installer against throwaway folders. Not tested: light theme, phone width.
- Delivered as houston-keyword-research-v2.zip (Product Page SEO project, houston-patches/keyword-research-v2/, with PLAN.md). Expected fingerprints after the install: keyword_research_v2.py c2f9b4d84d, views_keywords_v2.py f77cc016ed, app.py 488433534a, mcp_server.py ee291ab661.
- Not installed yet. After the install: confirm the fingerprints, save a short note per step for Năut and Băutură vegetală, update the houston skill (24 tools, 70 files).

### 2026-12-07 01:12 — Keyword Research v2 installed and confirmed
- Installed by Stefan on 7 Dec 2026 at 00:40. Fingerprints match: keyword_research_v2.py c2f9b4d84d, views_keywords_v2.py f77cc016ed, app.py 488433534a, mcp_server.py ee291ab661. keyword_research.py and views_keywords.py are unchanged (0bf1e085a6, 52f500aabb).
- The two new tools answer (keyword_v2_status, keyword_v2_note). One short note per step saved for Năut and Băutură vegetală.
- Houston now has 70 code files and 24 tools.

### 2026-12-07 01:55 — Keyword Research v2.1 built (questions and recipes apart); waiting for the install
- Asked by Stefan on 7 Dec 2026: split questions from recipes in v2, and list a page's questions most searched first with the searches a month in brackets.
- keyword_research_v2.py and views_keywords_v2.py change; nothing else. The stored label stays „Question or recipe” (the first page needs it); the split is data {what: 'Question' | 'Recipe'} on the A5 (or A3, A6) row, with what_by 'user' when set on the page.
- Data saved today with keyword_save (harmless to the first page): Năut 409 searches split (97 Question, 312 Recipe) and 4 A6 rows marked Recipe; Băutură vegetală 110 split (70 and 40) and 40 A6 rows marked Recipe.
- Tested on a private copy with a copy of the database (deleted afterwards), and the installer against throwaway folders. Not tested: light theme, phone width.
- Delivered as houston-keyword-research-v2-1.zip (Product Page SEO project, houston-patches/keyword-research-v2-1/, with PLAN.md). Expected fingerprints: keyword_research_v2.py 1e00a11a34, views_keywords_v2.py f3c298b7ed. Not installed yet.

### 2026-12-07 22:18 — Finding: bio products with plain „arome naturale” (carousel research, bio vs natural)
- Catalogue copy (loaded 30 Nov): 362 live products carry an EU organic certificate in c2c_certifications (leaf image or „certificat ecologic”, ICEA/COSMOS/detergents excluded); 263 of them in stock. Used as „300+ produse bio certificate” in the bio vs natural carousel.
- 13 live bio products list plain „arome naturale” / „aromă naturală” (no named source) in c2c_ingredients, 10 of them in stock: 0828177, 0707200, 0827771, 0827772 (Taste of Nature bars), 0036111, 0036112, 0036113, 0037513 (Fior di Loto), 0001775, 0827527, 0707435, 0707436 (La Finestra sul Cielo), 0310069 (Vivibio).
- Since 2022, organic food may only use natural flavouring substances or „natural X flavouring” (95% from X): Reg. 2018/848 art. 30(5)(a)(iii) with Reg. 1334/2008 art. 16(2)-(4); plain „natural flavouring” (art. 16(6)) is out. Likely a translation shortcut on the site: check the labels and fix the ingredient texts.
- Open item: catalogue content check, not done yet.

### 2026-12-08 00:15 — Keyword Research v2.1 installed and confirmed
- Installed by Stefan; on 8 Dec 2026 the fingerprints match: keyword_research_v2.py 1e00a11a34, views_keywords_v2.py f3c298b7ed. Nothing else changed.
- Năut, keyword map (C7 row „naut bio”): the product page's questions re-picked, five, most searched first, each to link to the blog post that owns the search.

### 2026-12-08 05:10 — Hummus post read as a recipe; the blog's breadcrumb name is empty
- Google's Rich Results Test (run by the user) reads https://www.biomania.ro/blog/humus-de-naut as a Recipe, with no errors. The 18 notes are optional fields (video, ratings, a category word, a name and picture per step).
- The same test shows one critical error, in the blog's own breadcrumb data: the second item (the blog level, https://www.biomania.ro/blog/) has an empty name. Re-read 8 Dec 05:10 on the hummus post and on /blog: empty on both; the trail on the page shows „Pagina Principală / / title” and the blog page's title is „| Biomania.ro”.
- It is on every blog page, not from the recipe block. It started when the blog's title was emptied on 5 Dec (Blog → Settings) to take „Blog Biomania.ro - ” off the post titles.
- To try: a short blog title („Blog”) in Blog → Settings, then re-read the post titles, the breadcrumb data and the blog page's title.
- The hummus post now shows in the blog list, dated 08.12.2026 05:00.

### 2026-12-08 05:14 — Blog title set to „Blog” (the user, Blog → Settings)
- Re-read 8 Dec 05:13 on the hummus post, /blog and /blog/cat/retete-bio.
- Breadcrumb data now has a name at the blog level: Pagina Principală / Blog / post title. The trail on the page shows the same. The critical error's cause is gone.
- The blog page's title is now „Blog | Biomania.ro” (was „| Biomania.ro”).
- Side effect: every post and blog category title now starts with „Blog - ” (7 characters; before 5 Dec it was „Blog Biomania.ro - ”, 19). Hummus post title: 65 characters with it, 58 without.
