# Full project context: Parking Lot Management System (PLMS), E-JUST Database Systems

Handoff from Claude Duet, 17 Dec 2026, checked against the unpacked files on 17 Dec 2026.
This file replaces older context in this folder (see section 10). Where anything disagrees,
this file, the root `CLAUDE.md` and `DB_project_handoff/plms/decisions.md` win.

All project paths below are relative to `DB_project_handoff/` (written `H/`).
The original Duet copy is kept only for reference in `team/archive/`. For day-to-day work read the short `CLAUDE.md` in the repository root first; this file is the long version of the context.

## 1. Course and hand-in
- Database Systems (CNC 314), E-JUST, Fall 2026, CNC Section 2. Instructor: Dr. Mohamed Issa.
  Textbook: Elmasri and Navathe. Project No. 2: Parking Lot Management System.
- Team of 6. The spec says 5; the TA approved 6. The team works with AI assistants on it.
- Spec: `H/spec/Mini-Project_Specs_2026.pdf` (text copy `H/spec/spec_text.txt`). Follow it exactly.
  It is identical to `specs/Project Requirments  .pdf`.
- Hard copy with a cover page: a table of members (No., Name, ID, Lab) and the leader.
- **Dates: hand-in and TA discussion, Tue 22 Dec 2026, 10:45 AM** (confirmed Dec 17). An older Duet
  note said hand-in Wed 23 Dec; plan for the 22nd. **Print by Mon 21 Dec.** Every member must
  explain their own part.
- Stack: Oracle Database Free + SQL Developer, draw.io, Python CustomTkinter + python-oracledb.
- Machine state (18 Dec): Docker, Oracle Database Free (container `plms-oracle`), SQL Developer, SQLcl, `oracledb` and
  `customtkinter` are installed (see section 3). The database is off until `./db-on.sh` is run.

## 2. Deliverables
- R1: business and system requirements, stakeholders and their requirements.
- R2: ERD from the functional requirements, printed on A3.
- R3: database schema + full data dictionary.
- R4: DQL reports, each with its relational algebra and an output screenshot. Must cover
  aggregates, set operators (UNION/INTERSECT/MINUS), conditions and joins.
- Bonus (marked on ALL items together): GUI with ALL DML; enhancements; views + synonyms;
  user control (roles, GRANT/REVOKE).

## 3. Status (18 Dec 2026, end of the build session)
Rules of work: `review/WORKFLOW.md` (no phase is "done" without machine checks, negative tests and an independent review; never write "no mistakes").
How to build and run the database: `H/plms/README_database.md`. Every number below comes from `review/counts.json`.

| Part | State | Files (under `H/plms/`) |
|---|---|---|
| R1 SRS v1.2 | Fixed 19 Dec (rules R01-R27, FR-01 to FR-72, NFR-01 to NFR-07). 19 pp. **Cover names, IDs, lab, leader, TA still blank** (`r1/build/config.json`, then `r1/build/make.sh`) | r1/Makany_SRS_v1.2.pdf/.docx |
| R2 ERD | 12 A3 pages, Chen 1/N. Page 1 is dense: a group-map alternative was drawn but is not kept in the repository (ask the TA, question 13 in review/report.md) | r2/Makany_ERD_A3.pdf, plms_erd.drawio |
| Mapping + 3NF | 78 tables, 433 columns, 132 FKs, 76 in 3NF (PAYMENT and PAYMENT_TRANSACTION below 3NF on purpose, stated in R3 6.3) | r3/Makany_mapping_A3.pdf, r3/Makany_R3_mapping_normalization.pdf/.docx |
| R3 DDL + triggers + data | Built and tested in Oracle (Docker `plms-oracle`): 78 tables, 27 rules, ~8,900 sample rows (Egyptian and Saudi) | r3/sql/01..05, r3/build/ |
| R3 SQL coding + DB-state screenshots | Printout of DDL, constraints, indexes, triggers, bonus scripts (63 pp) with 6 SQL Developer screenshots; built by r3/build/sql_listing.py (spec: 'SQL coding, screenshots from the database state') | r3/Makany_R3_SQL_code.pdf, r3/screens/ |
| R3 data dictionary | Generated, equals the live database (30 pp) | r3/Makany_R3_data_dictionary.pdf/.docx |
| R4 16 reports plus 9b (division) | Built: SQL + relational algebra + output images (the output images are real SQL Developer screenshots); 18 of 18 report variants checked against their algebra in Python; screenshots retaken on 20 Dec (all 18) (date-dependent reports) | r4/Makany_R4_reports.pdf/.docx, r4/sql/R4_reports.sql |
| Bonus | Views (53 in all, among them the scoped manager views and the two live-map views), public synonyms (18), 8 roles + demo users, secure login context, audit on 30 tables, FN_EXIT_FEE, desktop GUI (CustomTkinter, Makany branding) with all DML, screens by role, a live lot map tab (V_LOT_MAP, V_MGR_LOT_MAP), and a no-sign-in pay-on-foot kiosk screen (DEMO_KIOSK, PKG_KIOSK), and query optimization (statistics, 12 extra indexes, a gate of EXPLAIN PLAN cases, bonus/optimizer/plans.txt) | bonus/Makany_Bonus_report.pdf, bonus/sql, bonus/gui |
| Review of the 18 Dec work | Three independent reviews: phase 1-2 (23 findings), phase 3-5 (38 findings), round 3 (verification): all in review/ with resolutions. `H/run_all_gates.sh` runs every check (13 gates) | review/ |
| Printing | NOT STARTED (the team reviews, then prints) | |

The machine: Docker is installed (on demand, not at boot); the database is started with `./db-on.sh` and stopped with `./db-off.sh`
(it is NOT auto-start). SQL Developer 26.2 and SQLcl are in `~/tools`. The `.env` file holds the passwords (never share it).

Open items: cover data; which ERD overview page to print (TA); the TA questions in review/report.md (1-13); the plate-read design
point (one linked read per session, decisions.md); whether a discount also covers charging and valet amounts (BR-01 step 7);
overlapping bands in TARIFF_RULE and PEAK_PERIOD are not prevented; R10 and R12 are not rechecked when a plan or allocation limit changes.

## 4. Source of truth
- `H/plms/r2/model.json` (+ `data/attributes.csv`, `data/relationships.csv`, which match it: 78 tables,
  433 columns, 132 FKs): the relational model. Generate the DDL and data dictionary from it. Don't
  rename tables or columns without the team.
  - Checked Dec 17: no Oracle reserved words, every identifier <= 30 chars, every FK target exists.
    It has 11 composite PKs (4 weak, 3 M:N, 4 multivalued).
  - Some `checks` entries are prose, not SQL ("exactly one of ... is NOT NULL", "-- written in
    Oracle as ..."). The DDL generator must turn these into real CHECKs, using the `arcs` field and the
    pattern in section 6.
  - Two rules need function-based unique indexes: one primary vehicle per permit
    (PERMIT_VEHICLE) and at most one APPROVED transaction per payment (PAYMENT_TRANSACTION).
- `H/plms/r2/data/er_conceptual.json`: the ER model (71 entity types, 121 relationships, 4 weak,
  3 M:N, 4 multivalued, 15 derived).
- `H/plms/decisions.md`: every design decision with its reason and date. Read it before changing anything.
- `H/plms/team/PROJECT_CONTEXT.md`: full context (table list by group, XOR rules, triggers,
  fee formula, 16 reports, lecture rules). Read it fully before R3/R4 work.
- `H/plms/r2/data/R2_notes.md`: ERD notation, participation rules, weak and M:N entities, 1:1 list,
  exclusive arcs, 3NF check, how to defend them (mind the stale lines in 3a).
- `H/plms/r1/Makany_R1_TA_questions.docx`: 21+ model answers for likely TA questions, incl. the fee
  worked example (141.08 EGP). For study, not for the hand-in.

## 5. Decisions (summary; details in H/plms/decisions.md)
- ERD notation FINAL (team decision, Dec 13): Chen/Elmasri with 1 / N / M ratios and double lines for
  total participation, as in the labs. The (min,max) version was dropped.
- ERD = overview page + 11 group pages (A Company/geography, B Facility, C Devices,
  D People, E Vehicles, F Sessions/tickets, G Pricing, H Reservations/monthly,
  I Payments/cash, J Violations/incidents, K System). FKs aren't drawn as attributes.
- Multivalued -> own tables: OPERATOR_PHONE, CUSTOMER_PHONE, VIOLATION_PHOTO, INCIDENT_PHOTO.
  Employee and merchant phones stay single columns (doctor: no reducible tables).
- Keys: strong entities use a numeric surrogate `<entity>_id`; natural keys (plate) are UNIQUE.
  The 11 weak, M:N and multivalued tables use composite PKs (Lab 4).
- Optional 1:N and both-partial 1:1 use a nullable FK (Lecture 5), not Lab 4's third table.
  History link tables (CUSTOMER_VEHICLE, PERMIT_VEHICLE, EMPLOYEE_SHIFT, CORPORATE_ALLOCATION,
  WAITLIST, EXCHANGE_RATE) keep their own id + UNIQUE(fk, fk, date).
- DEVICE specialization (CAMERA, PAYMENT_KIOSK, EV_CHARGER, SENSOR): disjoint, partial, option 8A.
- Scope kept (SRS section 11): multi-country with currencies and exchange rates, amenities, valet,
  GUI users = staff and customers, one lot per plan, tariff belongs to a zone.
- Reservations are paid at booking; the session charges only time outside the window + extras;
  cancel = refund minus penalty; no-show not refunded; space released 30 min after start.
- A session points to at most one of reservation / permit. A permit is held by exactly one of
  customer / corporate account and covers 1 to 3 vehicles.
- Peak periods belong to a TARIFF (per zone). Holiday factor is on HOLIDAY. Every lot has an operator.
- Derived (not stored): session Open/Closed, reservation state, ticket Lost, permit Expired,
  invoice total, capacities, etc. Stored snapshots on purpose: PARKING_SESSION.tariff_id,
  PAYMENT.tax_amount/discount_value, VIOLATION.fine_amount, INVOICE_LINE.line_amount,
  PARKING_SPACE.space_status (trigger-maintained), DEVICE.parking_lot_id (trigger-checked).
- Times of day stored as minutes after midnight (0 to 1440), shown in 12-hour format.
- Speed/load-test NFRs removed from R1 on purpose.
- R1 "likely TA questions" removed from the printed docs for now by the team (report.py: TA_QUESTIONS=1 brings
  them back); the separate study sheet is `r1/Makany_R1_TA_questions.docx`.

## 6. Lecture rules the doctor expects (Lectures 3 to 10, Lab 2, Lab 4)
- ERD: keys underlined; weak entity double rectangle, dashed partial key, double diamond;
  multivalued double oval; derived dashed oval; role names on recursive relationships.
- Mapping in Lab 4 order: strong, weak, 1:1, 1:N, M:N, multivalued, n-ary, specialization.
- 3NF must be applied and shown (1NF, 2NF, 3NF with worked examples). The doctor wants all real
  entities and no reducible or duplicate tables.
- SQL: DDL with PK, FK, UNIQUE, CHECK, NOT NULL, DEFAULT; queries with joins, aggregates,
  GROUP BY/HAVING, UNION/INTERSECT/MINUS, EXISTS/NOT EXISTS, subqueries; DML; relational
  algebra for every report (division where it fits).
- XOR rules become CHECK constraints, pattern:
  `CHECK ((CASE WHEN a IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN b IS NOT NULL THEN 1 ELSE 0 END) = 1)`.
  Full list in PROJECT_CONTEXT.md section 6; trigger rules in section 7.

## 7. Open questions for the TA
1. Is more than one A3 page allowed for the ERD?
2. Is Lab 4's third-table rule for optional 1:N required, or is a nullable FK fine?
Also open: cover page names, IDs and lab for all 6 members.

## 8. How to work (project conventions)
- Act as the TA: explain the why and the alternatives for every choice, so the team can defend it.
- Runnable Oracle SQL (Oracle Database Free), not MySQL/PostgreSQL. Identifiers <= 30 chars.
- Egyptian sample data (names, cities, EGP). Times in 12-hour format (8:00 AM).
- Flag likely TA questions. Ask before assuming (short multiple-choice questions). Reply in English.
- Most design work happened in Claude Duet. If this folder and Duet disagree, ask the team which is newer.

## 9. Files
```
CLAUDE.md                          short team instructions (read first); this long version is plms/team/CONTEXT_FULL.md
DB_project_handoff/                the Dec 17 handoff from Claude Duet (H/)
  plms/team/archive/               original Duet CLAUDE.md (superseded)
  spec/                            course spec PDF + text copy
  plms/decisions.md                decision log (the one to append to)
  plms/r1/                         SRS (see PRINT_LIST.md), TA question sheet (docx)
  plms/r1/build/                   docx generator (node + docx package; config.json holds cover names)
  plms/r2/                         ERD (A3 pdf, drawio), model.json, data/ (er_conceptual.json, CSVs, R2_notes.md)
  plms/r2/build/                   model.py (edit model here), chen.py (ERD), mapping.py, report.py, erd.py, make_erd.py
  plms/r3/                         mapping diagram (A3), mapping + normalization report (pdf, docx)
  plms/team/                       PROJECT_CONTEXT.md, CONTEXT_FULL.md, review summary picture
```
Build scripts were written for `/mnt/project-files/plms/` (2 hard-coded paths in r1/build and
r2/build). Change those paths before rerunning.
Rebuild order: `model.py` -> `chen.py` -> `mapping.py` -> `report.py`. R1: edit
`r1/build/config.json` (and `content.js` for text), then `make.sh` (needs node `docx` and LibreOffice `soffice`).
If you edit the draw.io by hand, re-export the A3 PDF and note that model.json is then out of date.
New R3/R4/bonus work goes in `H/plms/r3/`, `H/plms/r4/` and `H/plms/bonus/` as numbered,
re-runnable SQL scripts (`01_create_tables.sql`, `02_constraints.sql`, ...).

## 10. Superseded material (don't use as input)
- `Entity_review/`, `setup_guide/`, `Tools_explained/` (Oct 2026): the old 74-entity reviews and
  install guides, written before the team's design.
- `guide/team-guide.html` and `.claude/skills/parking-lot-db/` (Dec 1 session). The skill's teaching
  method still applies. Its decision log (`references/decisions.md`, D1–D13) is replaced by
  `H/plms/decisions.md`, except the tool choices D1–D7 (Oracle Free in Docker on Mint, SQL
  Developer, draw.io, CustomTkinter + python-oracledb, GitHub + Google Docs, PARKING schema user).
