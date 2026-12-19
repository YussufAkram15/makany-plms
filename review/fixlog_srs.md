# SRS fix log (R1 v1.1 → v1.2), 18 Dec 2026

The edits are in `DB_project_handoff/plms/r1/build/` (`content.js`, `build.js`, `config.json`). The PDF was rebuilt with `make.sh` (two-pass).
Output: `plms/r1/SRS_v1.2.pdf` and `.docx`, 17 pages. The v1.1 files are kept.

How it was checked, for every row below:
- `pdftotext -layout` of the PDF, then grep.
- Pages rendered with pdftoppm and looked at:
  - final build: pp. 5, 11, 13, 15 and 16. Page 16's ℱ glyph prints, because NotoSans was substituted.
  - the build before the last column-width tweaks (§3 table widths, rule-table widths, §10 widths): pp. 1, 2, 4, 10, 12, 14 and 17. Those tweaks only change wrapping.
- The TOC check from `make.sh --check` prints `pages 17 ok`.
- build.js now has three hard checks that stop the build on any mismatch:
  - the §6 table list equals the 78 entity names in model.json;
  - the §6 rule table has IDs R01–R23, and each row's source and trigger equal model.json `rules`;
  - the arc table has 12 rows, which equals the arc count in model.json.
- Stale-string grep on the PDF finds nothing. It searched (case-insensitive, whole word): `(min, max)`, `pending`, `yet`, `draft`, `74`, `is_24h`, `11 December`, `Top 10`, `FETCH FIRST`, `one cached`, and the old "kiosk, cashier or app".
- Numbers found in the PDF all match `review/counts.json`: 78 tables, 433 columns, 132 FKs, 71 entity types, 121 relationship types, 4 weak, 3 M:N, 4 multivalued, 16 derived, 11 composite PKs, 12 arcs, 23 rules (§6 intro, §6 bullets, BR-05, the §6 table headers).

| ID | Change | Verified |
|---|---|---|
| V-02, V-88 | Cover: the 6 rows keep blank name, ID and lab cells (no data yet; config fields stay ""). The new line "Approved team of six: TA ____, date ____" is always printed and is filled from the new `config.ta` and `config.ta_date`. The old line "Group of six members, approved by the course TA." was removed. A-4 points to the cover. | p1 render |
| V-03 | build.js cover table has a Role column. Row 1 prints **Team Leader** in bold from config. C-2 now says "a table of the team leader and the team members (name, student ID, lab)". | p1, p4 render |
| V-04 | The §11 "ERD notation" row is rewritten: Chen/Elmasri; 1/N/M on each line; double line = total, single line = partial; keys underlined; weak entity drawn as a double rectangle with a dashed partial key and a double diamond; multivalued attribute as a double oval; derived attribute as a dashed oval; composite attribute with its components; role names on recursive relationships only; DEVICE drawn with a "d" circle and subset marks (EER, Elmasri ch. 4). | p17 render; grep "(min, max)" = 0 |
| V-26 | §6 bullet: the 11 composite PKs are explained per mapping step. Step 2: 4 weak tables, owner key + partial key. Step 5: 3 M:N tables, both FKs. Step 6: 4 multivalued tables, owner key + value. Every table is named. The tables were checked against model.json PK columns. | p12 render |
| V-27, GAP-02 | BR-04 lists exactly the 10 snapshots. BR-05 now reads "Two cached values ... PARKING_SPACE.space_status and DEVICE.parking_lot_id". | p9 text |
| GAP-03 | BR-05 lists the same 16 derived attributes as er_conceptual.json `derived`, plus the previous space status computed with LAG(). | p9 text vs er_conceptual.json |
| V-10, GAP-04 | FR-46: the reservation is for a customer's vehicle, with the plate given at booking. The quoted price applies the vehicle-type and space-type multipliers. A new §11 row is "Reservation vehicle". The Reservation definition in §1.3 says "a given vehicle". | text |
| V-11 | New BR-17: a generic "Unknown <type>" model for each vehicle type. FR-31 points to it. | p10 render |
| V-24 | FR-30 and BR-12: the monthly fee is billed as an invoice line on the corporate account's invoice. The quota counts the account's active permits in that lot. FR-55 adds "one month of a corporate allocation". New §11 row "Corporate billing". | text |
| GAP-07 | BR-12: allocation periods of one account in one lot don't overlap (R11). | text |
| V-22 | §1.2 now says "reservations for premium or monthly parking". §1.3 defines premium parking. The §10 row adds FR-09 and SPACE_TYPE. A sentence after the §10 table explains premium. | p3, p17 |
| V-21, GAP-05 | §3: the merchant and the corporate account manager rows say who acts for them (the finance officer records and issues; the cashier redeems vouchers). Operator management = head-office MANAGER (no lot) + ANALYST. FR-26: merchants and corporate managers have no login. New table in §8: stakeholder → login → EMPLOYEE.job_role (all 9 values, ATTENDANT and VALET included) → Oracle role → kind of user (L2). ATTENDANT and VALET → ROLE_CASHIER, and ROLE_CASHIER now lists valet requests, vouchers and overrides. ROLE_MANAGER pricing rights are explicit (which tables; own lot vs all lots). ROLE_FINANCE adds corporate accounts and allocations, merchants, vouchers and tax. | p15 render |
| V-20 | §1.2 now says "a desktop GUI for staff and customers". §2.1 now says "at a kiosk, at the cashier, or in the app (the customer screens of the GUI)". "App" is defined in §1.3. | p3, p4 |
| V-25 | BR-13 gives the partial-peak formula: block price after the holiday factor × surcharge_pct/100 × peak minutes ÷ block minutes, with several peaks added. Worked example 1 now shows the formula (180/180) and still totals 141.08. New worked example 2 (60 of 180 minutes in peak) totals 132.53. | arithmetic re-done: 112.50×0.1×60/180 = 3.75; 116.25×1.14 = 132.525 → 132.53 |
| V-43 | BR-01 step 4 is now "Event test, done once for the whole stay before any block is priced". BR-13 says "steps 2, 3, 5 and 6 ... for each block" and puts the event test once, before the blocks. New worked example 3 (event, 150.00 once): total 171.00. Step 8 now says "rounded half up (as Oracle ROUND does)", so 17.325 and 132.525 round the same way by hand. | p9–10 |
| V-42 | FR-52 adds the payment method (cash, card, wallet). Report 15 is "each REFUND joined to its PAYMENT's method". | text |
| V-23 | FR-05: demand_level is an analytics label (Low/Medium/High) used by report 16. It doesn't change the price. §10 "Optimize" row adds FR-05 and DISTRICT. | text |
| V-12 | FR-07: open 24 h = 0 to 1440, and a closed day has no row. §6 bullet: no 24-hour flag. | grep is_24h = 0 |
| V-50 | Report 6 is now "Busiest lot(s): the lot(s) with the highest number of sessions" (GROUP BY, COUNT, MAX subquery, JOIN). The §9 intro no longer claims τ. It says RA has no sort, so ORDER BY is presentation only. Operators are as taught (ℱ, outer joins, division). | grep "Top 10", "FETCH FIRST" = 0 |
| V-45 | Report 16: average occupancy over the last 30 days below 40 %, shown with the district demand level. The suggestion is to lower the lot's current tariff-rule prices by 10 %, as a suggestion only. | text |
| CX-01, V-49 | §6 has a new table "Rules enforced by triggers or the application (23)", R01–R23, with the rule, source and trigger. It is checked against model.json `rules` at build time. | build check + p13–14 render |
| V-48, GAP-08 | §6 has a new table "Exclusive choices (12 CHECK constraints)" with all 12 arcs from model.json and the CASE pattern (=1, <=1, >=1). FR-62 now says "exactly one of". BR-03 points to the table. | build check + p13 render |
| V-52 | §5.2 adds Available → Blocked and Available → Out of service for spaces. Ticket: after a normal exit the session closes and the status stays Active. Every space change is logged. | p11 render |
| V-44 | "Real time" is defined in §1.3: the same transaction, by trigger, plus a scheduled job for clock-driven changes (matches R19). The §11 rows "Performance" (placeholder) and "Optional extras: None" are removed. | grep "yet" = 0 |
| V-37 | FR-01 adds the registration country. FR-22 adds "linked to the session it affects, if any". FR-41 adds the ticket status (Active, Void). FR-24 adds the job role. | text |
| V-41 | New A-5: the space is known at entry, either assigned by the attendant or the first sensor reading. | p4 render |
| V-28 | New BR-21: the entry gate isn't recorded. FR-40 points to it. | p11 |
| V-31 | New BR-19: the notification recipient rule (taken from the NOTIFICATION note in model.json). FR-62 points to it. | p11 |
| GAP-06 | New BR-18: cash refunds are paid at the drawer that took the payment, and expected balance = opening + cash payments − cash refunds. Report 14 and FR-56 point to it. | p11 |
| CX-04 | New BR-20: sensors can be moved, and the log keeps the space at the event. A trigger checks the sensor's current space. A row with no sensor = a manual change. FR-16 points to it. | p11 |
| V-46 | §1.3 defines Operator as an operating company: country companies report to a head office (Egypt). FR-01 says "operators (operating companies)". | p3 |
| V-47 | config.json: version 1.2, date 21 December 2026. The footer and cover take them from config. Output is SRS_v1.2.pdf/.docx. | footer grep |
| V-51 | The §6 table column is headed "Tables". The intro reads "71 entity types (4 of them weak) + 3 M:N tables + 4 multivalued tables = 78", plus 121 relationship types, 433 columns and 132 FKs. | p12 render |
| V-53 | FR-12: every status change, by a sensor or by staff, "with ... the source sensor, if any". The §6 bullet now reads "Every space status change ... is a row of SPACE_OCCUPANCY_LOG". | text |
| V-54 | NFR-01 now reads "CHECK ... on every column with a restricted domain" and names the snapshot and cache exceptions. NFR-04 now reads "lot's local time (plain TIMESTAMP/DATE); CITY holds the time-zone name". NFR-05 defines the 8 core tables, and FR-69 points to NFR-05. | p14 render |
| V-55 | §2.2 is renamed "Business requirements (objectives)". Each §3 row has a "Needs: ..." phrase, and the column is "Description and needs". | p4 render, TOC |
| V-56 | BR-16: Booked only when the booking payment has an Approved transaction. Without it, the reservation isn't Booked and doesn't hold the space. A cancellation after the start time (in the grace period) is treated as a no-show and not refunded. The §5.2 Reservation row matches. No new state was invented. | p10–11 |
| V-57 | The References add Elmasri & Navathe, Fundamentals of Database Systems (Pearson), and the course lectures and labs. | p3 |
| V-59 | FR-49 adds the start date and end date. FR-51 adds the plan capacity (maximum active permits). | text |
| V-60 | FR-54: "a coupon or a discount (never both)", with the base amount, discount value and tax amount. | text |
| Other | FR-02: a country may exist before any city. FR-53: the transaction amount is sent to the gateway. FR-63: the key of the changed row is recorded. The §6 AUDIT_LOG bullet covers record_id + record_key2. A blank last page (the trailing gap after the final table) was fixed in build.js. | render (17 pp) |

## Open / not fixed
1. **Cover data**: names, student IDs, lab, TA name and approval date are still blank, by instruction. To fill them, edit `r1/build/config.json` (`members[].name/id`, `lab`, `ta`, `ta_date`) and rerun `make.sh`. Nothing else needs to change.
2. **Rule sources in model.json look wrong** (for the model owner). The SRS copies them exactly, because the build check forces SRS = model.json, and R3 prints the same list:
   - R06 cites FR-41 (the ticket). It should probably be FR-40, FR-50.
   - R07 cites FR-48 (no-show). It should probably be FR-40, FR-46.

   If model.json is corrected, update the same two cells in `content.js` (§6 rule table), or the SRS build stops with "rule row R0x differs from model.json". This keeps the SRS and R3 in step.
3. **BR-09** ("only one of a permit's vehicles may be inside at a time") has no entry in the 23-rule register in model.json. It needs a trigger (for example TRG_PERMIT_ONE_INSIDE) added to model.json `rules`, or the sentence dropped from BR-09. It is left unchanged here because the register is model-owned.
4. `R1_changes_v1.1.md` (not owned) wasn't updated. This log is the v1.2 change list.
5. `make.sh` rewrites `config.json` `pages` and `headings.json` on every build. That is expected.
