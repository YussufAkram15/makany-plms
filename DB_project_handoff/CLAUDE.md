# CLAUDE.md: Parking Lot Management System (PLMS), E-JUST Database Systems

Handoff from Claude Duet, 17 Dec 2026. This file replaces older context in this folder
(for example an old `references/decisions.md`, `Entity_review` or `setup_guide` files from
the Dec 1 session). Where they disagree, this file and `plms/decisions.md` win.

## 1. Course and hand-in
- Database Systems (CNC 314), E-JUST, Fall 2026, CNC Section 2. Instructor Dr. Mohamed Issa.
  Textbook Elmasri and Navathe. Project No. 2: Parking Lot Management System.
- Team of 6 (spec says 5; the TA approved 6). Sir (Yussuf Akram) works with Claude on it.
- Spec: `spec/Mini-Project_Specs_2026.pdf` (text copy `spec/spec_text.txt`). Follow it exactly.
- Hard copy with a cover page: table of members (No., Name, ID, Lab) and the leader.
- Dates: hand-in Wed 23 Dec 2026 (Sir, Dec 11). TA discussion Tue 22 Dec 2026, 10:45 AM
  per Google Classroom (relayed Dec 17; confirm). Every member must explain their own part.
- Stack: Oracle Database Free + SQL Developer, draw.io, Python CustomTkinter + python-oracledb.

## 2. Deliverables
- R1: business and system requirements, stakeholders and their requirements.
- R2: ERD from the functional requirements, printed on A3.
- R3: database schema + full data dictionary.
- R4: DQL reports, each with its relational algebra and an output screenshot. Must cover
  aggregates, set operators (UNION/INTERSECT/MINUS), conditions, joins.
- Bonus (marked on ALL items together): GUI with ALL DML; enhancements; views + synonyms;
  user control (roles, GRANT/REVOKE).

## 3. Status (17 Dec 2026)
| Part | State | Files |
|---|---|---|
| R1 SRS v1.1 | Done and synced to the 78-table model. Cover names, IDs, lab still empty | plms/r1/SRS_v1.1.pdf/.docx |
| R2 ERD | Done in 1/N Chen style, 12 A3 pages. Waiting on team review | plms/r2/plms_erd_A3.pdf, plms_erd.drawio |
| Mapping + 3NF | Done: 78 tables, 431 columns, 130 FKs, all 3NF | plms/r3/plms_mapping_A3.pdf, PLMS_R3_mapping_normalization.pdf/.docx |
| R3 DDL, data dictionary, sample data | NOT STARTED: next job | build from plms/r2/model.json |
| R4 16 reports + RA + screenshots | NOT STARTED | |
| Bonus: views, synonyms, 7 roles, GUI | NOT STARTED | |
| Printing | NOT STARTED | |

Suggested order to Dec 22: R3 DDL (tables, constraints, triggers) -> Egyptian sample data ->
data dictionary -> R4 reports + RA -> views/synonyms/roles -> GUI on ~8 core tables -> print.

## 4. Source of truth
- `plms/r2/model.json` (+ `attributes.csv`, `relationships.csv`): the relational model, 78 tables.
  Generate DDL and the data dictionary from it. Don't rename tables or columns without the team.
- `plms/r2/er_conceptual.json`: the ER model (71 entity types, 119 relationships).
- `plms/decisions.md`: every design decision with its reason and date. Read it before changing anything.
- `plms/team/PROJECT_CONTEXT.md`: full context for any AI assistant (table list by group,
  XOR rules, triggers, fee formula, 16 reports, lecture rules). Read it fully.
- `plms/r2/R2_notes.md`: ERD notation, participation rules, weak and M:N entities, how to defend them.

## 5. Decisions (summary; details in plms/decisions.md)
- ERD notation FINAL (Sir, Dec 13): Chen/Elmasri with 1 / N / M ratios and double lines for
  total participation, as in the labs. The (min,max) version was dropped.
- ERD = overview page + 11 group pages (A Company/geography, B Facility, C Devices,
  D People, E Vehicles, F Sessions/tickets, G Pricing, H Reservations/monthly,
  I Payments/cash, J Violations/incidents, K System). FKs are not drawn as attributes.
- Multivalued -> own tables: OPERATOR_PHONE, CUSTOMER_PHONE, VIOLATION_PHOTO, INCIDENT_PHOTO.
  Employee and merchant phones stay single columns (doctor: no reducible tables).
- Keys: strong entities use numeric surrogate `<entity>_id`; natural keys (plate) UNIQUE.
  The 11 weak, M:N and multivalued tables use composite PKs (Lab 4).
- Optional 1:N and both-partial 1:1 use a nullable FK (Lecture 5), not Lab 4's third table.
  History link tables (CUSTOMER_VEHICLE, PERMIT_VEHICLE, EMPLOYEE_SHIFT, CORPORATE_ALLOCATION,
  WAITLIST, EXCHANGE_RATE) keep their own id + UNIQUE(fk, fk, date).
- DEVICE specialization (CAMERA, PAYMENT_KIOSK, EV_CHARGER, SENSOR): disjoint, partial, option 8A.
- Reservations paid at booking; session charges only time outside the window + extras;
  cancel = refund minus penalty; no-show not refunded; space released 30 min after start.
- Session points to at most one of reservation / permit. Permit held by exactly one of
  customer / corporate account, covers 1 to 3 vehicles.
- Peak periods belong to a TARIFF (per zone). Holiday factor on HOLIDAY. Every lot has an operator.
- Derived (not stored): session Open/Closed, reservation state, ticket Lost, permit Expired,
  invoice total, capacities, etc. Stored snapshots on purpose: PARKING_SESSION.tariff_id,
  PAYMENT.tax_amount/discount_value, VIOLATION.fine_amount, INVOICE_LINE.line_amount,
  PARKING_SPACE.space_status (trigger-maintained).
- Times of day stored as minutes after midnight (0 to 1440), shown in 12-hour format.
- Speed/load-test NFRs removed from R1 on purpose.
- R1 "likely TA questions" removed for now by Sir (report.py: TA_QUESTIONS=1 brings them back).

## 6. Lecture rules the doctor expects (Lectures 3 to 10, Lab 2, Lab 4)
- ERD: keys underlined; weak entity double rectangle, dashed partial key, double diamond;
  multivalued double oval; derived dashed oval; role names on recursive relationships.
- Mapping in Lab 4 order: strong, weak, 1:1, 1:N, M:N, multivalued, n-ary, specialization.
- 3NF must be applied and shown (1NF, 2NF, 3NF with worked examples). Doctor wants all real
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
Also open: cover page names, IDs, lab for all 6 members.

## 8. How to work with Sir (project instructions)
- Act as the TA: explain the why and the alternatives for every choice, so the team can defend it.
- Runnable Oracle SQL (Oracle Database Free), not MySQL/PostgreSQL. Identifiers <= 30 chars.
- Egyptian sample data (names, cities, EGP). Times in 12-hour format (8:00 AM).
- Flag likely TA questions. Ask before assuming. Reply in English.
- Sign anything drafted in his name "Yussuf Akram".

## 9. Files in this folder
```
CLAUDE.md                  this file
spec/                      course spec PDF + text copy
plms/decisions.md          decision log
plms/r1/                   SRS v1.1 (pdf, docx), change list, TA question sheet (removed from Drive for now)
plms/r1/build/             docx generator (node + docx package; config.json holds cover names)
plms/r2/                   ERD (A3 pdf, drawio), model.json, er_conceptual.json, CSVs, R2_notes.md
plms/r2/build/             model.py (edit model here), chen.py (ERD), mapping.py, report.py
plms/r3/                   mapping diagram (A3), mapping + normalization report (pdf, docx)
plms/team/                 PROJECT_CONTEXT.md, file guide, review summary picture
```
Build scripts were written for `/mnt/project-files/plms/`; change those paths before rerunning.
Rebuild order: `model.py` -> `chen.py` -> `mapping.py` -> `report.py`. R1: edit
`r1/build/config.json`, then `make.sh` (needs node `docx`, LibreOffice `soffice`).
If you edit the draw.io by hand, re-export the A3 PDF and note that model.json is then out of date.
