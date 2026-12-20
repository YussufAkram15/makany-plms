# PLMS R2: ERD notes for the team (defend these in the TA discussion)

The ERD is drawn in the textbook (Elmasri and Navathe) ER notation the doctor asked for, the same style as the COMPANY schema figure: rectangles, diamonds and attribute ovals, with 1 / N / M cardinality ratios and double lines for total participation. DECIDED by Sir on Dec 13: this 1/N style is the one to print, because it is the style followed in the labs. The (min,max) version was dropped.

Files in this folder:
- `plms_erd_A3.pdf`: 12 A3 landscape pages. Page 1 is an overview map of all entity types and relationships, colored by group. It is dense (text about 5 pt), so it shows the shape of the whole model, not the details. Pages 2 to 12 are the readable ERD: one page per group (A to K) with every attribute oval and every 1 / N / M label.
- `plms_erd.drawio`: the same 12 pages as editable draw.io pages (app.diagrams.net or the desktop app).
- `er_conceptual.json`: the conceptual ER model behind the drawing (71 entity types, 119 relationship types, weak entities, M:N relationships, 4 multivalued attributes, 15 derived attributes).
- `model.json`, `attributes.csv`, `relationships.csv`: the relational model for R3 (78 tables, 431 attributes, 130 foreign keys; updated Dec 13 after applying the lecture rules and adding the 2 photo tables). The schema, data dictionary and DDL come from these.
- `plms_erd_crowsfoot_A3.pdf`, `plms_erd_crowsfoot.drawio`: the earlier crow's foot version (from before the Dec 12 fixes). Not for submission; keep it only as a picture of the R3 tables.
- `../r3/plms_mapping_A3.pdf`: the relational mapping diagram (Figure 5.7 style), and `../r3/PLMS_R3_mapping_normalization.docx` / `.pdf`: mapping by Lab 4 steps, 1NF to 3NF with worked examples, the final 3NF relations and open items.
- `build/model.py` (edit the model here), `build/chen.py` (draws the ER pages in 1/N by default; `NOTATION=minmax` gives the dropped (min,max) version as plms_erd_minmax_*), `build/mapping.py` (mapping diagram), `build/report.py` (mapping and normalization document). Rebuild:
  `python3 -I build/model.py <r2 folder>` then `python3 -I build/chen.py <r2 folder> <r2 folder>/build <out folder>`.
  If you edit the draw.io file by hand, re-export the PDF from draw.io (File > Export as > PDF, A3 landscape) and tell the team, because the model files will then be out of date.

## 1. Notation (put this paragraph in the report)
Elmasri and Navathe ER notation (Chen) with cardinality ratios and participation lines, as in the labs.
- Rectangle: entity type. Double rectangle: weak entity type.
- Diamond: relationship type. Double diamond: identifying relationship of a weak entity, joined by a double line (total participation).
- Oval: attribute. Underlined: key attribute. Dashed underline: partial key of a weak entity. Dashed oval: derived attribute. An oval with its own ovals: composite attribute.
- 1, N or M next to an entity on a relationship line: the cardinality ratio (how many of that entity one instance on the other side can relate to). A double line from an entity to a diamond: total participation (every entity of that type must take part). A single line: partial participation.
- Role names (for example Supervisor / Supervisee) label recursive relationships and relationships between the same two types.
- The DEVICE hierarchy is an EER specialization: circle with `d` (disjoint), single line from DEVICE (partial), subset symbol on each subclass line.
- Foreign keys are not drawn as attributes. In the ER model a foreign key is the relationship itself; it appears as a column only in the R3 schema.
- Grey dashed rectangles on a group page are entity types from another group. Their attributes are on their own page. Each relationship is drawn once, on the page of the entity that holds its foreign key.

## 2. How the ratios and participation lines were decided
Every 1:N relationship comes from one foreign key, so the rule is mechanical and easy to defend. For parent P and child C (C holds the FK):
- Ratio: 1 on P's side and N on C's side. For a 1:1 relationship (FK + UNIQUE) it is 1 and 1.
- C's line is double (total) if the FK is NOT NULL, single (partial) if it is nullable.
- P's line is single (partial) if a P can exist with no C, double (total) only when the SRS says it cannot (table below).
- The `trace` column in `relationships.csv` gives the FR/BR behind every relationship.

Total participation (double line) on the parent side, each because the SRS requires it:
| Parent -> child | Why |
|---|---|
| COUNTRY -> CITY | FR-02: a country is stored to locate lots; a country with no city is useless |
| PARKING_LOT -> PARKING_LEVEL, GATE, OPERATING_HOURS | FR-08, FR-10, FR-07: a lot has levels, at least one gate and its opening hours |
| PARKING_LEVEL -> PARKING_ZONE, PARKING_ZONE -> PARKING_SPACE | FR-08: the hierarchy lot > level > zone > space |
| TARIFF -> TARIFF_RULE | FR-36: a tariff with no duration band cannot price anything |
| MONTHLY_PERMIT -> PERMIT_VEHICLE | FR-50, BR-09: a permit lists 1 to 3 plates |
| PAYMENT -> PAYMENT_TRANSACTION | FR-53: every payment has at least one attempt |
| INVOICE -> INVOICE_LINE | FR-55: an invoice has at least one line |
Oracle cannot enforce "at least one child" with a FK. Say so: it is enforced by the application or a deferred trigger.

Weak entity types (no key of their own in the ER; identified by owner + partial key):
| Weak entity | Owner (identifying relationship) | Partial key |
|---|---|---|
| OPERATING_HOURS | PARKING_LOT (OPENS) | weekday |
| TARIFF_RULE | TARIFF (HAS_BAND) | from_minute |
| HOLIDAY | COUNTRY (OBSERVES) | holiday_date |
| INVOICE_LINE | INVOICE (CONTAINS) | line_no |
In R3 each still gets a surrogate id (team rule: one numeric id per table), with UNIQUE(owner_id, partial key). That is the standard mapping step for weak entities with a surrogate added.

M:N relationship types with attributes (drawn as diamonds, become junction tables in R3):
| Relationship | Between | Attributes on the diamond | R3 table |
|---|---|---|---|
| OFFERS | PARKING_LOT, AMENITY | none | LOT_AMENITY |
| RATES | TARIFF, VEHICLE_TYPE | multiplier | VEHICLE_TYPE_RATE |
| ALLOCATED_TO | SPECIAL_EVENT, PARKING_LOT | allocated_spaces, flat_rate | EVENT_ALLOCATION |
Other link tables stay entity types because the same pair can repeat over time, which a relationship instance cannot (a date is part of their unique key): CUSTOMER_VEHICLE, PERMIT_VEHICLE, EMPLOYEE_SHIFT, CORPORATE_ALLOCATION, WAITLIST, EXCHANGE_RATE.

Derived attributes (dashed ovals, never stored): PARKING_SESSION duration_min and session_state, RESERVATION reservation_state, MONTHLY_PERMIT is_expired, PAYMENT total_amount, COUPON times_used, CORPORATE_ALLOCATION quota_used, WAITLIST position, TICKET is_lost, PARKING_LOT / PARKING_LEVEL / PARKING_ZONE capacity (FR-14), DEVICE last_service_date (FR-20), CASH_DRAWER_SESSION expected_balance (FR-57), VIOLATION payment_status (FR-60).
Composite attribute: full_name (first_name, last_name) on CUSTOMER and EMPLOYEE.

The 12 one-to-one relationships (FK + UNIQUE): PARKING_SPACE-EV_CHARGER, PARKING_SPACE-SENSOR, PARKING_SESSION-PLATE_RECOGNITION_EVENT, EMPLOYEE-USER_ACCOUNT, CUSTOMER-USER_ACCOUNT, RESERVATION-PARKING_SESSION, PARKING_SESSION-TICKET, TICKET-LOST_TICKET_REPORT, PARKING_SESSION-VALET_REQUEST, ACCESS_CREDENTIAL-ACCESS_CREDENTIAL (REPLACES), PARKING_SESSION-PAYMENT, VIOLATION-PAYMENT.

Recursive relationships with role names: BRANCH_OF (Head office / Branch) on PARKING_OPERATOR, SUPERVISES (Supervisor / Supervisee) on EMPLOYEE, REPLACES (Original / Replacement) on ACCESS_CREDENTIAL. Each has CHECK id <> parent id in R3. CONVERTS_FROM / CONVERTS_TO (From / To) are two relationships between EXCHANGE_RATE and CURRENCY.

## 2a. ER to relational mapping (Lab 4 steps; full detail in ../r3/PLMS_R3_mapping_normalization.pdf)
1. Strong entity types -> one table each, key -> PK.
2. Weak entity types (OPERATING_HOURS, TARIFF_RULE, HOLIDAY, INVOICE_LINE) -> PK = owner key + partial key, FK to the owner ON DELETE CASCADE.
3. 1:1 -> FK on the total (mandatory) side, plus UNIQUE. No 1:1 is total on both sides, so nothing is merged. Both-partial ones (reservation-session, plate read-session) use a nullable UNIQUE FK, not a third table.
4. 1:N -> FK on the N side; NOT NULL when that side is total. 32 optional FKs allow NULL (Lecture 5 style; Lab 4's third table is listed as a TA question).
5. M:N (OFFERS, RATES, ALLOCATED_TO) -> LOT_AMENITY, VEHICLE_TYPE_RATE, EVENT_ALLOCATION with PK = both FKs.
6. Ternary -> none; multi-way facts with their own attributes are entity types.
7. Unary -> recursive FK: PARKING_OPERATOR.head_office_id, EMPLOYEE.supervisor_id, ACCESS_CREDENTIAL.replaces_credential_id.
Multivalued attributes -> OPERATOR_PHONE, CUSTOMER_PHONE (PK = owner key + phone_number), VIOLATION_PHOTO, INCIDENT_PHOTO (PK = owner key + photo_url). Employee and merchant phones stay single columns (one work number; a table would be reducible).
Specialization (DEVICE) -> Elmasri option 8A: a DEVICE table plus one table per subclass, each keyed by device_id (PK and FK).
Derived attributes are not mapped; they become view columns (bonus views). INVOICE.invoice_total is now derived (sum of the lines) and no longer stored.
Counts: 71 entity types + 3 M:N + 4 multivalued = 78 tables. FKs: 116 from 1:1 and 1:N + 6 from M:N + 4 from multivalued tables + 4 subclass keys = 130.

## 2b. Exclusive arcs
The ER notation has no arc symbol, so these rules are listed here and enforced in R3 by CHECK on one row:
| Table | Columns | Rule |
|---|---|---|
| PAYMENT | parking_session_id, reservation_id, monthly_permit_id, violation_id | exactly one (BR-03) |
| PAYMENT | coupon_id, discount_id | at most one |
| PAYMENT | device_id (kiosk), cash_drawer_session_id | at most one |
| PARKING_SESSION | reservation_id, monthly_permit_id | at most one (FR-40) |
| MONTHLY_PERMIT | customer_id, corporate_account_id | exactly one (FR-49) |
| INVOICE | customer_id, corporate_account_id | exactly one |
| INVOICE_LINE | parking_session_id, reservation_id, monthly_permit_id | exactly one (FR-55) |
| NOTIFICATION | reservation_id, monthly_permit_id, violation_id | exactly one |
| MAINTENANCE_TASK | device_id, parking_space_id | exactly one |
| USER_ACCOUNT | employee_id, customer_id | exactly one |
| BLACKLIST | vehicle_id, customer_id | at least one |
| DISCOUNT | discount_percent, discount_amount | exactly one (attributes, not FKs) |
Oracle pattern for "exactly one": `CHECK ((CASE WHEN a IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN b IS NOT NULL THEN 1 ELSE 0 END) = 1)`.


## 3. 3NF check
Method: tables with a single-column PK are in 2NF automatically. The 11 tables with a composite PK (4 weak, 3 M:N, 4 multivalued tables) were checked so that every non-key column needs the whole key. For 3NF, each non-key attribute was checked for a dependency on another non-key attribute. Worked 1NF -> 2NF -> 3NF examples are in ../r3/PLMS_R3_mapping_normalization.pdf.

Fixed during the check:
- INCIDENT had parking_session_id and parking_lot_id: lot depends on the session (session > space > zone > level > lot), a transitive dependency. INCIDENT now links to the vehicle and the lot it happened in; the session is found by time if needed.
- MONTHLY_PERMIT had corporate_allocation_id: the allocation is determined by (corporate account, plan's lot), so it was replaced by corporate_account_id (also matches FR-49).
- Payment channel (kiosk / cashier / online) is not stored; it is derived from which of device_id / cash_drawer_session_id is filled.
- Totals are not stored: payment total = base_amount - discount_value + tax_amount; quota used, coupon uses, waitlist position, permit Expired, session Open/Closed, reservation state and ticket Lost are all derived (SRS BR-05, decisions.md "Derived states").

Kept on purpose (not 3NF violations, but be ready to explain):
| Attribute | Why it stays |
|---|---|
| PARKING_SESSION.tariff_id | BR-14: the tariff valid at entry is frozen for the stay. Recomputing it later could pick a new tariff. Historical snapshot. |
| PAYMENT.tax_amount, discount_value; VIOLATION.fine_amount; INVOICE_LINE.line_amount (INVOICE.invoice_total is now derived, not stored) | BR-04: money already charged must not change when a rate or tax changes later. Snapshot of a past fact, not a dependency on current data. |
| PARKING_SPACE.space_status | BR-05: the only cached status, for the live availability board. Kept consistent by triggers on session, block and maintenance. |
| DEVICE.parking_lot_id | A sensor's lot is also reachable through its space. Kept so devices without a space or gate (OTHER) still have a lot; a trigger checks that it matches. |

## 4. Rules that need triggers (a CHECK sees one row only)
BR-06/FR-47 no overlapping reservations for a space; BR-08 one tariff per zone at a time; BR-07 voucher valid only at its merchant's lot; refunds total <= amount paid; a replacement credential belongs to the same permit; a corporate permit's plan lot has an allocation for that company and the quota is not exceeded unless overflow_allowed = 'Y' (BR-12); DEVICE lot matches its space or gate; space_status updates (BR-05); at-least-one-child rules in section 2.

## 5. Choices the SRS does not settle (defaults used; change in model.py if the team disagrees)
- Peak periods belong to a tariff (PEAK_PERIOD.tariff_id), so each zone's tariff can have its own peak hours. Alternative: global peak periods per lot.
- Holiday price factor sits on HOLIDAY (per country and date), matching R1 v1.1 FR-37. Alternative: per tariff.
- PARKING_LOT links to PARKING_OPERATOR (the SRS lists operators but never says who runs a lot).
- Corporate permits: held by the corporate account (FR-49); counted against the CORPORATE_ALLOCATION of the plan's lot.
- Reservation payment rule (BR-15/16) is still pending Sir's decision. The ERD supports every option: PAYMENT can point to a reservation, and PARKING_SESSION can point to the reservation it used.

## 6. Suggested split for the TA discussion (each member must explain their boxes)
| Member | Groups | Entities | Attributes |
|---|---|---|---|
| 1 (leader) | A Company and geography, K System + overall diagram and model file | 9 | 51 |
| 2 | B Facility, E Vehicles | 14 | 63 |
| 3 | C Devices and maintenance (ISA), J Violations and incidents | 14 | 78 |
| 4 | D People, F Sessions and tickets | 13 | 84 |
| 5 | G Pricing, plus INVOICE and INVOICE_LINE | 13 | 70 |
| 6 | H Reservations and monthly parking, I Payments and cash (without invoices) | 11 | 86 |
Everyone should be able to answer sections 2 and 3 for their own boxes.
