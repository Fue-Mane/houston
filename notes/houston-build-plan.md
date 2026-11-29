# Houston — build plan

> **Status on 4 Nov 2026** (added when this file was recovered from the old Claude account; the body below is unchanged from 22 Oct and is partly out of date — the work log wins where they differ):
>
> - **1 Data health and product list** — done 22 Oct.
> - **2 Channel rules** — done 23 Oct: ten rules (work log, Decisions). Email orders: no tag seen yet.
> - **3 Sales page** — done 23–24 Oct (Total, Website, eMAG, BEBETEI, B2B, People offline). The supplier table was dropped; sales = priced GetVanzariLuna lines of documents that aren't "Not a sale". Mother's Excel check still not done.
> - **4 Ordering, supplier first** — not built. Supplier rule changed 28 Oct: "Order from" = the Magento producer's firm (producer map; Probios and BiotoBio count as Healtion), set by hand per product where needed; last delivery stays only as a Data health check. Being rebuilt in its own chat.
> - **5 Product page** — built as the Product Analysis section (Phases A–C done 31 Oct – 3 Nov; Phase D items 1–3 and Read a page done 4 Nov; Merchant Center build removed). The brief artifact is lost; the work log entries of 30 Oct – 4 Nov are the record.
> - **6 Customers** — not started.
> - **7 Social** — Instagram connected (token, 28 Oct baseline); page delivered 4 Nov but never installed, code lost; being rebuilt in its own chat. TikTok parked.
> - Menu has changed since: Sales and Product Analysis sections exist; the Google section is now Marketing.
> - Lost links: the WinMENTOR validation register artifact and the two skills (rebuildable from `docs/winmentor-*.txt`).


Agreed with Stefan on 22 October 2026. This sets the order in which Houston is built; the older `houston-plan.md`
(12 Oct, steps A to E) had a different order.

**One fresh chat per step.** Each chat starts by reading this file, then the work log (`notes/worklog.md`) and
`list_code_files` through the Houston connection, and ends by logging what it built in the work log.

---

## How Houston is organised

| Menu section | Pages |
|---|---|
| Data | Data health, Product list |
| Catalogue | Products, Bulk edit, Categories, Attributes, Review and push, Change log |
| Stock and orders | Orders, WinMENTOR |
| Google | Search Console, Analytics, Ads |
| Store (later) | On-site search |

New sections come with their steps: Sales (step 3), Customers (step 6), Social (step 7). Where each goes in the
menu is decided in its own step.

---

## Rules every step follows

**Products and data**
- **Active product = enabled on the website.** No exceptions and no "don't reorder" switch. There are no B2B-only
  products.
- **The joined product list is the base for every page.** One row per website product, matched to WinMENTOR's live
  database (BIO2025) by SKU, with the EAN as a cross-check. A website pack written as SKU/N is N of WinMENTOR's
  single.
- **Stock = Depozit central + VANZARI EN-GROS**, newest stock photo.
- **Supplier = whoever delivered last** in WinMENTOR (receptions), not Magento's Producător field.
- **Not sales:** price-0 delivery notes to BEBETEI and Farmacia Tei shops are samples for buyers to test (operator's
  answer). Donations ("Conform contract donatie") aren't sales either. Both still leave the warehouse.
- **SKUs are used exactly as stored, and called SKU** in Houston and in answers.
- **Data health runs after every WinMENTOR update and catalogue load.** Houston fixes nothing itself: a problem
  disappears once it is fixed at the source.

**Changes**
- **Every change to a product goes through Review and push.**
  - Website fields are written to the store when pushed.
  - WinMENTOR fields go to the operator's list (Data health, tab For the operator). Houston never writes to
    WinMENTOR. Each request closes by itself when a later WinMENTOR load shows the new value.

**Screens**
- **Click a product, its window opens.** One click on any cell of a product row opens the product window
  (`product_card.show`). No Open columns.
- **Editable tables have an "Edit in the table" switch.** Off: a click opens the product. On: the cells can be edited.
- **Simple and uncluttered.** Small red and green lights, no animation. Light/dark switch at the bottom of the
  sidebar.
- **Words:** plain English in Houston. Romanian copy: Claude drafts, Stefan approves.

---

## Build order

### 1. Data health and product list — done 22 Oct 2026
- **Data health:** pre-flight checklist of 13 checks (red or green light, count, click a red check to see its
  products), a tab explaining every check, and the operator's list.
- **Product list** (Data): filters (search, problem, last delivered by, warehouse stock), click to open, Edit in
  the table.
- **Product window:** Sales and stock (the Orders window), Google (Search Console and Analytics for the product's
  page), Data checks.
- **Catalogue > Products:** a click opens the product window and moves the attributes editor to that product
  (`apply_click_patch.py`).
- **Still to check:** the "Opened in X s" figure on a first open, to see whether the window is still slow.

### 2. Channel rules
- **Goal:** every sale line gets a channel.
- **Channels:**
  - website;
  - people offline (phone, email);
  - B2B;
  - eMAG, as its own channel at full detail;
  - BEBETEI, as its own channel at full detail.
  
  "Own channel" is a per-customer switch.
- **Known:** each invoice in GetVanzariLuna carries a payment note (field 24, column c23 in Houston).
  - September 2026: RAMBURS SITE 28 and CARD SITE 13 (website); CARD EMAG 112 and RAMBURS EMAG 7 (eMAG);
    OP + shop 211 (B2B); RAMBURS SITE COMANDA TELEFONICA 2 (phone); 2 empty.
  - eMAG is DANTE INTERNATIONAL SA (RO14399840).
- **Open:**
  - how email orders are tagged;
  - what to do with empty notes;
  - how the channel reaches GetVanzariExt's lines (by document).

### 3. Sales page
- **Goal:** sales split by channel first, then by product, brand, supplier and period, with year against year.
- **Open: which list counts as sales.** Either GetVanzariExt (units sold, what Orders uses today) or the priced
  lines of GetVanzariLuna (what Data health uses). Samples and donations are left out either way.
- **Independent check:** one month of Stefan's mother's sales Excel against Houston.
- **Known problem:** eMAG invoice 69928 (19 Oct, 22 products, 1,192 units, 20,586 lei) is in the sales lists, but
  its goods haven't left stock. It is probably an unprocessed invoice. Houston counts it once; watch whether a later
  document takes the goods out.

### 4. Ordering, supplier first
- **Flow:** pick a supplier, then its active products, their sales and stock, a suggested quantity, and the
  supplier's own order form filled in by EAN. An older version of the page exists, use it an inspiration.
- **Open:** what the suggestion is based on: It should use the simple formula, suggest to order 3 x average_past_3_month_sales - current_stock.
  - Samples leave the warehouse but aren't sales. So they dont count towards the sales variable in the suggested quantity formula, but they do lower the stock figures. Same thing with donations, they dont act as sales. Sales are numbered based on price>0 invoices. Check the logic used by the sales files code.

### 5. Product page
The goal of this page is to analyse the performance of each of the product. We should be able to 
compare sales performance, indentify patterns, gaps, 
what in trending in google and how we compare, 
how optimal de SEO is, display data from search console url inspection tool (so when was it last crawled, rich results missingf data like review ), 
how do other competitors display similar products, 
how do other firms that we supply with this product display like bebetei or naturalia etc 
and other tools that we can discuss later. This is the most important page as of all as it should allow to optmise the product pages based on seo& google, gather insight from what is trending in order to push ideas to our content creators and much more. Before implementation let s thoroughly discuss the strategy for this page. There is already a page called prodcuts under catalogue that allows us to inspect and modify attributed in magento. We should also discuss how this new page interacts with that one.
- **Already in the product window:** stock, units sold per month, year against year, stock by warehouse, cost,
  dated stock lines, Google Search, Google Analytics (visits that started on the product's page), data checks.
- **To add:**
  - month against month;
  - the sales forecast (step 4);
  - Google Ads;
  - creator videos (step 7).
- **Data note:** Google Analytics' per-product figures (views, add to cart) stop at 31 Oct 2025 in Houston, so the
  window uses landing-page visits instead. Why they stop hasn't been checked.

### 6. Customers
- **Goal:** individual (non-B2B) customers, for the future newsletter. GDPR applies.
- **Known:** WinMENTOR holds 3,871 customers, with no email column and no customer ID.

### 7. Social
- **When:** once the Instagram and TikTok connection exists.
- **Plan:** the creator trial spec (`houston-creator-trial-spec.md`, 15 Oct).

---

## Open questions for the operator (or Stefan's mother)

1. Is HEALTION Srl now the same company as BV&FdL S.r.L.? Who supplies La Finestra sul Cielo and Isola Bio?
2. Is the website's in-stock flag set by hand, or from WinMENTOR?
3. How are email orders entered and tagged?
4. How and when will eMAG invoice 69928 ship?
5. Which costing method does WinMENTOR use, FIFO or average?
6. The longer question list drafted on 17 Oct (in the work log) is still unsent.

Also wanted: Stefan's mother's sales Excel, to check Houston's sales figures.

---

## Where things are

- **Work log:** `notes/worklog.md`, read and written through the Houston connection.
- **WinMENTOR validation register:** https://claude.ai/artifact/FHB6pT6FQ4e379MXfQiTRv
- **Skills:** `winmentor-docimpserver` and `winmentor-terms`. Upload them in Settings if not done yet.
- **Code:** Claude reads it through the Houston connection, read-only. Run `list_code_files` before changing a file.
