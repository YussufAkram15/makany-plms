# PLMS context, 18 Dec 2026 (start here)

Parking Lot Management System (PLMS), Database Systems (CNC 314), E-JUST, Fall 2026, CNC Section 2.
Instructor Dr. Mohamed Issa. Textbook: Elmasri and Navathe. Project No. 2. Team of 6 (TA approved 6).
Sir = Yussuf Akram, who works with Claude on it. This file replaces the older PROJECT_CONTEXT.md.
Where files disagree, this file, `decisions.md` and `counts.json` win.

## Dates
- Hand-in and TA discussion: **Tue 22 Dec 2026, 10:45 AM**. Print by **Mon 21 Dec**. Every member explains their own part.
- Hard copy: cover page (members table: No., Name, ID, Lab, and the leader), Business and System Requirements + Stakeholders,
  ERD (A3), DB schema (mapping), Normalization, SQL queries with outputs, Relational Algebra.

## Deliverables (spec: spec_text.txt)
- R1 requirements. R2 ERD from the functional requirements (A3). R3 schema + full data dictionary.
- R4 DQL reports, each with relational algebra and an output screenshot. Must cover aggregates, UNION/INTERSECT/MINUS, conditions, joins.
- Bonus (marked on all items together): GUI with ALL DML; enhancements; views + synonyms; user control (roles, GRANT/REVOKE).

## Numbers (single source: counts.json)
78 tables, 433 columns, 132 foreign keys (116 1:N, 12 1:1, 4 specialization), 71 entity types, 121 relationship types,
3 M:N, 4 weak, 4 multivalued, 11 composite-PK tables, 16 derived attributes (on 15 entity types), 12 exclusive arcs,
24 cross-row rules (R01-R24, each with a trigger name), 6 function-based unique indexes, 125 CHECK constraints, 57 UNIQUE constraints.
12 foreign keys use ON DELETE CASCADE (weak owners, multivalued owners, DEVICE subclasses); the other 120 use NO ACTION.

## Status
| Part | State | File |
|---|---|---|
| R1 SRS v1.2 | Fixed 18 Dec, 17 pages. Cover names, IDs, lab, leader, TA blank. | SRS_v1.2.pdf/.docx |
| R2 ERD | 12 A3 pages in Chen/Elmasri 1/N style. Page 1 is dense; a group-map alternative exists. | plms_erd_A3.pdf, plms_erd.drawio, plms_erd_overview_options_A3.pdf |
| Mapping | 78 relations, 132 arrows, 12 A3 pages | plms_mapping_A3.pdf |
| Normalization (R3 report section 6) | 1NF/2NF/3NF definitions, 5 worked examples, snapshots vs caches, check of all 78 relations: all in 3NF | PLMS_R3_mapping_normalization.pdf/.docx |
| R3 DDL, data dictionary, sample data | NOT STARTED. Generate from model.json | |
| R4 16 reports + RA + screenshots | NOT STARTED | |
| Bonus: views, synonyms, 7 roles, GUI | NOT STARTED | |

## Open items (18 Dec)
1. ERD page 1 overview is dense. Decide with the TA: keep it, or use the group map (plms_erd_overview_options_A3.pdf), or print pages 2-12 only.
2. ERD page 10 (PAYMENT) uses 3 sides. Role labels SUPERVISES (p5), BRANCH_OF (p2), REPLACES (p9) not checked at 300 dpi.
3. Cover page data blank (names, IDs, lab, leader, TA name and date): r1/build/config.json, then rerun r1/build/make.sh.
4. TA questions: (a) is more than one A3 page allowed for the ERD? (b) Lab 4 says a third table for optional 1:N; Lecture 5 says a nullable FK.
   We use the nullable FK and defend it in the R3 report. (c) Which overview page does she prefer?
5. R3 report section 6.4: a few notes are design statements, not enforced rules; re-read against the SRS before printing.
6. R1_changes_v1.1.md not updated. review/report.md gets one final update at the end (Sir's instruction).

## Source of truth (this folder)
- `model.json` (+ `attributes.csv`, `relationships.csv`): the relational model, 78 tables. Generate DDL and the data dictionary from it.
  Each FK has `on_delete`; `rules` lists R01-R24 with trigger names; `indexes` lists the 6 function-based unique indexes.
  Do not rename tables or columns without the team. No Oracle reserved words, all identifiers <= 30 characters.
- `er_conceptual.json`: the ER model behind the drawing (entities, relationships with ratios and total participation, weak, M:N, multivalued, derived, specialization).
- `decisions.md`: every design decision with reason and date. It is a log: when two rows disagree the later one wins
  (for example the ERD notation: the (min,max) version was dropped on 13 Dec in favour of 1/N with double lines).
- `counts.json`: the numbers above.
- `rules_*.md` (rules folder): the lecture and lab rules, one file per topic, with page citations. README.md lists where lectures and labs disagree.
- `spec_text.txt`: the course spec.

## Key design decisions (summary; details in decisions.md)
- ERD notation: Chen/Elmasri with 1/N/M ratios and double lines for total participation. Weak entity: double rectangle, double diamond, dashed partial key.
  Multivalued: double oval. Derived: dashed oval. ERD = overview page + 11 group pages A-K.
- Keys: strong entities use a numeric surrogate `<entity>_id` (natural keys such as plate are UNIQUE). The 11 weak, M:N and multivalued tables use composite PKs.
- Optional 1:N and both-partial 1:1 use a nullable FK. History link tables keep their own id plus UNIQUE(fk, fk, date).
- DEVICE specialization (CAMERA, PAYMENT_KIOSK, EV_CHARGER, SENSOR): disjoint, partial, option 8A (superclass table + one table per subclass).
  This is not taught in the course, so expect a TA question.
- Exclusive arcs (one of several parents) become CASE-sum CHECK constraints:
  `CHECK ((CASE WHEN a IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN b IS NOT NULL THEN 1 ELSE 0 END) = 1)`.
- Derived values are not stored (session open/closed, reservation state, ticket lost, permit expired, invoice total, capacities).
  Stored on purpose as snapshots: PARKING_SESSION.tariff_id, PAYMENT.tax_amount and discount_value, VIOLATION.fine_amount, INVOICE_LINE.line_amount.
  Two deliberate caches kept right by triggers: PARKING_SPACE.space_status and DEVICE.parking_lot_id.
- Times of day are minutes after midnight (0 to 1440), shown in 12-hour format. A 24-hour lot is open 0 to 1440 (no is_24h flag).
- Reservations are paid at booking; the session charges only time outside the window plus extras; cancel = refund minus penalty;
  no-show not refunded; space released 30 minutes after start. A session points to at most one of reservation or permit.
  A permit is held by exactly one of customer or corporate account and covers 1 to 3 vehicles.
- Scope kept: multi-country with currencies and exchange rates, amenities, valet, GUI users = staff and customers, one lot per plan, tariff belongs to a zone.
- Audit log uses two atomic key columns (record_key, record_key2), not a packed string.

## Tools and environment (Sir's laptop, Linux)
- Oracle AI Database Free 26ai (release 23.26) in Docker, container `plms-oracle`, localhost:1521, service FREEPDB1.
  Image: container-registry.oracle.com/database/free:latest-lite. Data volume: plms_oradata. Not set to auto-start; Sir starts it with db-on.sh and stops it with db-off.sh.
  The login is in a private local .env file and is never shared.
- SQL Developer 26.2 and SQLcl (in ~/tools). Python venv with reportlab, python-docx, oracledb 26.2, customtkinter 6.0.
- Schema user for the project: PARKING (not created yet).

## How the project is built
- Model: `r2/build/model.py` writes model.json and the CSVs. Then `chen.py` (ERD), `mapping.py` (A3 mapping), `report.py` (R3 report). R1: `r1/build/make.sh`.
- The next phase adds numbered re-runnable SQL scripts under r3/, r4/, bonus/: `01_create_tables.sql`, `02_constraints.sql`, `03_indexes.sql`, `04_triggers.sql`, then sample data, views, roles.

## Conventions
- Runnable Oracle SQL (Oracle Database Free), not MySQL or PostgreSQL. Identifiers <= 30 characters.
- Egyptian sample data (names, cities, EGP). Times in 12-hour format (8:00 AM). Reply in English.
- Explain the why and the alternatives for every choice so the team can defend it to the TA. Flag likely TA questions. Ask before assuming.
- Anything drafted in Sir's name is signed "Yussuf Akram".
- Do not put passwords, emails or personal details in shared files.

## Next steps (in order)
1. Create the PARKING user; generate the DDL from model.json; run it in Oracle and fix what Oracle rejects.
2. Egyptian sample data; data dictionary (with a Source column: input / snapshot / cache / derived).
3. R4: 16 reports with SQL, relational algebra and screenshots (report 6 is "busiest lot(s)").
4. Bonus: views, synonyms, 7 roles with GRANT/REVOKE, desktop GUI (CustomTkinter + python-oracledb) on about 8 core tables.
5. Final cross-document check, cover page, print by Mon 21 Dec.
