<div align="center">

# Makany Parking Lot Management System (PLMS)

**An Oracle database, its reports and a desktop application for a multi-country parking operator.**

Database Systems (CNC 314) · E-JUST · Fall 2026 · Project 2 · Oracle Database Free

</div>

---

## Contents

1. [What this project is](#1-what-this-project-is)
2. [At a glance](#2-at-a-glance)
3. [The hand-in documents](#3-the-hand-in-documents)
4. [Repository map](#4-repository-map)
5. [Reviewing the project (for the team)](#5-reviewing-the-project-for-the-team)
6. [Run it on your machine](#6-run-it-on-your-machine)
7. [How the system is designed](#7-how-the-system-is-designed)
8. [One source of truth, and how files are built](#8-one-source-of-truth-and-how-files-are-built)
9. [Quality gates](#9-quality-gates)
10. [Status and known limits](#10-status-and-known-limits)
11. [Working with an AI assistant](#11-working-with-an-ai-assistant)
12. [Conventions](#12-conventions)
13. [Troubleshooting](#13-troubleshooting)

---

## 1. What this project is

Makany is a fictional company that runs parking lots in Egypt and Saudi Arabia. This repository holds the complete course project for it:

| Part | What it delivers |
|---|---|
| **R1** | Business and system requirements, stakeholders and their requirements (SRS). |
| **R2** | The entity-relationship diagram (Chen / Elmasri notation), printed on A3. |
| **R3** | The relational schema (mapping and 3NF), the data dictionary, the SQL code and the sample data. |
| **R4** | Reports written as `SELECT` queries, each with its relational algebra and a screenshot of the output. |
| **Bonus** | A desktop GUI with all DML, views and synonyms, user control (roles, `GRANT` / `REVOKE`), an audit trail and a pay-on-foot kiosk. |

Everything in the database is built by numbered, re-runnable SQL scripts. The documents are generated from the same model, so the printed numbers equal the live database.

> All people, plates, companies and amounts are invented. Sample data is Egyptian and Saudi (EGP and SAR).

---

## 2. At a glance

| | |
|---|---|
| Tables / columns / foreign keys | **78** / **433** / **132** |
| Business rules (triggers, CHECKs) | **27** (R01 to R27) |
| Views / public synonyms | **53** / **18** |
| Triggers | **75** |
| Oracle roles | **8** (admin, manager, cashier, enforcement, maintenance, finance, analyst, floor staff) |
| Audited tables | **30** |
| R4 reports | **16 reports plus 9b (division)**, 18 variants |
| Sample rows | about **8,900** |
| Automated checks ("gates") | **13**, run with one command |

The numbers above come from the live database and are re-checked by the gates.

---

## 3. The hand-in documents

All documents are PDFs (the `.docx` sources sit next to them). Paths are relative to `DB_project_handoff/plms/`.

| Item | File | Pages |
|---|---|---|
| R1 requirements | [`r1/Makany_SRS_v1.2.pdf`](DB_project_handoff/plms/r1/Makany_SRS_v1.2.pdf) | 19 |
| R2 ERD (A3) | [`r2/Makany_ERD_A3.pdf`](DB_project_handoff/plms/r2/Makany_ERD_A3.pdf) | 12 |
| R3 mapping and normalization | [`r3/Makany_R3_mapping_normalization.pdf`](DB_project_handoff/plms/r3/Makany_R3_mapping_normalization.pdf) | 26 |
| R3 mapping diagram (A3) | [`r3/Makany_mapping_A3.pdf`](DB_project_handoff/plms/r3/Makany_mapping_A3.pdf) | 12 |
| R3 data dictionary | [`r3/Makany_R3_data_dictionary.pdf`](DB_project_handoff/plms/r3/Makany_R3_data_dictionary.pdf) | 30 |
| R3 SQL coding and database-state screenshots | [`r3/Makany_R3_SQL_code.pdf`](DB_project_handoff/plms/r3/Makany_R3_SQL_code.pdf) | 63 |
| R4 reports, algebra and screenshots | [`r4/Makany_R4_reports.pdf`](DB_project_handoff/plms/r4/Makany_R4_reports.pdf) | 30 |
| Bonus report | [`bonus/Makany_Bonus_report.pdf`](DB_project_handoff/plms/bonus/Makany_Bonus_report.pdf) | 20 |

[`PRINT_LIST.md`](DB_project_handoff/plms/PRINT_LIST.md) says exactly which files to print and which not to.

---

## 4. Repository map

```
.
├── README.md                  this file
├── CLAUDE.md                  short team instructions for you and your AI assistant (read first)
├── requirements.txt           Python packages
├── db-on.sh / db-off.sh       start / stop the Oracle container
├── rules/                     the course rules (what the instructor expects), one file per part: erd.md, mapping.md, sql.md, ...
├── review/                    work rules (WORKFLOW.md), the TA questions (report.md) and the status of the latest fix rounds
│   ├── OPEN_ITEMS.md          what is still Partly or Open after the independent reviews
│   └── swarm/                 FIX_BATCH_STATUS.md, the live status note
└── DB_project_handoff/plms/
    ├── decisions.md           every design decision, with its reason and date
    ├── README_database.md     build order of the SQL scripts
    ├── PRINT_LIST.md          what to print
    ├── run_all_gates.sh       runs every automated check
    ├── r1/                    SRS (build/ holds the generator: content.js, config.json)
    ├── r2/                    ERD, model.json (single source of truth), data/ (er_conceptual.json, CSVs, R2_notes.md), build/
    ├── r3/                    sql/ (00 to 05), mapping and dictionary documents, screens/, build/
    ├── r4/                    sql/R4_reports.sql, sqldeveloper/ (output screenshots), build/
    ├── bonus/                 sql/ (06 to 14), gui/ (staff app and kiosk), optimizer/ (plans.txt, demo.sql), screens/, build/
    └── team/                  context files (CONTEXT_FULL.md, PROJECT_CONTEXT.md)
```

---

## 5. Reviewing the project (for the team)

You do not need Oracle to review the documents. Open the PDFs on GitHub, or clone the repository.

**Suggested reading order**

1. `CLAUDE.md` (two minutes): scope, status pointer and the rules of work.
2. R1 SRS: what the system must do (functional requirements FR-01 to FR-72, business rules, roles).
3. R2 ERD page 1 (overview), then the group pages (A to K) for the details.
4. R3 mapping and normalization: how the ERD became 78 tables and why 76 of them are in 3NF (PAYMENT and PAYMENT_TRANSACTION are below 3NF on purpose, with the reason stated).
5. R3 data dictionary: every table and column, with its type, constraint and source.
6. R4 reports: for each report read the question, the SQL, the algebra and the output.
7. Bonus report: roles, views, audit, the GUI and the kiosk.

**What to look for in each part**

| Part | Questions to ask |
|---|---|
| R1 | Is every requirement testable? Does every table trace back to a requirement? |
| R2 | Is each cardinality (1 / N / M) and each double line (total participation) right? Are weak entities marked? |
| R3 | Could a column depend on a non-key column? Is each stored derived value listed with its reason (section 6.3 of the mapping report)? |
| R4 | Does each report's algebra equal its SQL? Is the output what you would expect from the data? |
| Bonus | Can a role do only what it should? What happens when a rule is broken? |

**How to give feedback:** open a GitHub issue per finding. Say the file and page, what you saw, and what you think is right. Please do not edit the generated PDFs by hand: the fix goes into the source and the document is rebuilt (section 8).

Every member must be able to explain their own part, so read the parts you are asked about in detail.

---

## 6. Run it on your machine

### Prerequisites

| Tool | Used for |
|---|---|
| Docker | the Oracle Database Free container |
| SQLcl | running the SQL scripts (`sql` launcher; set `SQLCL=/path/to/sql` if it is not in `~/tools/sqlcl_x/sqlcl/bin/`) |
| Python 3.12 with tkinter | build scripts, tests and the GUI |
| SQL Developer (optional) | the output screenshots for R4 and the SQL listing |
| Node.js and LibreOffice (optional) | only to rebuild the SRS (`npm install docx` inside `r1/build/`, then `make.sh`) |

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 1. Start Oracle (first time only: create the container)

```bash
docker run -d --name plms-oracle -p 127.0.0.1:1521:1521 \
  -e ORACLE_PWD='choose-a-strong-password' -e TZ=Africa/Cairo \
  -v plms-oradata:/opt/oracle/oradata \
  container-registry.oracle.com/database/free:latest-lite
```

The database must run on **Cairo time (UTC+2)**: some R4 reports use `SYSDATE`. After it is up, check with `SELECT SYSTIMESTAMP FROM dual;` (it should show `+02:00`). If it shows `+00:00`, link `/etc/localtime` inside the container to `Africa/Cairo`.

Afterwards, start and stop it with:

```bash
./db-on.sh      # starts the container and waits until it is healthy
./db-off.sh
```

### 2. Create the `.env` file (never commit it)

Create `.env` in the repository root, one `KEY=value` per line, no quotes, no spaces and no comments on the same line (the shell scripts read it with `cut`):

```
ORACLE_PWD=your-system-password
DB_DSN=localhost:1521/FREEPDB1
PARKING_PWD=your-parking-password
DEMO_PWD=your-demo-password
KIOSK_PWD=your-kiosk-password

# optional, only to e-mail the QR pass (without them the pass is only saved as an image in bonus/gui/qr_passes/)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SENDER_NAME=Makany Parking Access
SENDER_EMAIL=the-sender-address
SENDER_PASSWORD=its-app-password
```

| Key | Meaning |
|---|---|
| `ORACLE_PWD` | the `SYSTEM` password you chose when you created the container |
| `DB_DSN` | where the database listens |
| `PARKING_PWD` | password of the `PARKING` schema owner (you choose it in step 3) |
| `DEMO_PWD` | password of `DEMO_LOGIN`, the gateway user of the staff GUI |
| `KIOSK_PWD` | password of `KIOSK_GATE`, the gateway user of the kiosk |
| `SMTP_HOST`, `SMTP_PORT`, `SENDER_NAME`, `SENDER_EMAIL`, `SENDER_PASSWORD` | optional: the mail account that sends the QR pass (a throwaway account with an app password, never a personal one). Never commit them. |

`.env` is listed in `.gitignore`. Use passwords without `=` signs.

### 3. Create the schema owner (once)

```bash
sql system@localhost:1521/FREEPDB1 @DB_project_handoff/plms/r3/sql/00_create_user.sql
```

SQLcl asks for the `SYSTEM` password, then the script asks you to choose the `PARKING` password; put the same value in `.env` as `PARKING_PWD`.

### 4. Build everything

```bash
DB_project_handoff/plms/r3/build/rebuild.sh
```

It drops and recreates all objects: tables, constraints, indexes, triggers, sample data, audit, views, roles, the fee function, the kiosk package, the demo users and the public synonyms. Each file reports its number of Oracle errors, which must be 0. (`ORA-01918` for `DROP USER` on a first run is fine.) Close any open GUI window first: an open demo session blocks the rebuild.

### 5. Check it

```bash
DB_project_handoff/plms/run_all_gates.sh
```

Expect `ALL GATES PASSED`.

### 6. Start the applications

```bash
.venv/bin/python DB_project_handoff/plms/bonus/gui/plms_gui.py                 # staff application
.venv/bin/python DB_project_handoff/plms/bonus/gui/plms_kiosk.py --kiosk-id N  # pay-on-foot kiosk (N: see V_KIOSKS)
```

**Staff sign-in:** application user names are `emp001`, `emp002`, … for employees and `cust001`, … for customers. All sample accounts use the application password `Demo#2026` (sample data only). The form also asks for the `DEMO_PWD` value from your `.env`. Try `emp001` (administrator), `emp006` (cashier), `emp008` (floor attendant), `emp005`, `emp011`, `emp017` and `emp023` (the managers of lots 1 to 4: each sees only the own lot), `emp029` (the head-office manager: sees every lot) and `cust001` (customer) to see how screens and buttons differ by role.

The kiosk needs no sign-in: it asks for a plate number (or a QR pass), quotes the fee and takes payment. A driver can also register at the kiosk (with a mobile phone number), receive a QR pass by e-mail, and enter and leave by scanning it; every stay is priced by `FN_EXIT_FEE`.

### Rebuilding documents (optional)

| Document | Command (from the repository root, with the database running) |
|---|---|
| Data dictionary | `.venv/bin/python DB_project_handoff/plms/r3/build/dictionary.py` |
| SQL code printout | `.venv/bin/python -I DB_project_handoff/plms/r3/build/sql_listing.py` |
| R4 reports | `.venv/bin/python DB_project_handoff/plms/r4/build/build_r4.py` |
| Bonus report | `.venv/bin/python DB_project_handoff/plms/bonus/build/build_bonus.py` |
| SRS | `DB_project_handoff/plms/r1/build/make.sh` |

The R4 screenshots in `r4/sqldeveloper/` are real SQL Developer captures. The reports that depend on the current date must be re-captured when the date changes.

---

## 7. How the system is designed

### The model

- **Notation:** Chen / Elmasri with cardinality ratios 1 / N / M and double lines for total participation. 71 entity types and 121 relationship types in 11 groups (A Company and geography, B Facility, C Devices, D People, E Vehicles, F Sessions and tickets, G Pricing, H Reservations and permits, I Payments and cash, J Violations and incidents, K System).
- **Keys:** strong entities use a numeric surrogate key; natural keys such as the plate are `UNIQUE`. The 11 weak, M:N and multivalued tables use composite keys.
- **Specialization:** `DEVICE` is specialized into camera, payment kiosk, EV charger and sensor (disjoint, partial).
- **Exclusive arcs** (for example "a payment is for a session or a reservation or a violation") are `CHECK` constraints.
- **Derived values** (session state, invoice total, capacities, …) are not stored. A few stored copies are kept on purpose and each is listed with its reason and its control in section 6.3 of the mapping report: eight historical snapshots (such as the fee frozen on a payment) and four deliberate caches.

### The business rules

Rules R01 to R27 live in the database, not only in the screens: overlapping reservations or sessions, refund totals, permit limits, tariff validity, frozen tax rows, space status, device and lot consistency, and more. Rules that read their own table are compound triggers. R01, R04 and R25 lock the row they protect, so two simultaneous transactions queue up. The remaining count-based rules do not lock (see limits).

### The fee

`FN_EXIT_FEE` computes the exit fee from the tariff bands, peak periods, holidays, vehicle-type rates, reservations, permits and caps (business rule BR-01). The kiosk uses it; a gate checks that it equals every stored session payment.

### Security

- Eight Oracle roles with explicit `GRANT`s, and a `REVOKE` demonstration.
- Only `DEMO_LOGIN` and `KIOSK_GATE` have a password; role users are reached by proxy authentication.
- Passwords are checked inside Oracle (`PKG_PLMS.LOGIN`), which sets a secure context that lot-scoped views and the audit trail read.
- Lot managers work on scoped, updatable views with `WITH CHECK OPTION`.
- Audit triggers cover 30 price, money and account tables.
- The kiosk user has no table privilege; it can only call `PKG_KIOSK`.

### The applications

A CustomTkinter staff app (grid, form, insert / update / delete / select; buttons Oracle would refuse are greyed out) and a separate kiosk program with no staff code in it. Times are shown in 12-hour format.

---

## 8. One source of truth, and how files are built

```
r2/model.json  ──►  r3/build/ddl.py        ──►  r3/sql/01, 02, 03
(78 tables)    ──►  r3/build/seed.py       ──►  r3/sql/05_sample_data.sql   (deterministic)
               ──►  r3/build/dictionary.py ──►  data dictionary
               ──►  r2/build/chen.py       ──►  ERD (A3)
               ──►  r2/build/mapping.py    ──►  mapping diagram (A3)
               ──►  r2/build/report.py     ──►  R3 mapping and normalization report
r4/build/reports_def.py ──► r4/build/build_r4.py ──► R4 SQL, algebra and PDF
r1/build/content.js + config.json ──► r1/build/make.sh ──► SRS
```

**Do not edit generated files by hand** (the `.sql` files 01 to 03 and 05, the PDFs and DOCXs). Change the source (`model.py`, `content.js`, `reports_def.py`, the builders) and rebuild. Edit `r2/build/model.py`, not `model.json`, when the model must change; ask the team first, because the ERD, the mapping, the DDL, the dictionary and the reports all follow it.

---

## 9. Quality gates

`run_all_gates.sh` runs thirteen checks and prints one line each.

| Gate | What it proves |
|---|---|
| `check_db.py` | the live structure equals the model (tables, columns, keys, constraints) |
| `test_rules.py` | 51 tests: bad rows are refused, legal changes are accepted |
| `test_refund_race.py` | two sessions refunding one payment at once: the second waits, then is refused |
| `check_data.py` | data quality, including the stored tax and transaction copies |
| `check_joins.py` | natural joins in the algebra share only the intended attributes |
| `verify_ra.py` | all 18 report variants equal their relational algebra (re-implemented by hand in Python) |
| `test_fee.py` | the fee function equals every stored session payment |
| `test_roles.py` | 85 role checks (what each role can and cannot do) |
| `test_gui_db.py` | 40 checks of the GUI data layer (all DML, errors, 12-hour times) |
| `test_kiosk.py` | 38 checks of the kiosk package, including two kiosks paying for one plate at the same moment |
| `test_lot_map.py` | 22 checks of the live lot map: one row per space, colours equal `fn_space_status`, each role sees only its own rows, the map is read only |
| `test_optimizer.py` | 57 checks of query optimization (Elmasri chapters 18 and 19): optimizer statistics and indexes, the access path or join algorithm each `EXPLAIN PLAN` case must show, same rows with and without a hint, the optimizer chooses the cheaper plan, selectivity estimates near the real counts, external sort cost |
| `test_qr_flow.py --live` | 23 checks of the QR pass: pass image generated and read back, registration with a phone number, entry in a standard space, a second entry refused, the kiosk of another lot refused, every QR stay priced by `FN_EXIT_FEE` (also in a Saudi lot, in SAR), an existing plate refused, payment; needs `qrcode` and `opencv-python` from `requirements.txt` |

Passing the gates does not replace a human review. The work rules are in [`review/WORKFLOW.md`](review/WORKFLOW.md): a phase is not called done without machine checks, negative tests and an independent review, and the only status words are Fixed, Partly, Open and Not checked.

---

## 10. Status and known limits

The independent reviews found and fixed many issues. What is still Partly or Open is listed in [`review/OPEN_ITEMS.md`](review/OPEN_ITEMS.md), and the live status is in [`review/swarm/FIX_BATCH_STATUS.md`](review/swarm/FIX_BATCH_STATUS.md). The full review reports are kept by the author. The main open points and stated limits:

- **R4 screenshots:** five reports (3a, 11, 12, 13, 16) use today's date, so another day gives other rows; the document says so. All 18 were re-captured on 20 Dec.
- **ERD page 1:** the overview page is dense (small text on A3). A group-map alternative exists; the choice depends on the instructor's rule.
- **Concurrency:** R01, R04 and R25 lock; the count-based rules R10, R12, R13 and R24 do not, so two sessions committing at the same moment could both pass.
- **Staff payments:** the cashier path is a generic table editor; only the kiosk calls the fee function, so a staff payment is not tied to the fee.
- **GUI reach:** the screens cover 24 of the 78 tables. Customers read their own reservations, permits and sessions; booking and paying are done by staff and at the kiosk.
- **Gateway password:** anyone holding the `DEMO_LOGIN` password can proxy to any role user. That is a demo shortcut, not a production design.
- **Time zones:** the sample data was generated on Cairo time; Riyadh lots are one hour off at peak edges.
- **Reports and clock:** some reports use `SYSDATE`, so the container must run on Cairo time (section 6).

---

## 11. Working with an AI assistant

This repository is meant to be worked on together with an AI coding assistant. Give it the following, in this order:

1. **`CLAUDE.md`** (short team instructions: scope, source of truth, rules of work). Claude Code loads it automatically when you open the repository root, so the rest is read only when the task needs it.
2. The course rules in **`rules/`**: `rules/README.md` is the index; open only the file for your part (for example `erd.md` for the ERD). They are what the instructor expects, so your assistant follows the same rules as the team.
3. On demand: **`DB_project_handoff/plms/decisions.md`** (every design decision), **`DB_project_handoff/plms/team/PROJECT_CONTEXT.md`** (table list, rules, fee formula, reports) and **`DB_project_handoff/plms/team/CONTEXT_FULL.md`** (the long version of the context).
4. The part you want help with: for example `r4/build/reports_def.py` for a report, `r2/build/model.py` for the model.

These files exist so that you and your assistant can catch up with the project quickly. Personal preferences of the author (how replies are signed, language, and so on) are not in the repository: set your own in `~/.claude/CLAUDE.md`.

**Rules for an assistant (and for you)**

- **Secrets:** never read, print, copy or commit `.env`. Never paste a password into a file, a chat or a commit.
- **Generated files:** do not edit them by hand; change the source and rebuild (section 8).
- **The model:** do not rename tables or columns without the team's agreement; they flow into the ERD, the DDL, the dictionary and the reports.
- **The database:** it is shared state. Read with `SELECT`. Run the build or the gates only on your own local copy.
- **Oracle SQL only:** identifiers at most 30 characters, no reserved words, no MySQL or PostgreSQL syntax.
- **Sample data:** Egyptian (and Saudi) names, cities and EGP / SAR amounts. Times in 12-hour format (8:00 AM).
- **Claims:** do not say "done", "ready" or "no mistakes" without gates, negative tests and an independent review. Use the status words Fixed, Partly, Open or Not checked.
- **Explain the why:** every member must defend the design, so a good answer gives the reason and the alternative, not only the change.
- **After a change:** rebuild what depends on it, run `run_all_gates.sh`, and append a row to `decisions.md` for any design decision.

---

## 12. Conventions

- **Names:** tables and columns are upper snake case in Oracle; surrogate keys are `<entity>_id`.
- **Scripts:** SQL files are numbered and re-runnable; a rebuild drops and recreates everything.
- **Text:** English. Times of day are stored as minutes after midnight (0 to 1440) and displayed in 12-hour format.
- **Commits:** small, with a message that says what changed and why. Do not commit `.env`, `.venv` or local tool folders.
- **Documents:** the document name starts with `Makany_`; the system abbreviation `PLMS` stays in titles and in code identifiers (for example the schema `PARKING`).

---

## 13. Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `DPY-6005: cannot connect` / connection refused | The container is stopped: run `./db-on.sh`. |
| `ORA-01017: invalid username/password` | A password in `.env` does not match the one set in Oracle. |
| `rebuild.sh` hangs or fails at `09_users_synonyms` | A GUI or kiosk window is still open as a `DEMO_*` user. Close it and run again. |
| Date-dependent reports are two hours off | The container runs on UTC. Set it to Cairo time (section 6, step 1). |
| `sql: command not found` in the scripts | Set `SQLCL=/path/to/sqlcl/bin/sql`. |
| GUI does not start (`No module named tkinter`) | `sudo apt install python3-tk`. |
| Windows: `.venv/bin/python: No such file` in `run_all_gates.sh` | The script defaults to the Linux venv path. In Git Bash run `export PY=python` (or `PY=.venv/Scripts/python`) first. |
| `ModuleNotFoundError: describe` | Run `dictionary.py` without `-I` (it imports a sibling file). |

---

<div align="center">

Built for **Database Systems (CNC 314), E-JUST, Fall 2026**. An academic project with invented data.

</div>
