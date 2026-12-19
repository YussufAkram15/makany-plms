> Superseded (19 Dec 2026): see CLAUDE.md section 3 and review/swarm/ for the current state.

# PLMS pre-print review: final report

**Updated 18 Dec 2026** after the R1–R3 fixes. Original review: `review/verified.md` (17 Dec 2026), checked the same day against the course lectures and labs (`/home/yussuf/Desktop/database/lec/`, summarized in `rules/`). Rules are the spec, the lectures and labs (cited as L# / Lab# with the page) and Elmasri & Navathe where the course is silent.

How to read this file: **Status after the fixes** (below) gives the outcome of every row. **Confirmed errors** after it keeps the findings exactly as found on 17 Dec, so the evidence stays on record. Row numbers are the same in both.

## Verdict, 18 Dec 2026

**R1–R3 are ready for the team's revision. They are not ready to print.** Of the 82 rows, 74 are fixed, 5 partly fixed, 1 open, 1 is a question only the TA can settle and 1 is not started.

What is still between now and the printer:
1. **Cover page** (V-02): names, IDs, lab, leader, TA name and date are blank.
2. **ERD page 1** (V-07): still dense. The group map is an alternative; the TA's answer to question 13 decides which page is printed.
3. **Print-size check** (V-08, V-09): PAYMENT on p10 and the role labels BRANCH_OF (p2) and REPLACES (p9) have not been looked at in print resolution.
4. **R3 §6.4**: read the whole per-table table once against SRS v1.2. A few notes are design statements, not enforced rules (for example that a permit's start date does not determine its end date).
5. **GAP-01**: the DDL, data dictionary, sample data, all of R4 and the bonus are not built. The spec grades them. They come next.

What changed on 18 Dec, in short: model v2 (78 tables, 433 columns, 132 FKs, 24 rules, 6 indexes; `review/counts.json` is the single source of numbers), SRS v1.2 (17 pp), ERD (12 A3 pp), R3 report (A4) and mapping diagram (12 A3 pp). Fix logs: `fixlog_srs.md`, `fixlog_erd.md`, `fixlog_r3.md`. A cross-document check found every count, rule ID and trigger name consistent and no stale text. The SRS build now stops if its rule table, table list or arc table differs from `model.json`.

Two model corrections made while fixing the SRS: R06 and R07 now cite the right requirements (FR-40, FR-50 and FR-40, FR-46), and BR-09 (one permit vehicle inside at a time) has its own rule, R24 TRG_PERMIT_ONE_INSIDE.

## Status after the fixes

Fixed = changed and checked (text search, render, or script). Partly fixed = changed, with a stated remainder.

| # | ID | Status | What was done / what remains |
|---|---|---|---|
| 1 | GAP-01 | Not started | No DDL, data dictionary, R4 report or bonus file exists yet. The model they are built from is now settled (78 tables, 433 columns, 132 FKs, 24 rules, 6 indexes). Oracle, SQL Developer, SQLcl, oracledb and customtkinter are installed. |
| 2 | V-01 | Fixed | DEVICE → d → 4 subclasses, single lines, subset marks, device_kind on the line, EER note. Checked on a render of p4. p1 shows the same. |
| 3 | V-04 | Fixed | SRS §11 rewritten for the 1/N notation. No (min, max) text left in the PDF. |
| 4 | V-05 | Fixed | R3 §6.4 checks all 78 relations: PK, other candidate keys, non-key FDs, 1NF/2NF/3NF, note. 2NF tested on every candidate key, general 3NF definition (L6 p37, p41). First ~25 rows read; the whole table has not been read by a person. |
| 5 | V-02 | Open | Cover names, student IDs, lab, leader, TA name and approval date are still blank. Fill r1/build/config.json and rerun r1/build/make.sh. |
| 6 | V-03 | Fixed | Cover table has a Role column that prints Team Leader. Shows a name once config.json has one. |
| 7 | V-12 | Fixed | is_24h dropped. 24 h is stored as open 0, close 1440. "All 78 in 3NF" now holds, with snapshots and 2 caches listed. |
| 8 | V-08 | Partly fixed | p10: lines spread over 3 sides (attributes take the left), each with its own label. Checked at 220 dpi. Accepted, not perfect. |
| 9 | V-09 | Partly fixed | SUPERVISES (p5) fixed: roles on different sides, labels beside lines. BRANCH_OF (p2) and REPLACES (p9) checked at low resolution only. |
| 10 | V-06 | Fixed | Ratio and role labels removed from p1, with a note. p1 is still dense (see V-07). |
| 11 | V-07 | Partly fixed | Near-parallel pairs fell from 18 to 3; about 83 lines still pass behind unrelated boxes on p1. A group map (r2/plms_erd_group_map_A3.pdf) is built as an alternative and sits beside p1 in plms_erd_overview_options_A3.pdf for the TA. |
| 12 | V-10 | Fixed | RESERVATION.vehicle_id NOT NULL FK → VEHICLE (BOOKED_FOR). FR-46 updated. |
| 13 | GAP-04 | Fixed | Follows from V-10: reservation revenue can be split by vehicle type. |
| 14 | V-11 | Fixed | BR-17: one generic "Unknown <type>" model per vehicle type. FR-31 points to it. |
| 15 | V-18 | Fixed | Disjointness enforced by trigger TRG_DEVICE_SUBTYPE (R16); stated in R3. |
| 16 | V-17 | Fixed | The six prose CHECKs and the other arcs are CASE-sum CHECKs in model.json (12 arcs: 8 exactly one, 3 at most one, 1 at least one). No prose left. |
| 17 | L-01 | TA question | Defence strengthened in R3 step 4 (L5 p14/p16, Elmasri step 4, Lab 4's NULL-avoidance and the cost of the extra tables). Still a TA question. |
| 18 | V-61 | Fixed | on_delete on every FK: 12 CASCADE (4 weak owners, 4 multivalued owners, 4 DEVICE subclasses), 120 NO ACTION. R3 has a delete-policy section (L4 p38). |
| 19 | V-15 | Fixed | Step 4 counts: 100 non-recursive 1:N, 69 total, 31 partial, computed from model.json. |
| 20 | V-13 | Fixed | "16 derived attributes on 15 entity types" everywhere. |
| 21 | V-14 | Fixed | The "74 tables" sentence is deleted. |
| 22 | V-19 | Fixed | AUDIT_LOG gets record_key2, two atomic key columns (a packed string would break 1NF). |
| 23 | V-26 | Fixed | SRS §6 explains the 11 composite PKs per mapping step and names every table. |
| 24 | V-27 | Fixed | BR-04 lists the 10 snapshots; BR-05 names the 2 caches. Matches R3 §6.3. |
| 25 | V-24 | Fixed | INVOICE_LINE.corporate_allocation_id added (arc is exactly one of 4). FR-30/BR-12 define billing and the quota. |
| 26 | V-22 | Fixed | "Premium" restored in §1.2, defined in §1.3, traced to FR-09. |
| 27 | V-21 | Fixed | §3 and §8: who acts for merchants and corporate managers, plus a stakeholder → login → Oracle role table. |
| 28 | V-20 | Fixed | Scope "staff and customers"; "app" defined as the GUI. |
| 29 | V-25 | Fixed | BR-13 has the partial-peak formula and a second worked example (132.53). |
| 30 | V-23 | Fixed | demand_level is an analytics label used by report 16, not a price input. |
| 31 | V-28 | Fixed | BR-21: the entry gate is not recorded. |
| 32 | V-29 | Fixed | Single-attribute candidate keys underlined on the ERD, with a legend line. |
| 33 | V-30 | Fixed | Subtitle reworded. |
| 34 | V-31 | Fixed | BR-19 defines the notification recipient. |
| 35 | V-32 | Fixed | HAS_CITY: COUNTRY side partial. Other 1-side totals are in the rule register. |
| 36 | V-33 | Fixed | Weak/strong rule quoted from L3 p33 in R3. |
| 37 | V-34 | Fixed | Legend rebuilt with correct samples, ⊂, shaded diamond and grey box. |
| 38 | V-38 | Fixed | Group titles drawn last, not covered. |
| 39 | V-39 | Fixed | DETECTS now hangs on SENSOR; SPACE_OCCUPANCY_LOG.device_id FK → SENSOR. |
| 40 | V-40 | Fixed | Group pages scaled to fill A3. |
| 41 | V-41 | Fixed | Assumption A-5: the space is known at entry. |
| 42 | V-37 | Fixed | FR-01, FR-22, FR-41, FR-24 extended; RUNS re-traced. |
| 43 | V-35 | Fixed | er_conceptual.json has a specializations entry; device_kind is written on the DEVICE → d line. |
| 44 | V-36 | Partly fixed | er_conceptual.json says "1N". The column names in relationships.csv still use the min..max wording (not printed). |
| 45 | V-62 | Fixed | R3 §5.1 prints all 12 arc CHECKs; the ERD legend and SRS §6 point to it. |
| 46 | GAP-08 | Fixed | One list of 12 arcs in R3 and SRS §6. |
| 47 | V-63 | Fixed | identifying flag set on the 4 identifying relationships. |
| 48 | V-64 | Fixed | Gone with is_24h; open_minute and close_minute are NOT NULL. |
| 49 | V-65 | Fixed | Rule register R01–R24, each with a trigger name, in SRS §6 and R3 §5.2. |
| 50 | V-66 | Partly fixed | The 6 function-based unique indexes are defined in model.json and listed in R3. They exist in Oracle only after the DDL is written. |
| 51 | V-67 | Fixed | R3 header is the hand-in header, the internal TA section is removed, A4 pages. |
| 52 | V-68 | Fixed | Mapping A3: lanes spread, arrows coloured and labelled. 78 relations, 132 arrows. |
| 53 | V-69 | Fixed | R3 §6.3 gives the reason for tax_amount. |
| 54 | V-70 | Fixed | R3 §6.3 reworded for tariff_id. |
| 55 | V-71 | Fixed | PAYMENT_TRANSACTION.amount is listed as a gateway snapshot. |
| 56 | V-72 | Fixed | Worked examples use iso_code and the real column names. |
| 57 | L-02 | Fixed | Worked examples follow the Lecture 7 format. |
| 58 | V-89 | Fixed | Citations corrected; one Low row. |
| 59 | GAP-02 | Fixed | BR-04/BR-05 match R3 §6.3. |
| 60 | GAP-03 | Fixed | BR-05 lists the same 16 derived attributes as the ERD. |
| 61 | GAP-05 | Fixed | Stakeholder → job role → Oracle role table in SRS §8 (ATTENDANT and VALET included). |
| 62 | GAP-06 | Fixed | BR-18: cash refunds are paid at the drawer that took the payment. |
| 63 | GAP-07 | Fixed | BR-12 and rule R11: allocation periods of one account in one lot do not overlap. |
| 64 | V-42 | Fixed | FR-52 adds the payment method; report 15 joins refunds to their payment. |
| 65 | V-43 | Fixed | BR-13/BR-14: the event is tested once, before the blocks; worked example 3 added. |
| 66 | V-44 | Fixed | "Real time" defined; placeholder rows removed. |
| 67 | V-45 | Fixed | Report 16: occupancy under 40 % over 30 days, suggest a 10 % price cut. |
| 68 | V-46 | Fixed | Operator redefined as an operating company under a head office. |
| 69 | V-47 | Fixed | Version 1.2, date 21 December 2026. |
| 70 | V-48 | Fixed | All 12 arcs listed; FR-62 says "exactly one of". |
| 71 | V-49 | Fixed | §6 rule register extended to all cross-row rules. |
| 72 | V-50 | Fixed | Report 6 is now "busiest lot(s)" (ℱ MAX + join); no top-N needed. |
| 73 | V-51 | Fixed | Column headed "Tables"; intro explains 71 + 3 + 4 = 78. |
| 74 | V-52 | Fixed | §5.2 lifecycles completed. |
| 75 | V-53 | Fixed | FR-12 says "source sensor, if any". |
| 76 | V-54 | Fixed | NFR-01, NFR-04 reworded; NFR-05 defines the core tables. |
| 77 | V-55 | Fixed | §2.2 renamed; each stakeholder row has a needs phrase. |
| 78 | V-56 | Fixed | BR-16: Booked only with an Approved transaction; late cancellation counts as a no-show. |
| 79 | V-57 | Fixed | Elmasri & Navathe added to the references. |
| 80 | V-59 | Fixed | FR-49 and FR-51 add the dates and the capacity. |
| 81 | V-60 | Fixed | FR-54: a coupon or a discount, never both. |
| 82 | V-58 | Fixed | make.sh paths now relative to the script. |

**Unverified, still open:** V-88 (no written TA approval of the 6-member team in the files; config.json has no TA name).

**Withdrawn after the lecture check:** V-16 (mapping step numbering). Lab 4 uses the report's numbering.

## What the lecture check changed (17 Dec)
- V-16 withdrawn; V-61 raised to Medium (L4 p38).
- New rows: L-01 (optional relationships against Lab 4's third-table rule) and L-02 (normalization answer format).
- V-89 (lecture citations) checked and kept as one Low row.
- Lecture citations added to V-05, V-09, V-29, V-33, V-50 and the snapshot rows.
- After the Codex review (18 Dec): V-42 and V-43 raised to Medium, V-19's fix changed to two atomic columns, V-17 and V-05 widened; new items CX-01 (rule register), CX-02 (Source column in the data dictionary), CX-03 (one open row per history pair) and CX-04 (sensor-space snapshot rule) went into the plan (`fix_plan.md`).

## Confirmed errors as found on 17 Dec (original findings)

Totals: 83 confirmed items in 82 rows (GAP-09 merged into V-04): 6 High, 24 Medium, 52 Low. Part: R1 = SRS, R2 = ERD, R3 = mapping/normalization report and the model.json DDL source. "ERD pN" = page N of `r2/plms_erd_A3.pdf`. "R3 report" = `r3/PLMS_R3_mapping_normalization.pdf`. The wording below describes the documents *before* the fixes.

### High

| # | ID | Part | Error (evidence) | Fix |
|---|---|---|---|---|
| 1 | GAP-01 | R3, R4, Bonus | No DDL, data dictionary, R4 report or bonus file exists. The spec requires "Document all of your data dictionary", reports with RA and screenshots, and "SQL coding, Screenshots from the database state". | Build R3 from model.json now, folding in V-17, V-18, V-61, V-66 and V-62, then R4 and the bonus. |
| 2 | V-01 (ERDA-01, ERDB-01) | R2 | ERD p4 and p1: the specialization "d" circle touches no line. DEVICE runs straight to EV_CHARGER. The PAYMENT_KIOSK and CAMERA lines are two parallel strokes that print as a double line, which means *total* specialization, but the model is partial. The SENSOR line stops short. The 4 subclasses look like unconnected entities with no key. Note that EER (specialization) isn't taught in any lecture or lab (rules/erd.md §9), so the TA may also ask why it's used. | Fix in `r2/build/chen.py`: one single line DEVICE→d, then four single lines d→subclass with ⊂, no parallel strokes, and FIXES moved out of the cluster. Re-export and check at 300 dpi. Prepare a one-line reason for using EER (four device kinds with different attributes), citing Elmasri ch. 4. |
| 3 | V-04 (+ GAP-09) | R1 | SRS p13 §11: "...weak entities with double lines, and (min, max) constraints with role names on each link". This contradicts the 1/N notation that is drawn and graded. (The non-printed er_conceptual.json `"notation": "minmax"` and the relationships.csv headers say the same; see V-36.) | Rewrite §11 in `r1/build/content.js`: the 1/N ratios, double lines for total participation, underlined key, dashed partial key, double rectangle and double diamond, double oval, dashed oval, d circle, and role names only on recursive relationships. Rebuild. |
| 4 | V-05 (NORM-01) | R3 | R3 report pp7–8: 67 rows give "Single-column key" as the reason under "Why it is 3NF", and no FDs are listed. The report concludes "all 78 relations are in 3NF". A one-column key proves only 2NF; 3NF is about transitive dependencies. L6 Table 14.1 applies the 2NF test only "for relations where primary key contains multiple attributes", and the 3NF test is "no nonkey attribute functionally determined by another nonkey attribute". The claim is also false (V-12). | Rename the column "Non-key FDs checked" and, for each table, state that no non-key → non-key FD holds (or name the snapshot). normalization.md §2 can be the source. Fix V-12 first. |
| 5 | V-02 (SRS-01) | R1 | SRS p1 cover table, rows 1–6: name, student ID and lab are empty. Every field in `r1/build/config.json` (name, id, lab, ta) is `""`. The spec requires a cover table with the team leader and members. | Fill config.json and rebuild (after V-58). |
| 6 | V-03 (SRS-02) | R1 | `r1/build/build.js` line 98 prints only No., name, ID and lab, so the config's `"role": "Team Leader"` never appears. Nothing on the cover shows the leader. | Add a Role column, or put "(Team Leader)" after the name, in build.js line 98. Reword C-2. |

### Medium

| # | ID | Part | Error (evidence) | Fix |
|---|---|---|---|---|
| 7 | V-12 (NORM-02) | R3 | OPERATING_HOURS: the CHECK forces open_minute IS NULL ⇔ is_24h='Y', so open_minute → is_24h, a non-key determinant. This makes the R3 p8 claim "None has a non-key column that determines another" and NFR-01 "schema is in 3NF" false. | Drop is_24h and store a 24-hour day as 0–1440 (this also fixes V-64), or keep it and list it on R3 p6 as a deliberate derived flag. |
| 8 | V-08 (ERDA-04, ERDB-03) | R2 | ERD p10 PAYMENT: "N" is printed over "1" at the SETTLES line and again at the GETS line. SETTLES is really 1:1, but on paper it reads as 1:N. | Spread PAYMENT's 11 connections over all 4 sides, with one label beside each line. |
| 9 | V-09 (ERDA-09, ERDB-19) | R2 | ERD p5 SUPERVISES: both role lines enter EMPLOYEE's top edge, and "Supervisee N" is printed across a line. You can't tell which line is which role. L3 p29: "In ER diagram, need to display role names to distinguish participations." | Attach the two role lines to different sides, with each label beside its own line. Check p1 too. |
| 10 | V-06 (ERDA-02, ERDB-02) | R2 | ERD p1 overview: 241 ratio labels at 3.6–3.8 pt, stacked at the hubs (EMPLOYEE, PAYMENT, PARKING_LOT), so many can't be tied to a line. | Drop the ratios from p1 and say "ratios and participation are on the group pages", or enlarge the hubs and re-route the lines. |
| 11 | V-07 (ERDA-03) | R2 | ERD p1 (the TAX / HOLIDAY / RATES / TARIFF area): unrelated single lines run about 1 mm apart for several cm and look like the true double lines (total participation) beside them. | Re-route p1 so unrelated lines are at least 3 mm apart. |
| 12 | V-10 (ERDA-05) | R2, R3 | RESERVATION has no VEHICLE relationship and model.json has no vehicle_id. The price is paid at booking (FR-46), but BR-01 needs the vehicle-type multiplier (spec F5), and an arriving plate can't be matched to its booking. | Add VEHICLE 1:N RESERVATION (total on the RESERVATION side if a plate is required at booking), or state in the SRS that reservations are priced as a standard car and why. |
| 13 | GAP-04 | R1 ↔ R2 | SRS report 5 and FR-67 ask for "revenue by vehicle type". Reservation revenue (paid at booking) can't be split by vehicle type, because of V-10. | Fixed by V-10, or say that report 5 covers session revenue only. |
| 14 | V-11 (SRS-11, ERDB-07) | R1, R2 | A vehicle's type comes only through VEHICLE.vehicle_model_id NOT NULL (OF_MODEL is total). A walk-in car whose model isn't in the catalogue can't be stored, so no session can open, and the fee needs the type (F5). | Add an SRS rule for a generic model per type (e.g. "Unknown SUV"), or make OF_MODEL partial and add a direct VEHICLE→VEHICLE_TYPE link (then defend it against 3NF). |
| 15 | V-18 (MAP-07) | R3 | DEVICE specialization is "disjoint" (SRS §6, R3 p5), but nothing enforces it. device_kind isn't tied to a subclass, and one device_id can sit in two subclass tables. | Add UNIQUE(device_id, device_kind), give each subclass a fixed-kind column with a composite FK (or use a trigger), and state the method in R3. |
| 16 | V-17 (MAP-01) | R3 | 6 of the 8 exactly-one `checks` in model.json can't run in Oracle. MONTHLY_PERMIT, PAYMENT, INVOICE_LINE and NOTIFICATION are English sentences. MAINTENANCE_TASK and DISCOUNT use `<>` between predicates and end in a `--` comment that would swallow the closing parenthesis. | Replace them with CASE-sum CHECKs (the exact text is in mapping.md §3), or generate them from the `arcs` field. |
| 17 | L-01 (lecture check) | R3 | The schema maps the 30 optional-N 1:N relationships and the both-partial 1:1 relationships with a nullable FK. **Lab 4 p19 ("Many is Optional") makes 3 tables**: a separate relation whose PK is the N side's PK. **Lab 4 p16 ("2 Optional") makes a third table for 1:1.** That is the TA's own mapping lab. The R3 report addresses this:<br>• p3: "Lab 4 allows a third table; we keep the FK on the side that is created later";<br>• p4: "Lab 4 also shows a third table for a partial N side, while Lecture 5 simply uses a nullable FK. We use the nullable FK, because a third table would add 30 tables and a join for every lookup with no gain in correctness".<br>The defence is printed, but it's thin: it doesn't cite where Lecture 5 says this, and "no gain in correctness" ignores the lab's actual reason, which is avoiding NULLs. | Strengthen the p4 paragraph: cite L5 p16 ("the foreign key is added to the table on the 'many' side") and L5 p14 for 1:1, plus Elmasri step 4. Acknowledge that Lab 4's third table avoids NULLs (L6 Guideline 3) and that the trade-off was 30+ extra tables and joins. Every team member must be able to say this. Ask the TA (question 7). |
| 18 | V-61 (MAP-02) | R3 | The R3 report (p3) says the weak FKs get ON DELETE CASCADE, but model.json has no on_delete field at all, so all 130 FKs would get the default. **L4 p38: "One of the above options [RESTRICT, CASCADE, SET NULL] must be specified during database design for each foreign key constraint."** (Raised from Low after the lecture check.) | Add `on_delete` to every FK in model.json and the data dictionary, with a reason. CASCADE on the 4 weak and 4 multivalued owner FKs, RESTRICT on history and money tables, SET NULL where the FK is optional. In Oracle only CASCADE and SET NULL can be written; restrict is the default. |
| 19 | V-15 (MAP-03) | R3 | R3 report p4: "112 non-recursive 1:N ... 82 total ... 30 partial". This contradicts the report's own Appendix A (98 rows). True values: 98 / 68 / 30 (plus 4 identifying ones in step 2). | Correct the sentence in `r2/build/report.py` and rebuild. |
| 20 | V-13 (MAP-04, ERDB-15, NORM-14) | R3 | R3 report says 16 derived attributes on p1 and lists 16 on p5, but p2 says "15 derived attributes". The true count is 16 attributes on 15 entity types. | Make p2 say "16 derived attributes (on 15 entity types)" and use that wording everywhere. |
| 21 | V-14 (MAP-05) | R3 | R3 report p1: "The SRS still says 74 tables..." The SRS says 78 (p10). | Delete the sentence in `report.py` and rebuild. |
| 22 | V-19 (MAP-15, NORM-11) | R1, R3 | AUDIT_LOG.record_id is a single NUMBER(10), but the price tables FR-63 audits ("who changed a price") have composite PKs: TARIFF_RULE, HOLIDAY (with a DATE), VEHICLE_TYPE_RATE, EVENT_ALLOCATION. FR-63 can't be met. | Make record_id a VARCHAR2 that holds the joined key, add a second key column, or narrow FR-63. |
| 23 | V-26 (SRS-14) | R1 | SRS p10 §6 says all 11 composite PKs are "owner key plus the partial key". That's wrong for the 3 M:N tables (both FKs) and the 4 multivalued tables (owner + value), and it contradicts R3 p2. | Rewrite per Elmasri steps 2, 5 and 6, and name the 4 weak entities. |
| 24 | V-27 (SRS-15) | R1 ↔ R3 | SRS BR-04 lists 5 snapshots and BR-05 says "The one cached value is space status". The R3 report p6 lists 8 snapshots and 2 cached columns, and cites BR-04 as its authority. | Add PAYMENT.base_amount, discount_value and tax_amount to BR-04, and make BR-05 say "two cached values: space status and a device's lot". Defend snapshots with Lab 1's model answers ("Price at Order Time — snapshot"; "Total Price — persisted at booking time"). Present the cached columns as **deliberate denormalization**, with the trade-off and the trigger that keeps them right (Assignment Q6.7), not as 3NF. |
| 25 | V-24 (SRS-10) | R1, R3 | CORPORATE_ALLOCATION.monthly_fee is NOT NULL, but neither PAYMENT nor INVOICE_LINE can point to an allocation, so the fee is never recorded as paid (spec F8). The quota unit is defined only in a model note. | Add the allocation to the INVOICE_LINE (and PAYMENT) targets, or state that the fee is billed through permits. Define the quota unit in FR-30 / BR-12. |
| 26 | V-22 (SRS-07) | R1 | The spec says "reservations for premium or monthly parking". SRS §1.2 drops "premium", and §10 traces it to FR-46–51, none of which mentions premium. | Restore "premium" in §1.2, add FR-09 (premium space type) to the §10 row, and add one sentence on how premium works. |
| 27 | V-21 (SRS-06) | R1 | Stakeholders such as Merchant, Corporate account manager and Operator management ("Sets prices") have requirements but no login or role. EMPLOYEE.job_role has 9 values against 7 Oracle roles. | Say who acts for each one (e.g. the cashier enters vouchers), add a pricing role, and map every stakeholder and job_role to a role. |
| 28 | V-20 (SRS-05) | R1 | SRS §1.2 says "a desktop GUI for staff", but FR-69 and §11 say staff *and customers* sign in. §2.1 says "pay ... by kiosk, cashier or app", and "app" is defined nowhere. | Scope: "for staff and customers". Define "app" as the GUI, or remove it. |
| 29 | V-25 (SRS-12) | R1 | BR-13 charges the peak surcharge on "the part of the block's price whose minutes fall inside a peak period", but prices are per band, not per minute, so the rule can't be computed as written. The only example has the whole stay inside the peak. | Define the split (e.g. price × surcharge × peak minutes / block minutes) and add a worked example with a partial peak. |
| 30 | V-23 (SRS-08) | R1 | FR-05 calls demand_level "a pricing tier set by management", but no BR-01 step uses it and no table reads it. | Add it to BR-01 as a multiplier, call it an analytics label used by a named report, or remove it. |

### Low

| # | ID | Part | Error (evidence) | Fix |
|---|---|---|---|---|
| 31 | V-28 (ERDA-06, ERDB-05) | R2 | No GATE link and no issue time on TICKET or PARKING_SESSION. | Add ENTERS_VIA (GATE 1:N PARKING_SESSION), or state that the gate isn't recorded. |
| 32 | V-29 (ERDA-07, ERDB-11, MAP-12) | R2 | Only `<entity>_id` is underlined. 25 single-column UNIQUE keys (ticket_number, iso_code, username...) are drawn as plain ovals. L3 p15 (Elmasri Fig 3.7) underlines **both** keys of CAR (Registration and Vehicle_id). | Underline the candidate keys, or add a legend line: "natural keys are UNIQUE in R3". |
| 33 | V-30 (ERDA-08, ERDB-18) | R2 | ERD pp2–12 subtitle: "drawn on the page of the entity that holds its foreign key". This is false for the M:N relationships, and FKs are a relational idea anyway. | "Each relationship is drawn once, on its group's page; grey boxes are entities from other groups." |
| 34 | V-31 (ERDA-10, ERDB-23) | R2, R3 | NOTIFICATION has no recipient. For violations the owner is ambiguous or missing, because CUSTOMER_VEHICLE is a history table. | Add SENT_TO (CUSTOMER 1:N NOTIFICATION), or define the recipient rule. |
| 35 | V-32 (ERDA-11, ERDB-24, MAP-11) | R2, R3 | Total participation on the 1-side (HAS_CITY, OPENS, HAS_LEVEL, HAS_GATE, HAS_ZONE, HAS_SPACE, HAS_BAND, LISTS, ATTEMPTS, CONTAINS) can't be enforced by an FK, and no trigger is noted. HAS_CITY forces a city for a country used only for foreign plates. | List these as "enforced by application or trigger" in R3, and make COUNTRY partial in HAS_CITY. |
| 36 | V-33 (ERDA-15, ERDB-12) | R2 | PAYMENT_TRANSACTION, MAINTENANCE_LOG and PEAK_PERIOD are as owner-dependent as the 4 weak entities, but they are strong. The R3 report states no rule. L3 p33 gives one: weak = "an entity that does not have a key attribute and that is identification-dependent on another entity type". | Quote L3 p33 in the R3 report: an entity with its own key attribute is strong, so these three are strong because each has its own identifier. Or make them weak, with a partial key. |
| 37 | V-34 (ERDA-17, ERDB-13) | R2 | ERD p1 legend: the weak-entity sample is "CUSTOMER" (a strong entity) and the identifying sample is "BOOKS". Text runs past the frame. There is no key to ⊂, the shaded diamond or the grey boxes. | Use INVOICE_LINE / CONTAINS / line_no as samples, widen the box, and add the missing symbols. |
| 38 | V-38 (ERDA-20) | R2 | ERD p1: group titles H, J, C and D are covered by diamonds or lines. | Move the titles or the diamonds. |
| 39 | V-39 (ERDA-24, ERDB-22) | R2, R3 | DETECTS hangs on DEVICE, so a kiosk can "detect" occupancy. | Attach DETECTS to SENSOR (FK→SENSOR). |
| 40 | V-40 (ERDA-25) | R2 | ERD pp2, 4, 6, 8, 11, 12 have large empty bands, so the text is smaller than it needs to be. | Scale each group drawing to fill the page. |
| 41 | V-41 (SRS-31, ERDB-20) | R1 | OCCUPIES is total (a session needs a space at entry), but the SRS never says how the space is known at the gate. | Add assumption A-5: "the space is assigned at entry". |
| 42 | V-37 (ERDB-21) | R1 ↔ R2 | No FR requires an operator's country (REGISTERED_IN), a session on a gate override, or a ticket status. RUNS is traced to the wrong section. | Add these to FR-01, FR-22 and FR-41, and re-trace RUNS to FR-06. |
| 43 | V-35 (ERDA-18, ERDB-09, MAP-17) | R2 | er_conceptual.json has no specialization entry. On ERD p4, device_kind isn't written on the superclass line, as Elmasri does for an attribute-defined specialization. | Add a `specializations` entry and write device_kind on the DEVICE→d line. |
| 44 | V-36 (ERDA-19, ERDB-10, MAP-16) | R2 | er_conceptual.json says `"notation": "minmax"`, and relationships.csv headers use the opposite (min..max) convention. Not printed. | Regenerate with NOTATION=1N, or don't show these files. |
| 45 | V-62 (MAP-08) | R2 ↔ R3 | The ERD legend says the CHECKs are "listed in R3", and R3 lists none. | Print the 12 arc CHECKs in the R3 data dictionary. |
| 46 | GAP-08 | R1 ↔ R2 ↔ R3 | Exclusive arcs: SRS §6 lists 4 (+1), the legend points to R3, R3 lists 0, model.json has 12. | One list of 12 in the data dictionary, referenced from the SRS and the legend. |
| 47 | V-63 (MAP-09) | R3 | model.json has `identifying:false` on all FKs, but OPENS, HAS_BAND, OBSERVES and CONTAINS are identifying. | Set the flag on those 4. |
| 48 | V-64 (MAP-10) | R3 | The OPERATING_HOURS CHECK accepts is_24h='N' with NULL minutes, because the check evaluates to UNKNOWN. | Add NOT NULL guards, or drop is_24h (V-12). |
| 49 | V-65 (MAP-13, NORM-05) | R3 | 10 facts can be reached two ways (DEVICE lot vs space/gate lot, session tariff vs space zone, reservation space, charging space...), and only some have a noted trigger. | Add a list of cross-table rules to R3 and record each trigger in model.json. |
| 50 | V-66 (MAP-14) | R3 | "One primary per permit" and "one APPROVED per payment" are only notes. As worded, the primary rule also counts removed vehicles. | Write function-based unique indexes, filtered on removed_date IS NULL. |
| 51 | V-67 (MAP-18) | R3 | R3 report header says "Prepared ... for team review". §7 holds internal TA questions. A broken cell reads "phone_numb / er". The page size is US Letter. | New header, remove §7, widen the column, export A4. |
| 52 | V-68 (MAP-20) | R3 | Mapping PDF p10: 23 FK arrows bundled about 1 mm apart, so they can't be traced. | Spread or label the arrows. Spot-check p8 and p10. |
| 53 | V-69 (NORM-03) | R3 | The R3 p6 reason for storing tax_amount ("a tax rate can change later") doesn't fit, because TAX is versioned by valid_from. | Reword (legally rounded amount; TAX rows are read-only once used) and write the FD. |
| 54 | V-70 (NORM-04) | R3 | R3 p6 says the session's tariff_id keeps old amounts correct, but TARIFF_RULE prices can be updated in place under the same id. | Reword: "fixes which tariff applied; the amount is frozen in PAYMENT.base_amount". |
| 55 | V-71 (NORM-08) | R3 | PAYMENT's total is "derived, not stored", but PAYMENT_TRANSACTION.amount stores it for the approved attempt. | Call it the gateway amount snapshot, or add a trigger check. |
| 56 | V-72 (NORM-13) | R3 | R3 p5 worked examples: country_id "EG"/"SA" (it's a NUMBER; EG is the iso_code), customer_name (the table has first/last name), and the INVOICE result is missing columns. | Use iso_code, and mark Example 2 "(simplified)" or show it in full. |
| 57 | L-02 (lecture check) | R3 | The R3 report's normalization section (p5–p8) doesn't follow the answer format the doctor teaches. Lecture 7, the Exercise sheet and Assignment Q8 all go: list the FDs (or draw the dependency diagram with partial/transitive arrows) → for each NF say "not in 2NF since X (**not prime attribute**) is dependent on Y (**prime attribute**)" or "Z (non prime) dependent on W (non prime)" → "divide into R11, R12" → "**The final relations in the normalized form**". | Rewrite the worked examples in that format (rules/normalization.md §7), with a dependency diagram for each one, and end with the final relations. |
| 58 | V-89 (MAP-19, NORM-15) | R3 | Lecture citations in the R3 report, now checked against the course files. "Lab 4 rule" for 1:1 (p3) is correct (Lab 4 p13–p16). "Lab 4 steps 2 and 5" (p2) is correct. "Lab 4 also shows a third table for a partial N side, while Lecture 5 simply uses a nullable FK" (p4) is correct (Lab 4 p19, L5 p16). **"Normalization to 3NF (Lecture 7)" and "Rules used, in Lecture 7 wording" (p5) are wrong**: the definitions are in **Lecture 6** (Table 14.1, p47); Lecture 7 only has exercises. | Change p5 to "Lecture 6 (definitions) and Lecture 7 (exercise format)". Optionally quote Table 14.1's tests. |
| 59 | GAP-02 | R1 ↔ R3 | R3 p6 cites BR-04 for PAYMENT.base_amount and DEVICE.parking_lot_id, but BR-04 and BR-05 don't cover them. | Align BR-04 and BR-05 with R3 p6 (with V-27). |
| 60 | GAP-03 | R1 ↔ R2 | The BR-05 derived list doesn't match the 16 dashed ovals. It adds "previous space status" and leaves out duration_min, total_amount, quota_used, waitlist position and expected_balance. | Make BR-05 list the same 16 (plus "previous status via LAG"). |
| 61 | GAP-05 | R1 ↔ R3 | ATTENDANT and VALET job roles have no Oracle role. Nothing maps stakeholder → job_role → role. This feeds the bonus "user control" item. | Add a mapping table to SRS §8. |
| 62 | GAP-06 | R1 ↔ R3 | Report 14 (drawer variance) can't tie a cash refund to its drawer, because REFUND has no drawer. | Add REFUND.cash_drawer_session_id (nullable), or redefine expected balance. |
| 63 | GAP-07 | R2 ↔ R3 | quota_used can't be derived reliably: no FK from permit to allocation, and allocation periods may overlap. | Add a no-overlap trigger, or an FK from MONTHLY_PERMIT to its allocation. |
| 64 | V-42 (SRS-09) | R1 | FR-52–54 never mention the payment method (the model has it). | Add "with payment method" to FR-52. |
| 65 | V-43 (SRS-13) | R1 | BR-13 "Steps 2 to 6 per block" includes the event step, but BR-14 says the event is charged once per stay. | BR-13: "Steps 2, 3, 5 and 6". Move the event test before step 2. |
| 66 | V-44 (SRS-16) | R1 | §11: "No performance targets yet; they will be added". "Real time" is undefined. | Define real time (same-transaction trigger update) and delete the placeholder rows. |
| 67 | V-45 (SRS-17) | R1 | Report 16, "under-used lots with price suggestions", has no threshold or rule. | Define the threshold and the formula. |
| 68 | V-46 (SRS-18) | R1 | "Operator: The company that owns and runs the parking lots" (singular), but the model has many operators. | Redefine it as an operating company, with country companies under a head office. |
| 69 | V-47 (SRS-19) | R1 | The version date on every page is "11 December 2026". | Update it at the rebuild. |
| 70 | V-48 (SRS-20) | R1 | §6 lists 4 exclusive arcs; model.json has 12. FR-62 doesn't say "exactly one". | List all 12, and say "exactly one of" in FR-62. |
| 71 | V-49 (SRS-21) | R1 | §6 names only BR-06 and BR-08 as trigger rules. BR-07, BR-09, BR-12, FR-44, FR-50 and §5.2 are cross-row rules too. | Extend the §6 list. |
| 72 | V-50 (SRS-22) | R1, R4 | Report 6, "Top 10 busiest lots (FETCH FIRST)", has no relational algebra equivalent, and the spec requires RA for every report. Neither L10 nor the RA lab has a sort or top-N operator. | Write τ plus a note, use a count-based self-join, or replace the report. |
| 73 | V-51 (SRS-23) | R1 | p10 says "71 entity types", then a table headed "Entities" lists 78 rows. | Rename the column "Tables", or mark the 7 non-entity tables. |
| 74 | V-52 (SRS-24) | R1 | §5.2 lifecycles are incomplete: no Available → Blocked / Out of service, and no final ticket state after exit. | Add the transitions. |
| 75 | V-53 (SRS-25) | R1 | FR-12 "status changes with source device" doesn't match §6 "raw sensor readings", and the model allows manual rows. | FR-12: "source device, if any". Say which rows are logged. |
| 76 | V-54 (SRS-26) | R1 | NFR-01 claims a CHECK on every table, which is false. NFR-04 claims timezone-aware timestamps, but the columns are plain TIMESTAMP. "Core tables" is never defined. | Reword NFR-01 and NFR-04, and list the core tables. |
| 77 | V-55 (SRS-27) | R1 | No section is headed "Business Requirements". The stakeholder rows hold only FR ranges. | Rename §2.2 "Business requirements (objectives)" and add a short needs phrase per stakeholder. |
| 78 | V-56 (SRS-29) | R1 | No rule for an unpaid or declined booking, or for cancelling during the grace period. | Add "Booked only with an Approved transaction" and the after-start cancellation rule. |
| 79 | V-57 (SRS-30) | R1 | The references omit Elmasri & Navathe. | Add it. |
| 80 | V-59 (SRS-33) | R1 | FR-49 gives a permit no start or end date, and FR-51 no plan capacity (the model has both, and report 12 needs end_date). | Add them to FR-49 and FR-51. |
| 81 | V-60 (SRS-34) | R1 | FR-54 doesn't state the "coupon or discount, never both" rule that the model enforces. | Add it. |
| 82 | V-58 (SRS-32) | Process | `r1/build/make.sh` lines 4 and 14 hard-code `/mnt/project-files/`, so no SRS fix can be rebuilt until they change. | Fix both paths first. |

**Unverified (not counted):** V-88: no written TA approval of the 6-member team exists in the files, and config.json has no TA name.

**Withdrawn after the lecture check:** V-16 (the R3 report numbers the mapping steps "6 n-ary, 7 unary" and puts multivalued attributes under no step of their own). Lab 4 p5 uses exactly this numbering and covers composite, multivalued and derived attributes inside step 1 (p8–p10). The report follows the TA's lab, so it isn't an error.

## ERD disagreements (erd-a against erd-b)

Only disagreements that ended in a confirmed item are listed. 11 more ended in rejection and are in `verified.md` §2.

| Point | erd-a | erd-b | Ruling |
|---|---|---|---|
| PAYMENT labels, p10 | "Crowded, no wrong values" | SETTLES and GETS print "N over 1" | Both right about different layers: the source values are correct, but the print is wrong. **V-08, Medium.** |
| DEVICE specialization fault | Circle untouched; lines start about 1 mm off | Same, plus the parallel strokes read as a *double* line (total) | erd-b is more complete. **V-01, High.** |
| SUPERVISES role labels | Medium | Low | **Medium** (V-09): L3 p29 requires role names on recursive relationships. |
| Overview readability | 106 of 238 labels near several line ends | 11 nearest-label mismatches; 3.2–3.8 pt | Different metrics, same fault. **V-06, Medium.** |
| False double lines on p1 | Found | Not raised | **Confirmed** (V-07). erd-b missed it. |
| RESERVATION has no VEHICLE | Medium | Not raised | **Confirmed** (V-10). erd-b missed it. |
| NOTIFICATION recipient | Medium, "can be about nothing" | Low | **Low** (V-31). "About nothing" is refuted by the exactly-one arc. |
| Natural keys not underlined | Medium | Low | **Low** (V-29): the surrogate rule is stated in SRS §6. L3 p15 underlines every key, so the fix is still worth doing. |
| Vehicle type only via the model | Low | Medium | **Medium** (V-11). |
| Ticket–gate link | Medium | Medium | Both agree on the gap; lowered to **Low** (V-28) because the spec doesn't require a gate. |
| Cross-group relationships | Must be drawn on both pages | Only the subtitle wording is wrong | erd-b's narrower claim stands (V-30, Low). erd-a's demand is rejected. |
| Participation "must" rules | OCCUPIES, OF_MODEL, ATTEMPTS, HAS_CITY doubtful | OCCUPIES; 1-side totals unenforceable | OF_MODEL → V-11. HAS_CITY and enforcement → V-32. OCCUPIES → SRS assumption only (V-41). ATTEMPTS refuted. |
| json has no specialization | Low | Medium | **Low** (V-35): not printed, and model.json has the ISA FKs. |
| Page scale and empty bands | Found | Not raised | **Confirmed, Low** (V-40). |

Left to the doctor's judgment (TA questions 5, 6 and 4 below): history pairs drawn as strong entities, exclusive arcs without a union type, and the weak/strong rule.

## Questions for the TA

1. **Team size.** The spec says "5 students (no less & no more)", and the team has 6. Must the approval appear on the cover (TA name and date)?
2. **ERD pages.** Is a 12-page A3 ERD (overview + 11 group pages) acceptable for "an A3 hard copy"? If only one sheet is graded, which one? This decides how much the overview fixes (V-06, V-07) matter.
3. **"Premium or monthly".** Must reservations be for premium spaces only, or are general reservations plus a premium space type enough?
4. **Keys in the conceptual ERD.** Are surrogate `<entity>_id` keys acceptable as the underlined key, or must natural keys (plate + country, ISO code) be underlined as well? *Course material:* Lab 1's model answers use "system-generated" IDs. L3 p15 underlines every key attribute. L3 p33 defines weak as "does not have a key attribute", which supports keeping owner-numbered entities with their own id as strong.
5. **History pairs.** Are CUSTOMER_VEHICLE, PERMIT_VEHICLE, EMPLOYEE_SHIFT, CORPORATE_ALLOCATION, WAITLIST and EXCHANGE_RATE acceptable as strong entities with UNIQUE(fk, fk, date), or should they be weak entities or M:N diamonds? *Course material:* Lab 1 Q2 gives an association table its own ID "(optional; the composite of student+course+term can also be used)", so both forms appear in the lab.
6. **Exclusive-or rules and EER.** Is a legend sentence plus CHECK constraints enough, or does the doctor want an EER category (union type) drawn? Is the DEVICE specialization welcome, given that no lecture covers EER?
7. **Optional 1:N and both-partial 1:1 (L-01).** Lab 4 p16 and p19 make a third table when the N side is optional or both 1:1 sides are optional. Lecture 5 p14 and p16 put the FK in the table instead. The schema uses the nullable FK for 30+ relationships. Is that accepted, or is Lab 4's separate relation required? (The step numbering is settled: the report already follows Lab 4.)
8. **Stored values under 3NF.** Are trigger-maintained caches (space_status, DEVICE.parking_lot_id) accepted as deliberate denormalization, and are snapshot amounts next to a versioned FK (PAYMENT.tax_id + tax_amount) accepted? *Course material:* Lab 1 stores "Price at Order Time — snapshot" and "Total Price — persisted at booking time". Assignment Q6.7 discusses when to violate 3NF on purpose.
9. **FD listing.** Must the report list the FDs of all 78 tables, or are worked examples plus a per-table checklist enough?
10. **Bonus "ALL DML".** Must every table have INSERT/UPDATE/DELETE in the GUI, or is a defined set of core tables enough?
11. **R4 relational algebra.** How should a top-N or sorted report be written in RA, given that L10 has no sort operator (τ)? How many reports are expected? *Course material:* ℱ grouping (L10) and the outer joins ⟕⟖⟗ (RA lab) are taught, so those are safe to use.
12. **Stakeholder requirements.** Is a stakeholder table that points to FR IDs enough for "Define Stakeholder and their Requirements"?
13. **Overview page.** The ERD's page 1 draws all 71 entities and 121 relationships and is dense. Which is better for the hard copy: that page, or the group map (11 group boxes with the relationships that cross groups; `r2/plms_erd_overview_options_A3.pdf` shows both)? This also bears on question 2.
