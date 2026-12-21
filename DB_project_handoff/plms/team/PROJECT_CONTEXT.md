# Parking Lot Management System (PLMS): project context for AI assistants

Give this whole file to your AI assistant before asking it to work on the project, so it works from the same decisions as the rest of the team. Last updated: 13 December 2026.

## 1. The course and the hand-in
- Course: Database Systems, E-JUST, Fall 2026, CNC Section 2. Instructor: Dr. Mohamed Issa (course code CNC 314). Textbook: Elmasri and Navathe.
- Project: No. 2, Parking Lot Management System. Official description: "A system for managing parking facilities, spaces, vehicles, tickets, and payments in real time. It tracks available and occupied spots across multiple lots, issues entry tickets, calculates fees based on duration and vehicle type, supports reservations for premium or monthly parking, and records all payment transactions. The system also generates occupancy analytics and revenue reports to help operators optimize space utilization and pricing."
- Team: 6 students (the spec says 5; the TA approved 6).
- Hand-in: printed hard copy on 23 December 2026, with a cover page that has a table of the team members (No., Name, ID, Lab). The TA discusses it with us in the lab, at practical and theoretical levels, so every member must be able to explain their part.
- Stack: Oracle Database Free + SQL Developer; draw.io for diagrams; Python CustomTkinter + python-oracledb for the GUI.
- Style rules for anything we write: sample data is Egyptian (names, cities, EGP); times are written in 12-hour format (8:00 AM).

## 2. What the spec asks for
- R1: Business and system requirements specification; stakeholders and their requirements.
- R2: ERD built from the functional requirements, printed on A3.
- R3: Database schema and the full data dictionary.
- R4: Reports using SELECT (DQL), each printed with its relational algebra and a screenshot of the output. Must use aggregates, set operators, conditions and joins.
- Bonus (marked on ALL items together, not any one): GUI with ALL DML statements; enhancements to the GUI or DB; views and synonyms; user control (roles).

## 3. Status (13 Dec 2026)
| Part | Status | Files |
|---|---|---|
| R1 SRS | v1.1 done, synced to the 78-table model. Only the cover names and IDs are missing. | SRS_v1.1.pdf / .docx |
| R2 ERD | Done in the labs' 1/N style, waiting for team review. | plms_erd_A3.pdf, plms_erd.drawio |
| Mapping + 3NF (start of R3) | Done: 78 tables, 431 columns, 130 foreign keys, all in 3NF. | plms_mapping_A3.pdf, PLMS_R3_mapping_normalization.pdf |
| R3 DDL, data dictionary, sample data | Not started. | |
| R4 16 reports + relational algebra + screenshots | Not started. | |
| Bonus GUI, views, synonyms, roles | Not started. | |
| Printing | Not started. | |

## 4. Requirements summary (from SRS v1.1)
- 72 functional requirements FR-01 to FR-72 in groups: company and geography, facility, devices, people, vehicles, sessions and tickets, pricing, reservations and permits, payments, violations, system, application (FR-69 GUI with all DML, FR-70 PL/SQL fee function, FR-71 kiosk with QR pass, FR-72 live lot map).
- Stakeholders: customer (driver), corporate account manager, operator management, lot manager, cashier and gate attendant, valet attendant, enforcement officer, maintenance technician, finance officer, merchant, system administrator. Every FR has at least one owner.
- 7 non-functional requirements. NFR-07 (performance) was added on 21 Dec after the indexes, statistics and EXPLAIN PLAN cases were built and could be shown.
- Fee formula (BR-01): (1) tariff of the space's zone valid at entry, frozen for the stay (BR-14); (2) duration price from tariff rules for each 24-hour block; (3) multiply by the vehicle-type and space-type multipliers; (4) a special event's flat rate replaces steps 5 and 6; (5) holiday factor, then peak surcharge; (6) cap each block at the daily maximum; (7) add blocks, subtract merchant voucher minutes; (8) add tax, round to 2 decimals. Worked example in the SRS: 141.08 EGP.
- Oracle roles (Section 8): ROLE_ADMIN, ROLE_MANAGER, ROLE_CASHIER, ROLE_ENFORCEMENT, ROLE_MAINTENANCE, ROLE_FINANCE, ROLE_ANALYST, ROLE_FLOOR. Roles get SELECT on views, read through synonyms, not on base tables.
- 16 planned reports (Section 9): 1 current occupancy per lot and zone (JOIN, GROUP BY, COUNT); 2 occupancy rate by hour; 3 daily and monthly revenue per lot (SUM, HAVING); 4 revenue per country in EGP (join exchange rates); 5 revenue by vehicle type and space type; 6 top 10 busiest lots (FETCH FIRST); 7 sessions longer than their lot's average (nested subquery); 8 customers with a permit and a reservation (INTERSECT); 9 vehicles registered but never parked (MINUS); 10 contact list of customers and employees (UNION); 11 reservation no-show rate (outer join, CASE); 12 permits expiring in 30 days; 13 unpaid violations (NOT EXISTS); 14 cashier drawer variance; 15 refunds by payment method; 16 under-used lots with price suggestions.

## 5. Decisions already made (do not change without the team)
- Reservations are paid at booking. At exit the session charges only time outside the reserved window plus extras like valet. Cancellation is refunded minus a penalty; a no-show is not refunded. The space is released 30 minutes after the reservation start if no session opens.
- A parking session can point to the reservation or the permit it uses (at most one).
- A monthly permit is held by exactly one customer or one corporate account, and covers 1 to 3 vehicles.
- Peak periods belong to a tariff (per zone), not to the whole lot. Holiday price factor sits on HOLIDAY.
- Every parking lot has an operator (PARKING_LOT.parking_operator_id NOT NULL).
- Derived values are not stored: session Open/Closed (from exit_time), reservation state, ticket Lost, permit Expired, invoice total (sum of its lines), payment total, lot/level/zone capacity, coupon uses, quota used, waitlist position. On the ERD they are dashed ovals.
- Values kept on purpose (snapshots, not 3NF violations): PARKING_SESSION.tariff_id (BR-14), PAYMENT.tax_amount and discount_value, VIOLATION.fine_amount, INVOICE_LINE.line_amount (BR-04: charged money must not change later), PARKING_SPACE.space_status (BR-05, the only cached status, kept correct by triggers), DEVICE.parking_lot_id (checked by trigger).
- Multivalued attributes (become their own tables): operator phones, customer phones, violation photos, incident photos. Employee and merchant phones stay single columns (the doctor does not want tables that can be reduced).
- Keys: strong entities use a numeric surrogate key <entity>_id (natural keys like plate number stay UNIQUE). The 11 weak, M:N and multivalued tables use composite primary keys (Lab 4).
- Optional 1:N and both-partial 1:1 relationships use a nullable FK (Lecture 5), not Lab 4's separate third table. History link tables (CUSTOMER_VEHICLE, PERMIT_VEHICLE, EMPLOYEE_SHIFT, CORPORATE_ALLOCATION, WAITLIST, EXCHANGE_RATE) keep their own id with UNIQUE(fk, fk, date) because the same pair can repeat over time.
- DEVICE specialization (CAMERA, PAYMENT_KIOSK, EV_CHARGER, SENSOR): disjoint, partial; mapped with Elmasri option 8A (a DEVICE table plus one table per subclass sharing its key).
- Times of day (OPERATING_HOURS, PEAK_PERIOD) are stored as minutes after midnight (0 to 1440); displayed in 12-hour format.
- ERD notation: DECIDED 13 Dec 2026: Chen notation (Elmasri) with 1/N/M cardinality ratios and double lines for total participation, because that is the style followed in the labs. The (min,max) version was dropped. 12 A3 pages: an overview plus 11 group pages.

## 6. Exclusive-or rules (CHECK constraints in R3)
- PAYMENT: exactly one of session, reservation, monthly permit, violation (BR-03); at most one of coupon, discount; at most one of kiosk device, cash drawer session.
- PARKING_SESSION: at most one of reservation, permit.
- MONTHLY_PERMIT and INVOICE: exactly one of customer, corporate account.
- INVOICE_LINE: exactly one of session, reservation, permit (FR-55).
- NOTIFICATION: exactly one of reservation, permit, violation. MAINTENANCE_TASK: exactly one of device, space. USER_ACCOUNT: exactly one of employee, customer. BLACKLIST: at least one of vehicle, customer. DISCOUNT: exactly one of percent, amount.
- Oracle pattern: `CHECK ((CASE WHEN a IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN b IS NOT NULL THEN 1 ELSE 0 END) = 1)`.

## 7. Rules that need triggers
No overlapping reservations for a space (BR-06); one tariff per zone at a time (BR-08); a voucher is valid only at its merchant's lot (BR-07); refunds total no more than the amount paid; a replacement credential belongs to the same permit; corporate permit quota per lot unless overflow_allowed = 'Y' (BR-12); a device's lot matches its space or gate; space_status updates (BR-05).

## 8. The 78 tables (primary key in brackets)
71 ERD entity types + 3 M:N tables (OFFERS = LOT_AMENITY, RATES = VEHICLE_TYPE_RATE, ALLOCATED_TO = EVENT_ALLOCATION) + 4 multivalued tables = 78. Weak entities: OPERATING_HOURS, TARIFF_RULE, HOLIDAY, INVOICE_LINE.

**A. Company and geography** (8): PARKING_OPERATOR(parking_operator_id), OPERATOR_PHONE(parking_operator_id,phone_number), CURRENCY(currency_id), COUNTRY(country_id), EXCHANGE_RATE(exchange_rate_id), CITY(city_id), DISTRICT(district_id), TAX(tax_id)

**B. Facility** (10): PARKING_LOT(parking_lot_id), OPERATING_HOURS(parking_lot_id,weekday), PARKING_LEVEL(parking_level_id), PARKING_ZONE(parking_zone_id), SPACE_TYPE(space_type_id), PARKING_SPACE(parking_space_id), GATE(gate_id), SPACE_BLOCK(space_block_id), AMENITY(amenity_id), LOT_AMENITY(parking_lot_id,amenity_id)

**C. Devices and maintenance** (10): DEVICE(device_id), CAMERA(device_id), PAYMENT_KIOSK(device_id), EV_CHARGER(device_id), SENSOR(device_id), CHARGING_SESSION(charging_session_id), PLATE_RECOGNITION_EVENT(plate_recognition_event_id), GATE_OVERRIDE(gate_override_id), MAINTENANCE_TASK(maintenance_task_id), MAINTENANCE_LOG(maintenance_log_id)

**D. People** (9): CUSTOMER(customer_id), CUSTOMER_PHONE(customer_id,phone_number), CORPORATE_ACCOUNT(corporate_account_id), CORPORATE_ALLOCATION(corporate_allocation_id), EMPLOYEE(employee_id), SHIFT(shift_id), EMPLOYEE_SHIFT(employee_shift_id), BLACKLIST(blacklist_id), USER_ACCOUNT(user_account_id)

**E. Vehicles** (4): VEHICLE_TYPE(vehicle_type_id), VEHICLE_MODEL(vehicle_model_id), VEHICLE(vehicle_id), CUSTOMER_VEHICLE(customer_vehicle_id)

**F. Sessions and tickets** (5): PARKING_SESSION(parking_session_id), TICKET(ticket_id), LOST_TICKET_REPORT(lost_ticket_report_id), VALET_REQUEST(valet_request_id), SPACE_OCCUPANCY_LOG(space_occupancy_log_id)

**G. Pricing** (11): TARIFF(tariff_id), TARIFF_RULE(tariff_id,from_minute), VEHICLE_TYPE_RATE(tariff_id,vehicle_type_id), PEAK_PERIOD(peak_period_id), HOLIDAY(country_id,holiday_date), SPECIAL_EVENT(special_event_id), EVENT_ALLOCATION(special_event_id,parking_lot_id), DISCOUNT(discount_id), COUPON(coupon_id), MERCHANT(merchant_id), VALIDATION_VOUCHER(validation_voucher_id)

**H. Reservations and monthly parking** (6): RESERVATION(reservation_id), SUBSCRIPTION_PLAN(subscription_plan_id), MONTHLY_PERMIT(monthly_permit_id), PERMIT_VEHICLE(permit_vehicle_id), ACCESS_CREDENTIAL(access_credential_id), WAITLIST(waitlist_id)

**I. Payments and cash** (7): PAYMENT(payment_id), PAYMENT_TRANSACTION(payment_transaction_id), INVOICE(invoice_id), INVOICE_LINE(invoice_id,line_no), REFUND(refund_id), CASH_DRAWER_SESSION(cash_drawer_session_id), CASH_COLLECTION(cash_collection_id)

**J. Violations and incidents** (6): VIOLATION_TYPE(violation_type_id), VIOLATION(violation_id), VIOLATION_PHOTO(violation_id,photo_url), INCIDENT_TYPE(incident_type_id), INCIDENT(incident_id), INCIDENT_PHOTO(incident_id,photo_url)

**K. System** (2): NOTIFICATION(notification_id), AUDIT_LOG(audit_log_id)

## 9. Lecture rules the doctor expects (Lectures 3 to 10, Lab 2, Lab 4)
- ERD: rectangles, diamonds, ovals; keys underlined; weak entities double rectangle with dashed partial key and double identifying diamond; multivalued attributes double ovals; derived attributes dashed ovals; role names on recursive relationships. Foreign keys are not drawn on the ERD.
- Mapping: follow the Lab 4 steps in order: strong entities, weak entities, 1:1, 1:N, M:N, multivalued attributes, n-ary, then specialization.
- Normalization: 3NF must be applied and shown (1NF, 2NF, 3NF with worked examples).
- SQL: DDL with all constraints (PK, FK, UNIQUE, CHECK, NOT NULL, DEFAULT), queries with joins, aggregates, GROUP BY/HAVING, UNION/INTERSECT/MINUS, EXISTS/NOT EXISTS, subqueries, DML; relational algebra for every report (including division where it fits).

## 10. Questions still open for the TA
1. Whether more than one A3 page is allowed for the ERD.
2. Whether Lab 4's third-table rule for optional 1:N is required, or a nullable FK is fine.

## 11. Suggested split for the TA discussion (each member explains their own boxes)
| Member | Groups |
|---|---|
| 1 | A Company and geography, K System, overall diagram |
| 2 | B Facility, E Vehicles |
| 3 | C Devices and maintenance, J Violations and incidents |
| 4 | D People, F Sessions and tickets |
| 5 | G Pricing, plus INVOICE and INVOICE_LINE |
| 6 | H Reservations and monthly parking, I Payments and cash |

## 12. Next steps
1. Team reviews the ERD, mapping and SRS (files in the "Team review - Dec 13" folder).
2. R3: Oracle DDL scripts in order (create tables, constraints, triggers, sample data), the data dictionary for all 78 tables, Egyptian sample data.
3. R4: the 16 reports with relational algebra and screenshots.
4. Bonus: views and synonyms for the reports, the 7 roles with GRANT/REVOKE, and the CustomTkinter GUI with INSERT, UPDATE and DELETE on the core tables.
5. Print everything with the cover page.

## 13. Instructions for your AI assistant
- Follow the decisions in section 5 and the table list in section 8. Don't rename tables or columns; if a change seems needed, say so and explain why so the team can decide.
- Write Oracle SQL (Oracle Database Free), not MySQL or PostgreSQL.
- Explain the reason for every design choice and the alternatives, because we have to defend it in front of the TA.
- Use Egyptian sample data and 12-hour times.
