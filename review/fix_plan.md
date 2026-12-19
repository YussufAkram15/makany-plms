> Superseded (19 Dec 2026): see CLAUDE.md section 3 and review/swarm/ for the current state.

# PLMS fix plan (v3)

v3, 18 Dec 2026. Covers:
- all 82 confirmed rows in `review/report.md`;
- every finding in `review/codex review.md` (Codex, 18 Dec), mapped in §A.

Rules: `rules/*.md`. Print by Mon 21 Dec. TA discussion Tue 22 Dec, 10:45.
`review/report.md` is not edited while this plan runs. Its update is batched at the end (§7.4). Pending items for it are listed in §C.

**Tiers:**
- **M** (must): every High and Medium item, plus anything printed that a TA will see.
- **S** (should): Low items that are visible in print.
- **C** (could): files that aren't printed, and process items.
If time runs short, cut C first, then S. Never cut M.

## 0. Defaults this plan assumes
Recommended options, used until Sir says otherwise.

| # | Item | Default | Why |
|---|---|---|---|
| D1 | L-01: optional N side and both-optional 1:1 | Keep nullable FKs. Strengthen the printed defence | L5 p14/p16 + Elmasri step 4. The alternative adds about 37 tables and changes every count |
| D2 | V-01: DEVICE specialization | Keep it, redraw it, label it as an Elmasri ch. 4 extension | The model and mapping are already done; only the drawing is broken |
| D3 | V-10 + GAP-04: reservation without a vehicle | Add RESERVATION.vehicle_id NOT NULL FK → VEHICLE | Fee depends on vehicle type (F5); report 5 needs it |
| D4 | V-11: unknown vehicle model | SRS rule: one generic "Unknown" model per vehicle type | No schema change |
| D5 | V-12: is_24h | Drop it; 24 h is stored as open 0, close 1440 | Fixes V-12 and V-64 |
| D6 | V-06: overview ratios | Remove the ratios from ERD p1, add a note | Ratios stay on the 11 group pages |
| D7 | V-24: corporate fee | Add corporate_allocation_id to the INVOICE_LINE arc | One FK; fee becomes traceable (F8) |
| D8 | V-28: entry gate | SRS note "entry gate not recorded" | Low; the spec doesn't require it |
| D9 | V-31: notification recipient | SRS rule for the recipient | Low; the arc already fixes the subject |
| D10 | V-18: disjointness | Trigger on the 4 subclass tables | No column changes |
| D11 | V-50: report 6, top-10 | Replace with "busiest lot(s)" (ℱ MAX + join) | L10 has no sort operator |
| D12 | GAP-06: refund drawer | SRS rule: refunds are paid at the drawer that took the payment | No model change |
| D13 | CX-04: sensor-space FD | Log space = space at event time (snapshot; sensors can be relocated). Trigger checks it at insert | Answers Codex §4.2 without splitting the table |
| D14 | V-19: audit key | Two atomic columns: record_id NUMBER(10) + record_key2 VARCHAR2(30) NULL | A packed "7\|480" string would break 1NF (L6 p29); Codex §3.2.7 |

Expected counts after the defaults:
- 78 tables.
- **433 columns**: 431, −1 is_24h, +1 reservation.vehicle_id, +1 invoice_line.corporate_allocation_id, +1 audit_log.record_key2.
- **132 FKs**.
- Recount by script in §1.9. Don't type these numbers by hand anywhere.

## 1. Model batch (one pass; everything else depends on it)
**1.1–1.6 Prerequisites, no fixes:**
- Back up `DB_project_handoff/`.
- Fix the `make.sh` paths (V-58, C).
- Install node `docx`, `reportlab` and `python-docx`.
- Baseline rebuild with unchanged sources, to prove the generators reproduce the current PDFs.
- Oracle in Docker.
- Collect the cover data.

**1.7 Edits in `r2/build/model.py`, giving model.json and the CSVs. `chen.py` writes er_conceptual.json.**

| ID | Tier | Change |
|---|---|---|
| V-10, GAP-04 | M | RESERVATION.vehicle_id FK → VEHICLE. New relationship in group H |
| V-12, V-64 | M | Drop OPERATING_HOURS.is_24h. Rewrite the CHECK for 0–1440 |
| V-24 | M | INVOICE_LINE.corporate_allocation_id. The arc becomes exactly one of 4 |
| V-19 (+Codex) | M | AUDIT_LOG: record_id = first PK part; new record_key2 VARCHAR2(30) = second PK part (minute or ISO date). Note lists the PK parts per audited table (D14) |
| V-17 | M | Six prose `checks` → CASE-sum CHECKs (text in `review/mapping.md` §3). The 3 at-most-one arcs and 1 at-least-one arc get their CHECK forms too (Codex §3.2.2) |
| V-61 | M | `on_delete` on every FK, with a reason: CASCADE on the 4 weak + 4 multivalued owner FKs; restrict (default) on money/history rows; SET NULL nowhere unless argued |
| V-18 | M | DEVICE notes: disjointness trigger, and device_kind must match the subclass (D10) |
| CX-01 | M | **Cross-row rule register**, one list in model notes. Each rule gets its trigger name: reservation overlap (BR-06), tariff overlap (BR-08), voucher in the merchant's lot (BR-07), refund total ≤ paid, credential replacement in the same permit, session vehicle on the permit, allocation quota (BR-12) and no overlapping allocations (GAP-07), session/space/tariff/zone agreement, device lot vs space/gate lot, one approved transaction per payment, one primary vehicle per permit, TAX rows read-only once used (V-69). This merges V-49, V-65, V-66, GAP-07 and Codex §3.2.4 |
| CX-03 | S | **History pairs**: at most one *open* row per pair. Function-based unique index on the pair where the row is still open: CUSTOMER_VEHICLE (end_date IS NULL), PERMIT_VEHICLE (removed_date IS NULL), CORPORATE_ALLOCATION (end_date IS NULL), WAITLIST (only one waiting row). EMPLOYEE_SHIFT and EXCHANGE_RATE are dated events with no open interval, so their UNIQUE(…, date) is enough. Note what a repeated pair means (Codex §2.2, history) |
| V-39 + CX-04 | S | SPACE_OCCUPANCY_LOG.device_id FK → SENSOR. The note records the space as a snapshot at event time, with an insert trigger check (D13) |
| V-32 | S | HAS_CITY: COUNTRY side partial. Other 1-side totals are marked "trigger/application" (they go in the CX-01 register) |
| V-63 | C | `identifying: true` on OPENS, HAS_BAND, OBSERVES, CONTAINS |
| V-37 | S | RUNS traced to FR-06 |
| V-35, V-36 | C | er_conceptual.json: a `specializations` entry; regenerate with NOTATION=1N |

1.8 Regenerate everything. Re-run the identifier checks (≤ 30 chars, no reserved words, every FK target exists).
1.9 Recount tables, columns, FKs, relationships, derived attributes and arcs. Write them to `review/counts.json`, the only source of numbers for every document.

## 2. ERD (`r2/build/chen.py`)
| ID | Tier | Change |
|---|---|---|
| V-01 | M | p1 and p4: DEVICE → d circle → 4 subclasses. Single lines, ⊂ marks, no parallel strokes, FIXES moved out. Small note "EER extension (Elmasri ch. 4)" |
| V-08 | M | p10: PAYMENT's 11 lines spread over 4 sides, one label beside each line |
| V-09 | M | p5 (+p1): each SUPERVISES role on its own side, with its name beside its line (L3 p29) |
| V-06 | M | p1: ratio labels removed, note added (D6) |
| V-07 | M | p1: unrelated lines at least 3 mm apart |
| V-10, V-24, V-39, V-12, V-32 | M/S | Draw the 1.7 model changes |
| V-29 | S | Underline the single-attribute candidate keys (L3 p15) |
| V-30 | S | Subtitle: "Each relationship is drawn once, on its group's page; grey boxes are entities from other groups." |
| V-34 | S | Legend: real weak-entity samples; add ⊂, the shaded diamond and the grey box |
| V-35 | S | device_kind written on the DEVICE → d line |
| V-38 | S | p1: group titles not covered |
| V-40 | S | Group pages scaled to fill A3 |

Verify: render every page at 300 dpi and tick `rules/erd.md` §10.

## 3. R3 report and mapping PDF (`r2/build/report.py`, `mapping.py`)
| ID | Tier | Change |
|---|---|---|
| V-05 (+Codex §4.2) | M | pp7–8, a per-table check with columns: PK, other candidate keys, prime attributes, non-key FDs, 1NF/2NF/3NF, note. **2NF is tested against every candidate key, not only the PK** (L6 p37). Use the general 3NF definition (L6 p41). Source: `review/normalization.md` §2, redone on the new model |
| V-12 | M | "all 78 in 3NF" is claimed only after is_24h is gone, with an exception list: snapshots and 2 deliberate caches |
| L-01 | M | p4: cite L5 p14/p16 + Elmasri step 4. Say Lab 4 would use a third table (to avoid NULLs, L6 Guideline 3) and give the trade-off. Don't claim it follows Lab 4 |
| V-61 | M | p3: ON DELETE text matches model.json, citing L4 p38 |
| V-13 | M | p2: "16 derived attributes (on 15 entity types)" |
| V-14 | M | p1: delete the "74 tables" sentence |
| V-15 | M | p4: step 4 counts taken from counts.json |
| V-27, GAP-02 | M | p6: snapshots (Lab 1's "price at order time") vs 2 caches (deliberate denormalization, trigger, Assignment Q6.7). Must match the new SRS BR-04/05 |
| V-18 | M | p5: disjointness enforced by a trigger |
| CX-01 | M | New section "Rules enforced by triggers or application": the register from 1.7 (covers V-65, V-32, Codex §3.2.4–5) |
| V-69, V-70, V-71 | S | Snapshot reasons: tax_amount (legally rounded receipt; TAX rows frozen once used), tariff_id (which tariff applied; the amount is frozen in PAYMENT.base_amount), transaction amount (gateway snapshot) |
| CX-04 | S | p6: the sensor-space snapshot reason (D13) |
| L-02 | S | p5 worked examples in the Lecture 7 format: FDs + dependency diagram → each NF ("not prime … prime") → divided relations → "final relations" |
| V-89 | S | p5: "Lecture 6 (definitions), Lecture 7 (exercise format)" |
| V-33 | S | Weak/strong rule from L3 p33 |
| V-62, GAP-08 | S | One list of all arc CHECKs, which the ERD legend and SRS §6 point to |
| V-72 | S | Examples use iso_code; Example 2 is shown in full or marked "(simplified)" |
| V-67 | S | New header, remove §7, fix the broken cell, A4 |
| V-68 | S | Mapping p10: arrows spread or labelled (`mapping.py`) |

Verify: every number in the report matches counts.json.

## 4. SRS (`r1/build/content.js`, `config.json`, `build.js`)
| ID | Tier | Change |
|---|---|---|
| V-02, V-88 | M | Cover: names, IDs, lab, TA. Approval date in A-4 |
| V-03 | M | build.js line 98: show the leader. Reword C-2 |
| V-04 | M | §11 notation rewritten from the `rules/erd.md` §2 list: role names only on recursive relationships |
| V-26 | M | §6 composite PKs explained per step; name the 4 weak and 4 multivalued tables |
| V-27 | M | BR-04 adds base_amount, discount_value, tax_amount. BR-05: "two cached values: space status and a device's lot" |
| V-10 | M | FR-46: vehicle given at booking (D3) |
| V-11 | M | Rule: generic model per type (D4) |
| V-24 | M | FR-30/BR-12: fee billed by an invoice line; quota = number of active permits issued under the allocation |
| V-22 | M | §1.2 restores "premium". §10 adds FR-09 plus one sentence on how premium works (premium space type + multiplier) |
| V-21, GAP-05 | M | Who acts for merchants and corporate managers (FR-26 logins); a pricing role; a table mapping stakeholder → job_role → Oracle role (ATTENDANT, VALET included) |
| V-20 | M | Scope "staff and customers"; "app" defined as the GUI, or removed |
| V-25 | M | BR-13: formula for partial peak overlap + a worked example |
| V-43 (raised: Codex critical) | M | BR-13/BR-14: event charged once per stay, tested before step 2. Worked example with an event |
| V-42 (raised: Codex critical) | M | FR-52 "with payment method"; report 15 = refunds joined to their payment's method |
| V-23 | M | demand_level: a BR-01 multiplier, or an analytics field with a named report, or removed |
| V-12 | M | Operating hours: 24 h = 0–1440 |
| V-50 | M | §9 report 6 replaced (D11) |
| CX-01, V-49, V-52 | M | §6 rule register (same list as R3); §5.2 lifecycles completed |
| V-44 | S | "Real time" = updated in the same transaction by trigger; delete the placeholder rows |
| V-37, V-41, V-28, V-31, GAP-03, GAP-06, GAP-07 | S | FR traces; A-5 (space assigned at entry); gate not recorded; recipient rule; BR-05 lists the same 16 derived attributes; refund drawer rule; no overlapping allocations |
| CX-04 | S | Rule: sensors can be relocated; the log keeps the space at the event |
| V-48, GAP-08 | S | §6 lists all arcs or points to R3. FR-62 "exactly one of" |
| V-45, V-46, V-51, V-53, V-54, V-55, V-56, V-57, V-59, V-60 | S | One-line fixes as in their report.md rows |
| V-47 | S | Version date at rebuild |

Verify: two-pass `make.sh`; TOC pages correct; the PDF has no "(min, max)", "74", "pending" or "yet".

## 5. Missing deliverables, GAP-01 (starts once 1.9 is done; built only from the settled model)
5.1 **DDL** (M): `r3/build/ddl.py` reads model.json and writes:
- `01_create_tables.sql`;
- `02_constraints.sql`: PK, UNIQUE, CHECK incl. arcs, FK + ON DELETE;
- `03_indexes.sql`: V-66 and CX-03;
- `04_triggers.sql`: the whole CX-01 register, plus space_status, DEVICE lot, disjointness, sensor-space and TAX freeze.
Must run in Oracle with no errors.

5.2 **Sample data** (M): Egyptian names, EGP, enough rows for every report.

5.3 **Data dictionary** (M): every table and column, with type, NULL, key, CHECK, DEFAULT, ON DELETE and description. Plus a **Source column: input / snapshot / cache / derived-in-view** (CX-02: covers Codex §2.2 "status vs derived" and §4.2 "other possible derived values"), and per-table candidate keys and triggers.

5.4 **R4** (M): 16 reports, each with purpose, SQL, RA and a screenshot, covering the `rules/sql.md` §8 checklist. Report 6 replaced; report 16's rule defined (V-45).

5.5 **Bonus** (M):
- Views: per role, for derived attributes, and for reports.
- Synonyms.
- 7 roles with GRANT/REVOKE and a denied-action demo.
- CustomTkinter GUI with INSERT/UPDATE/DELETE/SELECT on about 8 tables, showing constraint errors.

## 6. Order
1. Model batch (1.7–1.9).
2. Then, in parallel: ERD (2), R3 report (3), SRS (4), DDL + dictionary (5.1–5.3).
3. Then R4 + bonus (5.4–5.5).
4. Then the final check (7).

The SRS business-rule text (D3, D4, D7, D12, D13, CX-01) is settled before 1.7, because the model encodes it. This answers Codex §6 ("settle rules first").

## 7. Final check
7.1 Counts in the SRS, ERD p1, R3 report, mapping PDF and data dictionary all equal counts.json. No "(min, max)", "74 tables" or "pending" in any printed file.
7.2 Re-run the review checks on the changed parts: ERD render, mapping completeness script, per-table 3NF, FR-to-ERD trace.
7.3 Defences rehearsed: L-01, EER, snapshots/caches, the 6-member team.
7.4 **Remind Sir:** update `review/report.md` once (§C).

## A. Codex review mapped to this plan
| Codex item | Plan item | Note |
|---|---|---|
| §1.2 GUI scope / app / stakeholder roles | V-20, V-21, GAP-05 | Same |
| §1.2 payment method; demand_level | V-42 (raised to M), V-23 | The data exists (REFUND → PAYMENT.payment_method); only the SRS text was missing |
| §1.2 corporate billing / quota unit | V-24 | Same (D7) |
| §1.2 reservation vehicle, premium | V-10, GAP-04, V-22 | Same (D3) |
| §1.2 partial peak, event per block | V-25, V-43 (raised to M) | Same |
| §1.2 unknown vehicle model | V-11 | Same (D4) |
| §1.2 lifecycle / cross-row rules / real time | CX-01, V-49, V-52, V-44 | The model notes already name triggers for most rules; they're now one register in SRS, R3 and the DDL |
| §1.2 "all 11" composite PKs | V-26 | Same |
| §1.2 snapshot/cache lists | V-27, GAP-02 | Same |
| §1.2 FK delete behaviour | V-61 | Same |
| §1.2 cover, team approval | V-02, V-03, V-88 | Same |
| §1.2 §11 notation | V-04 | Same |
| §2.1 gate / ticket lifecycle | V-28 | Same (D8) |
| §2.1 notification recipient | V-31 | Same (D9) |
| §2.2 DEVICE specialization | V-01, V-18 | Same (D2, D10) |
| §2.2 crowded labels, role labels, parallel lines | V-06, V-07, V-08, V-09 | Same |
| §2.2 session needs space; country needs city | V-41, V-32 | Same |
| §2.2 mixed notation | V-04, V-36 | Same |
| §2.2 candidate keys not underlined | V-29 | Same |
| §2.2 "holds its foreign key" wording | V-30 | Wording fixed. The "show on every page" part stays rejected (verified.md V-30): each relationship appears once on a group page and on p1 |
| §2.2 status vs derived attributes | **CX-02** | verified.md rejected these as errors (V-77: documented caches). Adopted cheaply: a Source column in the data dictionary |
| §2.2 history entities | **CX-03** | Design kept (verified.md V-78, TA question 5). New: at most one open row per pair |
| §2.2 legend, small print | V-34, V-40 | Same |
| §3.1 Lab 4 vs Lecture 5 optional mapping | L-01 | Same (D1) |
| §3.2.1 delete actions | V-61 | Same |
| §3.2.2 Oracle CHECKs, incl. at-most / at-least | V-17 (widened) | Same |
| §3.2.3 disjointness | V-18 | Same |
| §3.2.4 cross-table rules | CX-01, V-65 | Same |
| §3.2.5 1-side totals | V-32 → CX-01 | Same |
| §3.2.6 arcs in DDL, unique indexes | V-62, GAP-08, V-66, 5.1 | Same |
| §3.2.7 audit key | V-19 (D14 changed) | Codex is right that a packed string isn't atomic. Now two columns |
| §4.2 OPERATING_HOURS | V-12 | Same |
| §4.2 PAYMENT.tax_amount | V-69 + CX-01 (TAX freeze) | Same |
| §4.2 PARKING_SESSION.tariff_id | V-70, CX-01 (zone/validity check) | Same |
| §4.2 SPACE_OCCUPANCY_LOG | **CX-04** | verified.md rejected the FD (V-84) when any device could write. Once V-39 limits it to SENSOR the FD could hold, so it's answered by the snapshot rule + trigger (D13) instead of a split |
| §4.2 duplicated FK paths | V-65 → CX-01 | Same |
| §4.2 every candidate key for 2NF; CITY timezone, EVENT_ALLOCATION | V-05 (widened) | Partial dependencies stay rejected (V-85: FR-02 and FR-38 rule them out). The method now tests every candidate key, and the per-table check says why each one passes |
| §4.2 other possible derived values | CX-02 | verified.md rejected them (V-86: SRS defines them as inputs). The Source column states input / snapshot / derived per column |
| §4.2 all-78 inventory | V-05 | Same |
| §5 missing deliverables | GAP-01 → §5 | Same |
| §6 sequence | §6 Order | Rules first, then model, then documents and DDL |

## B. Revision notes
**v1 → v2:**
- Fixed coverage: V-36, V-37, GAP-08.
- Gave every item its own row.
- Moved GAP-01 earlier.
- Batched the model changes.
- Added the baseline rebuild and backup, counts.json, D10–D12, tiers, owners and V-88.
- The report.md update became a single step at the end.

**v2 → v3:**
1. Merged the Codex review (18 Dec). Every Codex item maps to a plan row (§A).
2. New items:
   - CX-01: cross-row rule register.
   - CX-02: Source column in the data dictionary.
   - CX-03: one open row per history pair.
   - CX-04: sensor-space snapshot rule.
3. V-19 fix changed: an encoded string would break 1NF, so it becomes two atomic columns (D14). Column count 432 → 433.
4. V-42 and V-43 raised to M, following Codex: both are cheap and printed in the fee and report sections.
5. V-17 widened to the at-most-one and at-least-one arcs. V-05 widened to test 2NF against every candidate key.
6. Codex points that verified.md rejected are noted with the reason. Where a cheap fix closes the TA question anyway, it's adopted (CX-02, CX-03, CX-04).
7. Setup and team-logistics detail cut to one line (§1.1–1.6), per Sir: the plan covers fixing the errors.
8. Added D13 and D14. The order now says the SRS business-rule text is settled before the model batch.

## C. Pending for the final report.md update (APPLIED 18 Dec 2026; kept for reference)
- V-16 withdrawn; V-61 raised to M; L-01, L-02 and V-89 added (already in report.md since 17 Dec).
- New since then:
  - Codex review merged;
  - CX-01 to CX-04 added;
  - V-42 and V-43 raised to Medium;
  - V-19's fix changed to atomic columns;
  - V-17 and V-05 widened.
- At the end: each row's status, fixed or open.
