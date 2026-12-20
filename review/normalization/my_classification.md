# Normalization review: dependency candidates found in the data (20 Dec 2026)

Tool: `DB_project_handoff/plms/r3/build/check_fd.py` (read only). Raw output: `fd_candidates.txt` (2 partial and 54 transitive candidates in 78 tables).
Rule used (Lecture 6 p17 to p22): a dependency seen in a sample is only a candidate. Each one is judged by the meaning of the columns.
Status words: Fixed / Partly / Open / Not checked.

## Judged by meaning, the candidates split into three groups

**A. Sample-data coincidence, no dependency by meaning (about 40 of 56).** The sample has few rows or one pattern, or a NULL pattern of an exclusive arc looks like a dependency.
Examples: DEVICE device_kind <-> manufacturer; GATE gate_name <-> gate_direction; CASH_DRAWER_SESSION opened_at <-> closed_at (all drawers open 6:00 AM and close 11:00 PM, known item C-11);
EMPLOYEE_SHIFT employee_id -> shift_id; OPERATING_HOURS open_minute <-> close_minute; PAYMENT device_id -> (other FKs) and MONTHLY_PERMIT / INVOICE_LINE corporate_account_id -> ... (NULL patterns of the exclusive arcs).
Status: no change needed. Fixed (explained).

**B. Real or possible dependency, already named in R3 section 6.3 / 6.4 as snapshot or deliberate cache.**
- PARKING_SESSION parking_space_id -> tariff_id: the tariff is the one valid for the zone at entry time and is frozen (BR-14). Snapshot. Documented.
- VIOLATION fine_amount (type -> default fine): snapshot of the fine at issue time. Documented.
- INVOICE_LINE line_amount: snapshot. Documented.
- SPACE_OCCUPANCY_LOG parking_space_id <-> device_id: the log records which sensor reported for which space at event time. Documented as snapshot.
Status: Fixed (defended in the document).

**C. Points a TA could still raise (answer prepared, no table change needed).**
1. TARIFF_RULE (tariff_id, from_minute) -> to_minute and PRICE: in the data from_minute -> to_minute holds because all 18 tariffs use the same 4 bands. By meaning a band belongs to one tariff, so there is no partial dependency. Answer: each tariff may define its own bands.
2. VEHICLE_TYPE_RATE (tariff_id, vehicle_type_id) -> multiplier: in the data the multiplier depends on vehicle_type_id alone (5 types, 1 value each across 16 tariffs). By requirement FR-36 each tariff prices each vehicle type, so the multiplier needs both parts. The space-type multiplier, by contrast, is stored once on SPACE_TYPE. Answer: vehicle rates can differ per tariff (a mall tariff versus an airport tariff); if the team decides they never differ, the column would move to VEHICLE_TYPE.
3. PARKING_ZONE zone_name = 'Zone ' || zone_code in all 16 rows: the name is derivable in the sample data. By meaning a zone name is free text. Answer: the sample generator builds the name from the code; the column exists so that a lot can name a zone ("Disabled Parking").
4. EMPLOYEE supervisor_id -> parking_lot_id: all 20 supervised employees work in their supervisor's lot, but no rule enforces it, and a lot manager may supervise staff of one lot only by practice. Answer: parking_lot_id is an independent fact (an employee can be transferred).
5. INVOICE issue_date -> due_date: due_date - issue_date is 30 days (9 invoices) or 14 days (5), so payment terms differ. Not derived.
6. ACCESS_CREDENTIAL monthly_permit_id -> expiry_date: no dependency (0 of 23 credentials expire on the permit's end date).
7. MONTHLY_PERMIT end_date -> permit_status: only ACTIVE and CANCELLED are stored; "expired" is computed by the view V_PERMIT_STATUS, so there is no stored derived status.
8. PLATE_RECOGNITION_EVENT device_id -> direction: DEVICE has no gate column, so a camera does not fix the direction. The claim "device_id does not determine direction" in R3 6.4 is right.

## Open: second independent analysis
A fresh sub-agent analyses every table from the model and the requirements without seeing this file. Its findings are compared below once they arrive.

## Second analysis (independent sub-agent, from meaning only, no data) compared with this file (20 Dec 2026)
Agreement: no 1NF or 2NF defect; the data coincidences in group A are not dependencies; the snapshots in group B are defensible.
New points from the second analysis, all checked against the R3 text:
1. **Fixed.** R3 6.3 said "inside each of these relations no non-key column determines another, so each relation is in 3NF" and 6.5 said "all 78 relations are in 3NF". Wrong for two relations: PAYMENT (tax_amount is determined by base_amount, discount_value and the frozen tax_id) and PAYMENT_TRANSACTION (payment_id, a non-key FK, determines amount). Now: 76 of 78 are in 3NF and these two are below 3NF on purpose, as course rule 8 asks ("do not claim the table is in strict 3NF"). The 3NF column of table 6.4 says "No, on purpose" for the two. PAYMENT_TRANSACTION no longer says "nothing forces it to equal the payment total".
2. **Fixed.** Eight more stored values that follow from a rule are now named in a table in 6.3 (CHARGING_SESSION.device_id, the reservation copy in PARKING_SESSION, the parts inside PAYMENT.base_amount, PAYMENT.tax_id, PAYMENT.payment_method, DEVICE.device_kind, ACCESS_CREDENTIAL.monthly_permit_id) with the trigger that checks each one (R05, R07, R16, R18, R20, R21).
3. **Fixed.** The defence of PARKING_SESSION.tariff_id was weak ("it records which tariff, not an amount"). Now: it records which tariff version was used, so a later edit of the TARIFF dates cannot reprice an old stay; R08 checks it; the amount is frozen in PAYMENT.base_amount because TARIFF_RULE prices are edited in place.
4. **Not changed, stated limit.** Prices (TARIFF_RULE, VEHICLE_TYPE_RATE, DISCOUNT, default_fine, price_per_kWh, plan price) are edited in place while TARIFF and TAX are versioned. Defence in TEAM_QA.md.
5. **Not verified, not written into R3:** the second analysis says a cancellation refund equals paid minus RESERVATION.cancel_penalty (BR-16). The SRS has two wordings of BR-16 and one says the booking fee is not refunded on cancellation, so I left it out until the team confirms which rule is meant (Not checked).
6. **Open, low:** NOTIFICATION has no recipient column, so who was notified is recomputed from today's owner. EMPLOYEE.phone, CORPORATE_ACCOUNT.contact_phone and MERCHANT.contact_phone are single columns (one number by design). AUDIT_LOG stores keys and values as text. CASH_COLLECTION.canister_no: unsure whether a kiosk has one fixed canister; the table note says "drawer or kiosk" but the FK allows kiosks only.
