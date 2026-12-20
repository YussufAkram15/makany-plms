# Query Optimization — Very Simple Guide (Makany PLMS)

This file explains **what query optimization is** and **what we changed in our project**, using very simple English.

## Quick Summary (Read This First — 15 Seconds)

- **What it is:** Making the database return the **exact same answers**, just **much faster** and with less work.
- **What we did:**
  1. **Told Oracle the size of all 78 tables** (`DBMS_STATS`) so it stops guessing.
  2. **Added 12 shortcut indexes** (for car plates, open sessions, dates, logins, and tariffs) so main lookups do **0 full table scans**.
  3. **Cleaned up slow reports and views** so they filter early, read `PAYMENT` **1 time instead of 4–5 times**, and stop running slow row-by-row loops.
  4. **Cut extra database calls** in the exit-fee function, kiosk, triggers, and Python GUI.
- **Did anything break?** **No.** All 14 SQL files rebuilt with **0 errors**, all **10 test gates passed**, and every report returns the **exact same rows** (up to **5×–17× faster**).

---

## 1. What Is Query Optimization?

When you ask the database for data (with SQL), there are **slow ways** and **fast ways** to get the **exact same answer**.

Think of a big 1,000-page book:
- **Slow way:** Read every single page from page 1 to page 1,000 to find one word.
- **Fast way:** Check the index at the back of the book and jump straight to page 412.

**Query optimization** means making the database take the **fast way** instead of the **slow way**, while giving the **same exact result**.

---

## 2. The 6 Simple Ideas We Used (From the Textbook Chapters 18 & 19)

1. **Tell Oracle how big each table is**
   - If Oracle does not know how many rows are in a table, it guesses badly.
2. **Add indexes (shortcuts)**
   - Like the index at the back of a book, so Oracle jumps right to the row it wants.
3. **Filter early**
   - Remove rows you do not need **first**, before combining big tables.
4. **Do not repeat the same work**
   - Read a table **once**, not 4 or 5 times.
   - Do not run a small query inside a loop for every single row.
5. **Stop as soon as you find 1 match**
   - If you only need to know "does a row exist?", stop at the first match (`ROWNUM = 1`).
6. **Reuse the same query plan**
   - Use a variable (`:lim`) instead of typing a fixed number (`300`), so Oracle remembers the fast plan.

---

## 3. What We Changed in the Project (6 Parts)

### Part 1: Told Oracle the Size of All 78 Tables
- **Files:** `DB_project_handoff/plms/bonus/sql/13_optimizer_stats.sql` and `DB_project_handoff/plms/r3/build/rebuild.sh`
- **Problem:** Oracle had size info for **0 out of 78** tables. It was guessing.
- **Fix:** Added a small script (`13_optimizer_stats.sql`) that runs `DBMS_STATS.GATHER_SCHEMA_STATS` automatically when we rebuild the database.
- **Result:** All **78 / 78** tables now have real row counts (`8,901` rows).
  - Example: **Report 8** became **8 times cheaper** (cost `64 → 8`) without changing even one word of its SQL!

---

### Part 2: Added 12 Shortcut Indexes
- **Files:** `DB_project_handoff/plms/r3/build/ddl.py` → rebuilt `DB_project_handoff/plms/r3/sql/03_indexes.sql`
- **Problem:** Common actions — like searching a car plate at the kiosk, checking open parking sessions, or checking failed logins — were reading the **entire table** every time.
- **Fix:** Added 12 smart indexes (shortcuts):
  - **Plate shortcut (`IX_VEHICLE_PLATE_NORM`):** Helps the kiosk find a car plate even if the driver types small letters or removes spaces.
  - **Open-cars-only shortcuts (`IX_SESSION_OPEN_VEH`, `IX_SESSION_OPEN_SPACE`):** Only store the ~12 cars parked *right now*, ignoring thousands of old finished sessions.
  - **10 other shortcuts** for dates, latest sensor status, failed logins, peak hours, active tariffs, maintenance tasks, expiring permits, and reservations.
- **Result:** All 6 main kiosk, fee, and login queries now do **0 full table scans** (they jump straight to the rows).

---

### Part 3: Made the R4 Reports Faster (Same Exact Output)
- **Files:** `DB_project_handoff/plms/r4/build/reports_def.py` → rebuilt `DB_project_handoff/plms/r4/sql/R4_reports.sql`
- **Report 2 (Hourly occupancy — was the slowest report!):**
  - *Before:* Checked **all** old sessions from the whole database (`533 ms`).
  - *After:* Kept only sessions from the last 30 days first, saved the 720 time slots once, and sorted/merged them (`109 ms` — **nearly 5× faster**).
- **Report 3a (Daily revenue, last 14 days):**
  - *Before:* Read all payments of all time 4 times, then filtered the last 14 days at the end.
  - *After:* Filtered the last 14 days **first**, then added up totals before joining country/currency tables (cost `71 → 48`).
- **Reports 3b, 4, and 15 (Monthly revenue, Country EGP, Refunds):**
  - *Before:* Read the `PAYMENT` table **4 times** (and **5 times** in Report 15!).
  - *After:* Read `PAYMENT` **only once**, and added up the money **before** joining the 5 location tables (cost `70–80 → 37–41`, full scans dropped from `19–21` down to `2–3`).
- **Report 5 (Revenue by vehicle type and space type):**
  - *Before:* Joined `PAYMENT`, `PARKING_SESSION`, and `PARKING_SPACE` **twice**.
  - *After:* Joined each table **only once** (cost `58 → 41`).
- **Reports 6 and 7 (Busiest lot, and long stays > 2× average):**
  - *Before:* Scanned the same tables **twice** (Report 6) or ran a slow inner query **twice for every row** (Report 7).
  - *After:* Used window functions (`MAX(...) OVER ()` and `AVG(...) OVER (...)`) to finish in **one pass** (Report 6 cost `30 → 14`; Report 7 cost `41 → 15`).
- **Report 9b (Cars that parked in every lot in Egypt):**
  - *Before:* Re-ran a 4-table join over and over inside a loop (`73.4 ms`).
  - *After:* Saved the small list of Egypt lots and car visits once (`/*+ MATERIALIZE */`), so it runs in **`4.1 ms`** (**17× faster**).
- **Report 16 (Under-used lots < 40%):**
  - *Before:* Checked tariffs for *all* lots first, then removed busy lots at the end. Also wrapped `exit_time` inside `NVL(...)` which blocks indexes.
  - *After:* Removed busy lots **first**, then checked tariffs only for under-used lots, and wrote `exit_time IS NULL OR exit_time >= ...` (cost `46 → 30`).

---

### Part 4: Removed Slow Loops From Views
- **File:** `DB_project_handoff/plms/bonus/sql/07_views.sql`
- **Problem:** Several views ran a **separate mini-query for every single row**. For example, `v_drawer_expected` ran 2 mini-queries for each of 180 cash drawers (= 360 queries!).
- **Fix:** Replaced those loops with simple `LEFT JOIN`s so Oracle computes all rows together in one go. Also changed `v_report_revenue_monthly` to read `PAYMENT` once instead of 4 times.
- **Result:**
  - `v_drawer_expected`: cost **`179 → 15`** (12× lower), time **`13.3 ms → 4.7 ms`**.
  - `v_ticket_lost`: cost **`46 → 3`** (15× lower).
  - `v_missing_children`: time **`22.2 ms → 1.9 ms`** (11× faster).

---

### Part 5: Cut Extra Queries in Fee, Kiosk & Trigger Code
- **Files:** `11_exit_fee.sql`, `12_kiosk.sql`, `04_triggers.sql`
- **Exit fee (`11_exit_fee.sql`):** Combined 4 small queries into **1** query, and used normal joins instead of calling helper functions again and again.
  - *Result:* Pricing 100 stays dropped from **`122.8 ms → 61.1 ms` (2× faster)**, exact same money (`3962.77`).
- **Kiosk (`12_kiosk.sql`):** Used to search the car plate **twice** (once to count, once to fetch). Now it searches **once** using our new plate index, and stops immediately (`ROWNUM = 1`) when checking if already paid.
- **Space status (`04_triggers.sql`):** `proc_refresh_space_status` used to calculate a space's status **twice** for every space. Now it calculates it **once**, checks the clock once, and stops on the first match (`ROWNUM = 1`).

---

### Part 6: Faster Python GUI Queries
- **File:** `DB_project_handoff/plms/bonus/gui/plms_db.py`
- Used a bind variable (`:lim`) for row limits so Oracle can save and reuse the query plan.
- Remembered (cached) user permissions per screen so the GUI does not ask Oracle the same permission question over and over.

---

## 4. Results Table (Before vs. After)

| Item | Before | After | What Improved |
|---|---:|---:|---|
| Tables known to Oracle optimizer | `0 / 78` | **`78 / 78`** | No more blind guessing |
| Report 2 (30-day hourly occupancy) | `533.3 ms` | **`108.8 ms`** | **4.9× faster** |
| Report 8 (Permit + Reservation) | cost `64` | **cost `8`** | **8× cheaper** |
| Report 9b (All Egypt lots) | `73.4 ms`* | **`4.1 ms`** | **17× faster** |
| Report 15 (Refunds by method) | `21` full scans | **`2` full scans** | **10× fewer scans** |
| `v_drawer_expected` view | cost `179` | **cost `15`** | **12× cheaper** |
| `v_ticket_lost` view | cost `46` | **cost `3`** | **15× cheaper** |
| `v_missing_children` view | `22.2 ms` | **`1.9 ms`** | **11× faster** |
| 6 Kiosk / Fee / Login queries | `1–2` full scans | **`0` full scans** | All use indexes |
| `fn_exit_fee` (100 sessions) | `122.8 ms` | **`61.1 ms`** | **2× faster** |

*\*Report 9b took `73.4 ms` once real table stats were turned on, before saving the small helper lists once.*

---

## 5. Easy Script to Say to the TA (20 Seconds)

> *"Query optimization makes Oracle return the exact same data in a much faster way. We did 4 main things from Chapters 18 and 19:*
> 1. *We gathered table stats (`DBMS_STATS`) for all 78 tables so Oracle stops guessing.*
> 2. *We added 12 smart indexes — like a plate index for the kiosk and tiny indexes for open sessions only — so our main queries do 0 full table scans.*
> 3. *We rewrote slow reports and views so they filter early, read `PAYMENT` once instead of 4 times, and avoid slow row-by-row loops.*
> 4. *We checked the plans with `EXPLAIN PLAN` and passed all 10 automated tests — every report still gives the exact same rows."*

---

## 6. How to Run the Checks Yourself (Git Bash)

```bash
# 1. Rebuild the database (adds indexes, fast queries, and stats)
export SQLCL="/c/sqlcl/bin/sql.exe"
DB_project_handoff/plms/r3/build/rebuild.sh

# 2. Run all 10 tests
PY=python DB_project_handoff/plms/run_all_gates.sh
```

---

## 7. Status

- **Database rebuild (`rebuild.sh`):** **Fixed** — 0 errors in all 14 SQL files.
- **All 10 test gates (`run_all_gates.sh`):** **Fixed** — all 10 passed (every report matches its relational algebra).
- **Word/PDF printouts (`Makany_R4_reports.docx/.pdf`, `PLMS_R3_SQL_code.pdf`):** **Not checked** — rebuild those before printing if you want the updated SQL in the printed PDF.
