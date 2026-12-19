# PLMS work flow (set 18 Dec 2026, approved by Sir)

Why: an earlier session said the project had no mistakes. A fresh review then found 82 rows of errors. "Done" must mean
"checked by something other than the person who built it, with evidence".

Scope split (Sir, 18 Dec): Claude builds every phase it can finish, one after another, until the project is delivered.
Sir and the team then review the code and print. No day-by-day schedule; Claude does not manage that part.

## The loop, for every phase
1. **Build** from the single source (`r2/model.json`, `review/counts.json`). Generated files are never edited by hand.
2. **Machine checks** (the gate): Oracle runs the scripts with zero errors; database counts equal `counts.json`
   (78 tables, 132 FKs, 125 CHECKs, 6 unique indexes); every sample row loads; every report runs and returns rows.
3. **Negative tests**: each rule (R01-R24, arcs, UNIQUE, FK) is tried with a bad row, which Oracle must reject.
4. **Independent review**: a fresh agent that did not build the phase reads the spec, `rules/*.md` and the output only,
   and lists faults in `review/verified_<phase>.md`. No finding is dismissed without a reason.
5. **Fix, then re-run steps 2-3.** Then write the phase status.

## Rules
- One source of truth. No number is typed by hand into a document.
- Generated, not hand-written: tables, constraints, indexes, data dictionary. Hand-written (highest risk, most checks): triggers, sample data, reports.
- A model change goes through `r2/build/model.py`, then everything is regenerated and cross-checked. No file is patched alone.
- Status words: **Fixed/Done** (evidence named), **Partly** (remainder stated), **Open**, **Not checked**.
  The words "no mistakes", "all correct", "ready" are not used.
- Each phase ends with a short list: built / checked and result / NOT checked / open.
- Agents run on Sonnet with Opus advising (Sir's choice).

## Phases
1. DDL + indexes + 24 triggers in Oracle (counts, negative tests for R01-R24)
2. Egyptian sample data (loads clean, every report has rows)
3. Data dictionary (generated; 78 tables and 433 columns present)
4. R4: 16 reports + relational algebra + screenshots (each runs; RA checked against `rules/relational_algebra.md`)
5. Bonus: views, synonyms, 7 roles + GRANT/REVOKE denied-action demo, GUI on ~8 tables (each role tested)
6. Whole-project independent review and a clean-up pass, then hand-over to Sir.
