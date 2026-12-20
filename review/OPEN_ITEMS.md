# Open items (not fully fixed)

Status words: **Partly** = changed but not complete, **Open** = not changed (many are limits stated in the Bonus report), **Not checked**. Everything marked Fixed is left out, and so are Low-severity items (about 40 small polish items: wording, layout, optional model answers). The full review reports (evidence, what was checked) are kept by the author; ask if you need one.

Last updated 20 Dec 2026 (evening).

## R1 SRS and spec (01_srs_spec)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| A-04 | Medium | Partly | The lifecycle rules "Closed session never reopened", "Lost and Void are final", "cancelled reservation cannot be restored", "Appro | SRS 5.2 now says which rules are triggers and which are kept by the screens and the kiosk package; limit added to the Bonus report. No new triggers. |
| A-06 | Medium | Open | The business objectives are not referenced anywhere else (grep "BO-" in content.js: only the 6 definition lines). No FR, BR or rep | No objective-to-requirement traceability column (BO-1 to BO-6). |
| A-08 | Medium | Open | Spec: "5 students (no less & no more)". The SRS states the TA approved 6, and the cover leaves TA and date blank (config.json `ta` | Cover page TA name and date blank; proof of the TA's approval of 6 members is not in the folder. Sir to supply. |

## R2 ERD, mapping, 3NF (02_erd_mapping_3nf)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| B-02 | Medium | Partly | PAYMENT_TRANSACTION.amount equals the payment total (base_amount - discount_value + tax_amount) on 907 of 907 attempts, including  | PAYMENT_TRANSACTION.amount is listed as a deliberate cache and checked by check_data; nothing in the database forces the equality. |
| B-04 | Medium | Open | Page 1 is the only "whole system" page. At 140 dpi the relationship lines run straight through unrelated entity boxes and across g | Which ERD page 1 to print is the TA question 13; decision with Sir (he chose the original page 1). |
| B-06, B-07, B-08, B-09, B-10 |  | Open |  | Low items; R2_notes.md still has old numbers (it is not printed). |

## R3 DDL, dictionary, data (03_ddl_dictionary_data)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| C-03 | Medium | Partly | 127 of 433 column descriptions only restate the column name ("Email.", "Tax reg number.", "Iso code.", "Free minutes.", "Length cm | 30 tables have a purpose note. 127 column descriptions that only repeat the name and the 70 FK template sentences are unchanged. |
| C-04 | Medium | Open | TICKET note: "permit/ANPR entries have no ticket". Data: 1,190 tickets for 1,190 sessions, including the 356 permit sessions (`cou | TICKET note says permit entries have no ticket; data has a ticket for every session. |
| C-05 | Medium | Open | (a) All 200 CASH payments have an APPROVED PAYMENT_TRANSACTION with a gateway_ref (GW0000002 ...); the comment says the row is an  | Cash payments carry an approved gateway transaction. |
| C-07 | Medium | Open | No format/domain CHECK on identifying text: CUSTOMER/EMPLOYEE.national_id (digits only, 10 or 14), VEHICLE.plate_number (pattern,  | No format CHECKs on national_id or plate. |
| C-08 | Medium | Open | Single-row consistency CHECKs missing although data already satisfies them: PAYMENT `discount_value <= base_amount` (data: 0 viola | Extra single-row CHECKs not added. |
| C-09 | Medium | Open | 32 spaces in total: every zone has exactly 2 spaces, every lot 8 (City Stars Parking, a mall lot, has 8). 1,190 sessions, 356 perm | 8 spaces per lot (demo size). |
| C-10 | Medium | Open | Permit sessions: Mon 80, Tue 55, Wed 69, Thu 75, Fri 77, Sat 0, Sun 0. Peak periods (PEAK_PERIOD) run Sunday to Thursday and the d | Permit sessions only Monday to Friday. |
| C-11 | Medium | Open | All 180 drawers open at exactly 06:00, 176 close at exactly 23:00 (a 17-hour session) although the cashier's SHIFT is Morning 06:0 | Drawers all open 6:00 AM and close 11:00 PM. |
| C-14 | Medium | Open | TICKET.ticket_status: all 1,190 ACTIVE (VOID never), even the 4 tickets with a lost-ticket report. CUSTOMER_VEHICLE.end_date: NULL | Unused states (VOID tickets, ended ownerships) remain. |
| C-15 | Medium | Open | Sessions run 2026-10-01 to 2026-12-18 15:30 only (313 / 456 / 421 per month, December partial). 12 sessions are still open, all en | Sample data ends 18 Dec; 12 sessions stay open on the TA day. |

## Rules and triggers (04_rules_triggers)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| D-02 | High | Partly | **No serialization: double booking possible.** Two sessions, A with an uncommitted INSERT: `INSERT INTO reservation(customer_id,ve | R01 and R25 lock the space and vehicle row first. The other compound triggers (R02, R10 to R13, R24, R26, R27) are not serialized. |
| D-04 | Medium | Open | R19 says "a block may not overlap a reservation". It is checked only when the **block** is written. A reservation over an existing | Reservation over an existing block is accepted. |
| D-05 | Medium | Open | Rules are checked only on the child. After sessions exist these are all ACCEPTED: `UPDATE monthly_permit SET end_date=DATE '2026-1 | Rules R03, R06, R08 are checked on the child side only. |
| D-06 | Medium | Open | R04 compares refunds with `base_amount - discount_value + tax_amount` of the payment at the time of the refund only. After a refun | Edits to a payment after a refund are not re-checked. |
| D-07 | Medium | Open | Lifecycle rules written in the SRS that have no enforcement: (1) "An Approved transaction is final": `UPDATE payment_transaction S | 'Approved transaction is final' and similar lifecycle rules have no trigger (stated as a limit). |
| D-08 | Medium | Open | **Capacity is counted at "today", not at the permit's period.** `permit_status='ACTIVE' AND end_date >= TRUNC(SYSDATE)` ignores `s | R10 and R12 count at today's date, so a renewal can be refused. |
| D-09 | Medium | Open | A permit's vehicle can be on two ACTIVE permits: add vehicle 36 (already on active permit 1) to a **SUSPENDED** permit (accepted,  | A vehicle can reach two ACTIVE permits through a suspended one. |
| D-10 | Medium | Open | The unique index stops the same customer twice, not two owners of one vehicle: `INSERT INTO customer_vehicle(customer_id,vehicle_i | Two owners of one vehicle are possible. |
| D-11 | Medium | Open | Gaps are allowed on purpose, but nothing makes a tariff complete: `DELETE FROM tariff_rule WHERE tariff_id=1 AND from_minute=60` A | Gaps in price bands allowed (stated in R26). |

## R4 reports (05_r4_reports)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| E-01 | High | Partly | Re-running the SQL "as of" the TA day (22 Dec 10:45) gives different results from the printed images. **3a**: 55 rows become 40 (t | All 18 screenshots re-taken in SQL Developer on 20 Dec. Only 3a, 11, 12, 13, 16 use the date (checked 20 Dec: 1 and 2 give the same rows as of 22 Dec); a retake cannot match a live run on the TA day, so R4 says that another day gives other rows. No retake planned. |

## Fees and payments (06_fee_payments)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| F-01 | High | Open | FR-70 says "the GUI and the reports use the same rule", but `fn_exit_fee` is called only by `pkg_kiosk`. `grep -rn exit_fee bonus/ | Staff payments are not tied to FN_EXIT_FEE; no trigger 'exit requires payment' (stated as a limit). |
| F-03 | Medium | Open | Kiosk always writes `discount_value = 0`, never reads vouchers or coupons. BR-01 step 7 (deduct voucher minutes, then discount) is | Kiosk always charges discount 0 (stated as a limit). |
| F-04 | Medium | Open | (a) Voucher value rule is not in the SRS and not in any DB function. Reverse-engineered from the data: value = fee of the **first* | Voucher value rule not in the SRS or in a function. |
| F-05 | Medium | Open | Session lines are gross (= payment base - discount + tax, e.g. 88.41 for payment total 88.41) but reservation lines are net: invoi | Invoice lines mix gross and net. |
| F-06 | Medium | Open | (a) No tax, currency, total or payment status on INVOICE or lines, so it is not a "legal snapshot" with VAT. (b) Corporate invoice | INVOICE has no tax, currency or payment link. |
| F-07 | Medium | Open | The SRS cannot be followed "on paper" for these points; the function chooses silently: band edge (`from < d <= to`, so exactly 60  | Fee conventions are in decisions.md only, not in the SRS. |
| F-10 | Medium | Open | All times are plain local wall-clock. Egypt has DST (as far as I know the 2026 changes are Fri 24 Apr and Thu 29 Oct; I could not  | Daylight saving time is not modelled. |

## Security and roles (07_security_roles)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| G-02 | High | Partly | The one Oracle password `DEMO_PWD` opens every role user. The GUI form asks for it from everybody, including customers and attenda | Gateway password is not a security boundary. Stated in the Bonus report limits. One password for staff, one for the kiosk. |
| G-03 | Medium | Partly | The audit and the employee-role trigger depend on the voluntary `PKG_PLMS.LOGIN`. As DEMO_ADMIN with no login I raised `refund.ref | Audit extended with more columns; rows from sessions that never logged in have no application user. |
| G-05 | Medium | Open | Cashier rights on money inputs. (a) `UPDATE` on VALIDATION_VOUCHER is table-wide: `update validation_voucher set free_minutes=...` | Cashier edits on money (stated as a limit). |
| G-06 | Medium | Open | A signed-in lot manager (emp005, lot 1): `mgr_employee` returns 6 rows, `v_employee_directory` returns 28 rows from all four lots  | Manager can read the staff directory of all lots (stated as a limit). |
| G-07 | Medium | Open | The database records an APPROVED transaction because the caller says "pay"; no receipt or gateway proof exists. KIOSK_PWD (stored  | Kiosk writes an APPROVED transaction itself (stated as a limit). |
| G-08 | Medium | Open | Analysis (not executed, to avoid locking accounts). (a) Lockout as a denial of service: anyone with a connection that may call LOG | Lock-out can be used against others (stated as a limit). |

## GUI code (08_gui_code)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| H-03 | Medium | Partly | Union of all screens = 24 of 78 tables. Admin gets only the 8 CORE tables; not USER_ACCOUNT, EMPLOYEE, TARIFF, DISCOUNT, COUPON, C | Stated in the Bonus report limits (24 of 78 tables; customers read only). Not extended. |
| H-05 | Medium | Partly | Out-of-service path: `KioskApp.__init__` calls `super().__init__()` (a Tk window exists) and then `Kiosk(...)` raises ValueError ( | KioskApp destroys its half-built window before the error is raised. Out-of-service screen not run on screen. |
| H-06 | Medium | Partly | `oracle_message` returns the first line of any Oracle/driver error. Trigger errors (R01-R27, ORA-201xx, kiosk ORA-2013x) are plain | Common constraint errors (ORA-00001, 01400, 02290, 02291, 02292 and others) are shown in plain words with the Oracle text in brackets; not run on screen. |
| H-08 | Medium | Partly | "Idle reset" is a fixed one-minute timeout from when the screen was drawn, not from the last key or click: it is never restarted o | A key press or click restarts the 60 s idle timer; not run on screen. |
| H-09, H-10, H-12, H-13, H-14, H-17 |  | Open |  | 12-hour input in the staff grid, client clock for empty timestamps, date/decimal limits, no search or paging, Treeview value conversion, screenshots of the GUI to be re-s |

## Documents and print (09_documents_print)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| I-01 | High | Open | Cover table is empty: 6 rows with no member name, no student ID, no lab; "Approved team of six: TA ____, date ____". config.json h | Cover data needed from the team (names, IDs, lab, leader, TA). |
| I-02, I-05 |  | Open |  | Monday 21 Dec: retake the date-dependent R4 screenshots, say "first n of m rows shown" where rows are cut, rebuild R4. |
| I-04 | Medium | Open | Text is very small on paper. Median text height from pdftotext -bbox: p1 3.5 pt, p4 5.2 pt, p10 5.7 pt, p5 7.1, p8 6.9, p9 7.0 (p2 | ERD A3 pages with small text (1, 4, 10). |
| I-08, I-10 to I-13, I-17 to I-19 |  | Open |  | Low items (time zone sentence, view descriptions, table widths, Makany mention, screenshot 2, extra SQL page, mapping routing). |

## TA red team (10_ta_red_team)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| J-01 | High | Open | The spec requires exactly 5; the team is 6. SRS A-4 says "the course TA approved this ... the TA and the approval date are written | Cover and the "who explains what" page need the team (names, parts). |
| J-03 | Medium | Partly | Q: "Two cashiers refund the same payment at the same moment, or two vehicles of one permit enter at the same moment: what happens? | R04 now locks the payment row; two refunds at once tested with two sessions (second waits, then ORA-20004). R10, R12, R13, R24 not locked; stated in the Bonus report limi |
| J-04 | Medium | Open | Q: "Show me a car leaving through the cashier screen: where does the amount come from, and what stops the cashier typing 1 EGP?" ` | Stated limit (no trigger ties a staff payment to FN_EXIT_FEE); model answer in decisions.md. |
| J-05 | Medium | Partly | The SRS promises customer screens that run INSERT, UPDATE, DELETE and SELECT on core tables and pay in the app. `DEMO_CUSTOMER` ha | Bonus report now says customers read only and booking/paying is by staff and kiosk; SRS 2.1 text not changed. |
| J-06 | Medium | Open | The sheet was written for "SRS version 1.1". Q2 says "Eleven stakeholders" and "FR-01 to FR-70"; SRS v1.2 section 3 has 12 stakeho | The TA study sheet still follows SRS v1.1 and is not printed. |
| J-08 | Medium | Partly | Q: "Violation 21, 'Parking in a reserved space', plate X at Olaya Tower on 23 Oct 11:08: show me the session." 12 of the 22 violat | Model answer written in decisions.md; the sample violations were not regenerated. |
| J-07, J-09 to J-18 |  | Open |  | Low items; model answers to prepare. |

## Review of the fix batches (11_fix_batch_review)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| K-03 | Medium | Partly | The container shows Cairo time (SYSTIMESTAMP +02:00, DBTIMEZONE +00:00), but only because `/etc/localtime` was changed by hand ins | README_database.md now says the container must run on Cairo time (TZ or /etc/localtime) and how to check it. R4 reports still use SYSDATE (stated, not changed). |
| K-07, K-08, K-10 |  | Open |  | Low items not worked on. |

## Added 20 Dec 2026 (query optimization, QR pass, kiosk)

| ID | Severity | Status | Finding | Note |
|---|---|---|---|---|
| L-01 | Medium | Open | The QR code is the text `MAKANY-QR|customer id|plate`; anyone who knows an id and a plate can type a valid code (the scanner has a manual box). | Accepted by the project lead: an extra for the Bonus, not stated in the printed report. A fix would be a random token per customer (new column `CUSTOMER.QR_TOKEN`). |
| L-02 | Low | Open | Kiosk registration creates every vehicle as the first vehicle model (a sedan); an SUV, van or motorcycle is priced as a sedan. | In decisions.md. |
| L-03 | Low | Open | R25 and `fn_space_status` use the Cairo clock; for the Riyadh lot the protection of a booked space starts one hour late. | Old limit, now also reached by the QR entry. |
| L-04 | Low | Open | R4 reports 3a and 16 use SYSDATE and return no rows after the last date of the sample data. | Changing them means new screenshots and algebra. |
| L-05 | Low | Partly | Run on a display on 20 Dec (late): the kiosk QR flow end to end (registration with phone, entry, the fee, payment, a refused code, the scanner window; `bonus/build/shots_qr.py`, screens 11 to 17) and the staff GUI smoke test (`smoke_gui.py`) both pass; the webcam opened and showed a picture. NOT done: a real e-mail send (the screenshot run replaces the sender by a stub), and reading a QR code from the camera. | One real send to your own address would close it. |
| L-06 | Low | Open | `QR_ENTER` holds the lock on spaces it skipped until the end of its transaction; a booking with only a declined payment or a permit vehicle added after the entry date gives a raw R06/R07 error. | Reviewer finding, Low. |
| L-07 | Low | Open | The e-mail sender account and app password are in the local `.env` of one machine (never committed); the demo works only on that machine. | Decide which computer runs the demo; revoke the app password after the demo. |
| L-09 | Low | Fixed | A stay exactly 3 hours old sits on a price-band edge (bands 0-60, 60-180, 180-480): the fee changes between a quote and a payment seconds later, and the kiosk correctly says "the fee went up". The first QR tests and screenshots used 3 hours and failed on this. | They now use 2 hours (the middle of a band). |
| L-08 | Low | Fixed | KAHRABH's speed claims (5 to 17 times) were measured: the views return the same rows in about the same time. | `bonus/build/measure_optimizer.py`, `bonus/optimizer/README.md`. |
