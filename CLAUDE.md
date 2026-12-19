# CLAUDE.md: Makany Parking Lot Management System (PLMS)

Team project for Database Systems (CNC 314), E-JUST, Fall 2026 (Oracle Database Free). Team of 6. Read `README.md` for setup, then this file. Paths below start at the repository root; `H/` means `DB_project_handoff/plms/`.

## What it is
Oracle schema `PARKING` (78 tables, 433 columns, 132 FKs, 27 business rules R01-R27), R4 reports with relational algebra, and a Bonus (CustomTkinter GUI, kiosk, views, synonyms, 8 roles, audit). Deliverables: R1 SRS, R2 ERD (A3), R3 schema and data dictionary, R4 reports, Bonus. The built PDFs are listed in `H/PRINT_LIST.md`.

## Current status
`review/swarm/FIX_BATCH_STATUS.md` is the live status note (what is fixed, partly fixed or open). Each review in `review/swarm/` ends with a resolution table. Rebuild and check with `H/run_all_gates.sh` (10 gates).

## Source of truth
- `H/r2/model.json` (built by `H/r2/build/model.py`) is the model. DDL, the data dictionary, the ERD and the mapping report are generated from it. Do not rename tables or columns without the team.
- `H/decisions.md` records every design decision with its reason. Read it before changing a design.
- Generated, so never edited by hand: `H/r3/sql/01` to `03` and `05`, every PDF and DOCX. Change the source (`model.py`, `content.js`, `reports_def.py`, the builders) and rebuild.

## Rules of work
- No phase is "done" without machine checks, negative tests and an independent review (`review/WORKFLOW.md`). Never write "no mistakes" or "ready".
- Status words: **Fixed**, **Partly**, **Open**, **Not checked**.
- Never read, print or commit `.env` or any password.
- The database is shared state: read with `SELECT`. Run `rebuild.sh` or the gates only on your own local copy, with no GUI window open.
- Oracle SQL only. Identifiers at most 30 characters. No MySQL or PostgreSQL syntax.

## Conventions
- Follow the course rules in `rules/` (what the instructor expects for requirements, ERD, mapping, normalization, SQL, relational algebra). Start with `rules/README.md` and open only the file for your task.
- Egyptian and Saudi sample data (EGP, SAR). Times shown in 12-hour format (8:00 AM).
- Documents are named `Makany_...`; the abbreviation `PLMS` and the schema `PARKING` stay in code.
- Explain the why and the alternative for each design choice: every member must defend the design.
- Ask before assuming when the goal is unclear.

## Read next, only when the task needs it
| File | When |
|---|---|
| `rules/README.md` | index of the course rules; then `erd.md`, `mapping.md`, `normalization.md`, `sql.md`, `relational_algebra.md`, `schema_constraints.md`, `requirements.md`, `bonus.md` |
| `H/team/CONTEXT_FULL.md` | long version of this file: status table, decisions summary, lecture rules |
| `H/team/PROJECT_CONTEXT.md` | table list by group, XOR rules, triggers, fee formula, reports |
| `H/README_database.md` | build order of the SQL scripts |
| `H/r2/R2_notes.md` | ERD notation and how to defend the design |
| `review/report.md` | open questions for the TA |
