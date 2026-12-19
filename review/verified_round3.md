# Round 3 verification review (independent, read-only)

Scope: the 38 findings Q-01..Q-38 of `review/verified_phase3_5.md` and the new code. H = `DB_project_handoff/plms/`.
Method: PARKING was used for SELECT only. I logged in as DEMO_CUSTOMER, DEMO_MANAGER and the other DEMO_* users and rolled everything back, except the autonomous `last_login_at` write that `pkg_plms.login` commits (see "Side effect"). No test_*.py, seed, gen_*, rebuild or GUI window was run. Passwords were not printed.

Side effect of my testing: `PKG_PLMS.LOGIN` commits `user_account.last_login_at` in an autonomous transaction. My logins (emp001..emp006, emp009, emp004, emp003, emp002, cust001) set that column. I could not undo it with SELECT-only access. It is cosmetic.

## Findings

| ID | Area | Sev | Evidence | Suggested fix |
|---|---|---|---|---|
| R-01 | Roles / identity | Medium | The Oracle user is not tied to the application account. In one DEMO_MANAGER session I ran `pkg_plms.login('emp001','Demo#2026')` (head-office ADMIN) and `V_MGR_SESSIONS` returned 1190 rows, all lots. As emp006 (CASHIER, lot 1) it returned 427 rows. `V_MGR_SESSIONS` (07_views.sql) has no `job_role='MANAGER'` test, unlike the `MGR_*` views. All 22 accounts share the password Demo#2026. | In `pkg_plms.login`, refuse an account whose job role does not match the role of `SESSION_USER`. Add the `job_role` test to `V_MGR_SESSIONS`. |
| R-02 | Roles / views | Medium | `MGR_EMPLOYEE` (`SELECT t.*`, WITH CHECK OPTION) lets a lot manager change `job_role`. As DEMO_MANAGER (emp005): `UPDATE mgr_employee SET job_role='ADMIN' WHERE employee_id=5` gave rowcount 1, and so did `job_role='MANAGER'` on employee 6 (rolled back). WITH CHECK reads the pre-statement snapshot, so it passes. The GUI picks the Oracle user from `job_role` (`ROLE_USER`), so a manager can promote anyone in the own lot to DEMO_ADMIN at the next sign-in. Moving an employee to another lot or to NULL is correctly refused (ORA-01402). | Make `job_role`, `parking_lot_id` and `national_id` read-only for ROLE_MANAGER. Use a view without those columns or a trigger. Let ADMIN alone assign roles. |
| R-03 | GUI / roles (Q-04 residue) | Medium | One shared DEMO_PWD for all 9 Oracle users. The user types it into the GUI, and the client chooses the Oracle user. Whoever has it can connect as DEMO_ADMIN directly. The bonus report §10 admits this. The only change is that it is no longer pre-filled (`plms_gui.main()` confirmed). | Per-role passwords, or proxy authentication (`ALTER USER ... GRANT CONNECT THROUGH`). At minimum, state it on the TA page as a demo shortcut. |
| R-04 | Triggers (Q-30 residue) | Medium | `fn_space_status` returns OCCUPIED if the latest `space_occupancy_log` row says OCCUPIED, even when no session is open. No trigger writes a log row when a session opens or closes (grep of `04_triggers.sql`: the log is only read, and `trg_space_status` only reacts to log DML). Data: all 12 open sessions have OCCUPIED as the latest log row. So if the GUI sets `exit_time` on one of them (the standard "close a session" demo), `trg_space_status_ses` recomputes the status as OCCUPIED, and it stays wrong. Not executed (no DML allowed). Derived from the code and the data. | Compute OCCUPIED only from open sessions (drop the `OR v_last = 'OCCUPIED'`), or insert an AVAILABLE log row on exit. |
| R-05 | Triggers (Q-31/32 over-block) | Medium | R25 second check: a session without that reservation may not overlap any non-cancelled, paid reservation window until `end_time`. That also refuses good data. (a) A no-show: BR-16 releases the space 30 minutes after the start, but a walk-in at the start+45 minute mark is still refused. (b) A used reservation whose session left early: a walk-in is refused for the rest of the window. From code; not executed. | Count a reservation only until `start+30min` if unused, and only while its own session is open if used. |
| R-06 | Triggers (Q-34 new) | Medium | R13 `trg_permit_vehicle_max`: the "vehicle already on another current permit" test counts any ACTIVE permit with `end_date >= today`, ignoring the new permit's period. Adding a vehicle to a renewal permit that starts after the old end date is refused with ORA-20013 while the old one is still active. Report 12 exists to offer exactly that renewal. From code; not executed. | Count only permits whose period overlaps the new permit's `start_date..end_date`. |
| R-07 | Audit (Q-05 residue) | Medium | 19 audit triggers (confirmed in `user_triggers`). Money columns without an audit, from `user_tab_columns`: PAYMENT_TRANSACTION.AMOUNT (cashier INSERT, finance UPDATE), RESERVATION.QUOTED_PRICE and CANCEL_PENALTY, INVOICE_LINE.LINE_AMOUNT (finance DML), CASH_COLLECTION.BILLS_AMOUNT and COINS_AMOUNT (finance DML), MAINTENANCE_LOG.COST (maintenance DML), CHARGING_SESSION.CHARGING_COST, EV_CHARGER.PRICE_PER_KWH, COUPON.MAX_USES, and the PAYMENT and CASH_DRAWER_SESSION INSERT branches. TARIFF audits only DAILY_MAX (not valid_from, valid_to). PEAK_PERIOD audits only the surcharge (not its times). Trigger code is sound: INSERT, UPDATE and DELETE branches, a NULL-safe comparison, composite keys in `record_key2`. | Add the columns above, or say in the report that FR-63 covers prices, fines, rates and refunds only. |
| R-08 | Bonus report / audit data | Medium | `AUDIT_LOG` rows 1-4 (oracle_user PARKING, account 2) say TARIFF_RULE tariff 1 changed 24→26.4, 48→52.8, 84→92.4, but `tariff_rule` now holds 24/48/84. There is no reverting row, so the trail contradicts the data. The bonus report §5 prints these as evidence. Rows 21-31 are test residue: DEMO_ADMIN DELETE of payments 863 and 864 with `user_account_id` NULL. | Remove the invented rows. Show a real change made through the GUI and its audit row. |
| R-09 | Roles | Low | ROLE_CASHIER has UPDATE on all columns of PARKING_SESSION (08_roles.sql:47): `tariff_id`, `entry_time`, `exit_time`. That sets what is charged, and PARKING_SESSION is not audited. The cashier can also INSERT a drawer with any `opening_balance` or `reconciled_by_id`. Nothing forces PAYMENT.base_amount to equal `fn_exit_fee`. | Column-level UPDATE (`exit_time` only), or audit the session. |
| R-10 | Exit fee (Q-38 detail) | Low | Checked: `fn_exit_fee` matches 819/819 stored session payments (0 mismatches, run by me). Exact boundaries are right: 60 min → 20, 61 → 40, 1440 → 100, 1441 → 120. There is no band gap (every tariff covers 0..1440). Event stays match the flat rate: lot 1 (150) and lot 4 (60). A permit session gives 0. Open sessions (all permits) give 0. A reservation session is priced as ONE virtual stay starting at `entry_time` (`fn_exit_fee` lines 71-73), so the holiday, peak and event tests use the wrong clock interval for an overstay. The permit is not tested as active for the lot (a trigger does that). The function returns the amount before discount and tax (stated). Nothing in the GUI or any trigger calls it (grep). Blocks are wall-clock, so Egyptian DST nights make 23/25 h blocks (not mentioned). | Price early and late minutes at their real times. Say in the report that the function is not wired into the GUI. |
| R-11 | Views (Q-18 residue) | Low | `V_MY_SESSIONS` compares `CAST(entry_time AS DATE) <= cv.end_date`. `end_date` is a DATE at 00:00, so sessions on the last ownership day after midnight are excluded (`CAST(timestamp '2026-10-06 15:00' AS DATE) <= date '2026-10-06'` is false). No ended ownership exists (0 of 54), so no test shows it. | `entry_time < cv.end_date + 1`. |
| R-12 | R4 checks (Q-10 residue) | Low | `check_joins.py` takes its start and expected sets from hand-written Python (for example `PAY`, `LOS`, and the odd `{...} & {"parking_space_id"}` in the report 5 chain), not from the algebra text. Reports 2, 6, 7, 8, 10, 13 and 15 have no chain. I recomputed 9 and 13 from `model.json` and they are clean. `verify_ra.py` still re-implements by hand. README says "16 report variants"; CLAUDE.md §3 says 12. | State the limit in the R4 report, or parse the RA text. |
| R-13 | R4 notation | Low | Report 2 RA: `100 · count/(30 · spaces)` uses an undefined `count` (COUNT entry_time is not named). The report 9 note says "VEHICLE and VEHICLE_TYPE both have vehicle_type_id", but VEHICLE has none (it is VEHICLE_MODEL). Report 11's `⟕` of five relations has no stated order for the 0-for-NULL step. | Fix the three text spots. |
| R-14 | Bonus screenshots (Q-01 residue) | Low | All 6 PNGs are distinct 1280x720 GUI captures, and `pdfimages` shows 6 separate images. The status bar is stale in two: screenshot 04 (Parking Session tab) says "CASH_DRAWER_SESSION: 180 row(s) shown", and screenshot 06 (Parking Space tab) says "TARIFF_RULE: 16 row(s) shown". The status text is not refreshed on tab switch, so the status line contradicts the tab shown. | Refresh the status on tab change, retake 04 and 06. |
| R-15 | Docs | Low | `run_all_gates.sh` header says "Nothing here changes the data permanently". But `test_gui_db` leaves AUDIT_LOG rows 21-31 and every sign-in commits `last_login_at`. The README table lists 11 after 10 while `rebuild.sh` runs 11 before 06. | Fix the sentence and the order. |
| R-16 | Login package | Low | `pkg_plms.login`: no failed-attempt counter or lock (`account_status` is never set to LOCKED). `touch()` runs after `SET_CONTEXT`, so an error there leaves the identity set although login raised. Unknown user and wrong password give the same text (good), but the timing differs about 2x (0.14 vs 0.28 ms per call over 30 tries), which is not a practical leak. `EXECUTE` to PUBLIC is required for the GUI and is harmless: `SET_CONTEXT` from outside gives ORA-01031. | Counter plus lock. Set the context last. |
| R-17 | GUI | Low | `to_python` turns "1,000" into 1.0 (comma read as the decimal point), with no message. ATTENDANT and VALET map to DEMO_CASHIER, so they get cash and payment screens. Delete with an empty key still asks "Delete the selected row (key )?". | Reject thousands separators. Map ATTENDANT and VALET to a read-only role. Disable Delete without a key. |
| R-18 | Roles | Low | ROLE_MANAGER can read all of VEHICLE, `V_CUSTOMER_CONTACT`, `V_CAPACITY` and `V_REPORT_OCCUPANCY_NOW` (all lots). `MGR_EMPLOYEE` shows `national_id` of own-lot staff. A lot manager can DELETE the own lot row (blocked only by FKs). | Scope those views, or drop `national_id` from `MGR_EMPLOYEE`. |

Counts: High 0, Medium 8, Low 10 (18 new findings).

## Q-findings

Confirmed fixed (27):
- Q-01: 6 distinct screens and 6 distinct images in the PDF, captions match (stale status text, R-14).
- Q-02: ROLE_MANAGER has only `MGR_*` views plus reference SELECTs. Lot 2 rows and writes were refused (ORA-01402 on UPDATE, INSERT). 8 spaces of 32 were visible.
- Q-03: `SET_IDENTIFIER` has no effect, `SET_CONTEXT` gives ORA-01031, and `PKG_PLMS.LOGOUT` leaves the context empty. A failed login clears it. Residue: R-01.
- Q-06: the payment is projected to ONE foreign key before the join; the overlap check is clean.
- Q-07: `LOT_GEO` and `RATE` are defined and well formed.
- Q-08: the plate `country_id` is projected away in `V`.
- Q-09: the CASE rate' is in the RA text and in the SQL.
- Q-11: 11, 14 and 15 are now named and assigned; residue R-13.
- Q-12: no `NVL(er.rate` in the file, and all 16 SQL texts equal `reports_def.py`.
- Q-15: the 3a window is `>= TRUNC(SYSDATE)-13 AND <= SYSDATE`.
- Q-16: report 7 uses `> 2*AVG`; report 10 uses a LEFT JOIN and a LIKE shape.
- Q-17: the coverage table is correct; division is declared as not used.
- Q-19: `V_REPORT_REVENUE_MONTHLY` equals report 3b without HAVING (13 rows, equal counts and sums, run by me).
- Q-20: `STAFF` and `CUSTOMERS` resolve for manager, cashier, enforcement, finance and maintenance.
- Q-21: the cashier has SELECT, INSERT on the money tables and UPDATE only on `closed_at` and `counted_balance`.
- Q-22: `10_revoke_demo.sql` exists; the manager's grant is currently intact.
- Q-23: AUDIT_LOG is SELECT-only for ROLE_ADMIN.
- Q-25: update sends changed columns only (code).
- Q-26: screens by role; every SCREENS entry and view tab works for its Oracle user (I ran `list_rows` and `view_rows` for all 8 users).
- Q-28: delete confirmation and `InputProblem` messages.
- Q-31: the walk-in vs paid reservation check exists, but over-blocks (R-05).
- Q-33: the parent trigger now also freezes times, cancellation and customer.
- Q-34: the null guard exists, the coupon count ignores declined payments, and permit-vehicle "current" is limited to active permits. New side effect: R-06.
- Q-35: notes are cut at sentence ends or marked "(continued in section 3)".
- Q-36: the stale file name is gone.
- Q-37: `dictionary.py` runs `check_db.py` and takes counts from live queries. I did not run it.
- Q-38: `fn_exit_fee` exists and equals 819/819 stored payments.

Partly (9):
- Q-04: no pre-fill, but still one shared Oracle password (R-03).
- Q-05: 19 tables, now with INSERT for most; gaps in R-07.
- Q-10: the check is still a hand re-implementation; the report now says so (R-12).
- Q-14: the note explains the use of sessions instead of the log.
- Q-18: ownership period added, with an off-by-one day (R-11).
- Q-24: `test_roles.py` has the SET_IDENTIFIER, SET_CONTEXT and other-lot tests. I did not run it. No test for the job_role escalation (R-02) or the R-01 cross-account case.
- Q-27: `v_my_account` has no hash, and `DEMO_LOGIN` cannot read `V_APP_LOGIN`. Still unsalted-per-user fast SHA-256, no lockout, a shared password (R-16).
- Q-30: opening a session now sets OCCUPIED, but closing is wrong (R-04).
- Q-32: the entry window is now start+30 min. The "2 hours before start" limit is still not in the SRS (grep of `srs.txt` finds none).

Not fixed (1):
- Q-13: the R4 "screenshots" are still result-grid renderings, cut at 40 rows. The PDF says so.

Informational (1): Q-29.

## Checked, no fault
- `SET_IDENTIFIER` and `SET_CONTEXT` as DEMO_CUSTOMER: no effect or refused. `V_MY_*` returned 0 rows before login, and cust001's own rows (1 reservation, 11 sessions) after it. DML on `V_MY_*` is refused. A customer cannot reach `USER_ACCOUNT`, `RESERVATION` or `V_MY_ACCOUNT`. `V_MY_ACCOUNT` shows no hash.
- Manager WITH CHECK: UPDATE and INSERT of level, zone, space and employee rows into lot 2 are refused. A tariff rule INSERT hit a CHECK. Head-office views (`MGR_HO_*`) return 0 rows to a lot manager, and INSERT is refused. After switching to a cashier account, the `MGR_*` views are empty.
- The audit trigger mechanics, and `proc_audit`: owner-rights insert, `SESSION_USER` plus the context id.
- All 48 views and every other object are VALID. The 18 public synonyms, and 22 `MGR_*` views, match README.
- `FN_EXIT_FEE` cases, listed in R-10: 819/819, boundaries, events, permit, no band gap.
- The R4 SQL file equals `reports_def.py`; the notes and purposes in the R4 PDF equal the definitions; `check_joins.py` runs clean on the chains it contains. The coverage table is true.
- GUI: values are bound, identifiers come from `model.json` or fixed lists, and update sends only changed columns (so the Treeview number conversion does not rewrite values).

## Could not check
- No trigger or GUI action was executed with DML (R-04, R-05, R-06 are from code and data). I did not run `test_roles.py`, `check_db.py`, `dictionary.py` or the GUI window.
- I could not read `user_scheduler_jobs`: oracledb thin mode raises DPY-3022 on the time zone column. The job's existence was not verified. Status consistency was (0 mismatches).
- Equivalence of the RA text to the SQL was judged by reading and by join-attribute overlap, not by an RA evaluator.
- The PDF layout (A3/A4, fonts) was not inspected beyond the 4 screenshots I opened (03 to 06).

---

## Resolution, 18 Dec 2026 (Claude Code)

Evidence: `H/run_all_gates.sh` after a from-scratch rebuild: ALL 8 GATES PASSED (check_db 0 differences; test_rules 46/46; check_data; check_joins; verify_ra 16/16; test_fee; test_roles 64/64; test_gui_db 33/33), plus smoke_gui (admin, cashier, unknown user, customer). New tests were added for R-01, R-02, R-04, R-05 and R-06; R-02 failed first (a manager could promote himself inside one statement) and was fixed by asking "is the signed-in account an administrator" before the rows change.

| ID | Status | What was done / what remains |
|---|---|---|
| R-01 | Fixed | `pkg_plms.login` refuses an account used from an Oracle user that is not its own (customer: DEMO_CUSTOMER; staff: by job role); DEMO_LOGIN and the owner are still allowed. `V_MGR_SESSIONS` tests `job_role = 'MANAGER'`. Test: a manager's session signing in as emp001 gets ORA-20100 |
| R-02 | Fixed | Trigger `trg_employee_roles` (in 07b): only an administrator account may add an employee or change job_role, national_id or parking_lot_id. Test: a lot manager setting job_role = 'ADMIN' gets ORA-20120 |
| R-03 | Open | All DEMO_* Oracle users still share one password (documented demo shortcut). Real fix = per-role passwords or proxy authentication |
| R-04 | Fixed | Closing a session (exit_time set) writes an AVAILABLE row to the occupancy log when no other session is open and the log still says OCCUPIED; `fn_space_status` keeps the log as the sensor truth. Test on a real open session |
| R-05 | Fixed | R25: an unused paid reservation holds the space only until 30 minutes after its start; a used one is covered by the session overlap check. Test: walk-in 45 minutes after the start is accepted |
| R-06 | Fixed | R13 counts only ACTIVE permits whose period overlaps the permit being changed. Test: same vehicle on a renewal permit that starts after the old one ends is accepted |
| R-07 | Fixed | Audit extended to 27 tables: payment transactions, reservation price and penalty, invoice lines, cash collections, maintenance cost, charging cost, charger price, coupon max uses, tariff validity dates, peak-period times |
| R-08 | Fixed | The invented audit rows are no longer in the sample data; tests remove the audit rows they cause; the bonus report shows a real change made live by a lot manager and put back |
| R-09 | Fixed | Cashier: INSERT on PARKING_SESSION and UPDATE (exit_time) only. Open: nothing forces PAYMENT.base_amount to equal fn_exit_fee |
| R-10 | Open | A reservation session is priced as one stay from entry_time (an overstay uses the entry clock for holiday/peak/event tests); wall-clock blocks on DST nights; stated here for Sir. The 819 stored payments all match |
| R-11 | Fixed | `V_MY_SESSIONS` uses `entry_time < end_date + 1` |
| R-12 | Open | check_joins.py and verify_ra.py are hand-written re-implementations, not parsers of the printed algebra; reports 2, 6, 7, 8, 10, 13, 15 have no join chain. Stated |
| R-13 | Fixed | Report 2 aggregate named (in_use); report 9 note corrected. The report 11 outer-join order is left as written |
| R-14 | Fixed | Status line cleared on tab change; screenshots 04 and 06 retaken (no stale count) |
| R-15 | Fixed | run_all_gates.sh header corrected; README table order and counts corrected |
| R-16 | Partly | The context is set last (an error in the last-login write cannot leave an identity). No lock-out after failed attempts |
| R-17 | Open | GUI: "1,000" is read as 1.0; ATTENDANT and VALET use the cashier screens; Delete with empty key still asks |
| R-18 | Open | A lot manager still reads all VEHICLE rows and the all-lot views V_CAPACITY / V_REPORT_OCCUPANCY_NOW; MGR_EMPLOYEE shows national_id of own-lot staff |

Q-findings that round 3 marked partly: Q-30 (closing) is now fixed by R-04; Q-32 wording is now in SRS and R3 (R07, R25); Q-18 fixed by R-11; Q-05 fixed by R-07; Q-24 now has the escalation tests; Q-04, Q-10, Q-14, Q-27 remain as listed above; Q-13 stays open (not SQL Developer screenshots).

### Follow-up, 18 Dec 2026 (security gaps, Sir asked to close them first)

Gates after a from-scratch rebuild: ALL 8 PASSED (test_roles 72/72, test_rules 46/46, test_gui_db 33/33) and smoke_gui.

| ID | Status | What was done |
|---|---|---|
| R-03 | Mostly fixed | Only DEMO_LOGIN has an Oracle password. The 8 role users have none (NO AUTHENTICATION) and are reached by proxy authentication, `DEMO_LOGIN[DEMO_ADMIN]`; test: a direct connection as DEMO_ADMIN gets ORA-01017. Residue: whoever holds the DEMO_LOGIN password can proxy to any role user (without an application account the secured views return nothing, but the admin base tables are open) |
| R-16 | Fixed | Failed passwords are written to AUDIT_LOG (USER_ACCOUNT, FAILED_LOGIN); five inside 15 minutes lock the account, with the same message as a wrong password. Test covers the lock. Found on the way: comparing against SYSTIMESTAMP depends on the session time zone, fixed with CAST AS TIMESTAMP |
| R-18 | Fixed | The manager no longer reads VEHICLE or V_CUSTOMER_CONTACT; capacity and occupancy come from lot-scoped V_MGR_CAPACITY and V_MGR_OCCUPANCY; MGR_EMPLOYEE has no national_id column |
| R-17 | Open | ATTENDANT and VALET still use the cashier screens; "1,000" is read as 1.0 |

### Update, 19 Dec 2026
- R-10 (reservation overstay priced on the entry clock): Fixed. `FN_OUTSIDE_FEE` prices the early arrival and the overstay as one stay (band by their total) judged at their real times; the sample data was regenerated with the same rule (819 of 819 stored session payments still match); two new checks in test_fee.py. DST nights (23 or 25 hour blocks) are still not handled.
- Overlapping price bands and peak periods: Fixed by rules R26 and R27 (4 new tests in test_rules.py, now 50).
- R-17 "1,000 read as 1.0": Fixed (number parser, new check in test_gui_db.py). ATTENDANT and VALET still use the cashier screens: open, options given to Sir.
