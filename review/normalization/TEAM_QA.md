# Normalization: questions the TA may ask, with short answers (for the team, not printed)

Source: R3 section 6 (`r3/Makany_R3_mapping_normalization.pdf`), `rules/normalization.md`, and the review in this folder. Status: **Partly** (one independent analysis done; the answers were written from the model and the rules, not yet read by every member).

**1. Is every table in 3NF?**
76 of 78. PAYMENT and PAYMENT_TRANSACTION are below 3NF on purpose. In PAYMENT, tax_amount can be computed from base_amount, discount_value and the tax rate. In PAYMENT_TRANSACTION, the amount of an attempt equals the payment total. We store them for the legally rounded receipt and for bank reconciliation. The risk is a hand edit; the TAX row is frozen (R20) and the check_data gate recomputes both columns for every row.

**2. What is the difference between a snapshot and a denormalization?**
A snapshot is a value frozen when an event happened (the fine on a violation, the price paid at booking). Its source can change later, but the event must keep what it had, so it depends on its own row's key and there is no transitive dependency. A denormalization is a value that can always be recomputed from other columns and is kept for speed or convenience (tax_amount, space_status). It needs a stated reason, risk and control.

**3. Why do you store space_status and DEVICE.parking_lot_id?**
They are copies across tables. space_status lets the availability board read one column per space; TRG_SPACE_STATUS and a scheduled job keep it right. DEVICE.parking_lot_id is the only lot link of kiosks and OTHER devices; TRG_DEVICE_LOT rejects a lot that disagrees with the space or gate. Inside their own relation no non-key column determines another, so those two relations stay in 3NF.

**4. PARKING_SESSION.tariff_id: is it not derivable from the space and the entry time?**
Yes. We store it so that editing the TARIFF dates later cannot reprice an old stay, and so the fee function needs one lookup. R08 checks it equals the lookup at entry. The amount itself is frozen in PAYMENT.base_amount.

**5. Tariffs are versioned, but TARIFF_RULE prices are edited in place. Why?**
Prices are edited in place on purpose. Every money fact a customer was charged is frozen in PAYMENT, INVOICE_LINE, RESERVATION or VIOLATION (BR-04). Tariff dates are versioned only because R02 and R08 need a valid-at-time lookup.

**6. In VEHICLE_TYPE_RATE the multiplier depends only on the vehicle type in your sample data. Is that a partial dependency?**
Not by meaning. FR-36: each tariff prices each vehicle type, so a mall tariff and an airport tariff may use different multipliers. The sample data uses one value per type. The space-type multiplier is stored once on SPACE_TYPE because it is the same everywhere. If the team decides vehicle rates never differ per tariff, the column moves to VEHICLE_TYPE.

**7. Your tariffs all have the same four bands. Does from_minute determine to_minute?**
In the sample, yes; by meaning, no. A band belongs to one tariff, and each tariff may define its own bands. The key is (tariff_id, from_minute).

**8. zone_name is always "Zone " plus the code. Is that a derived column?**
In the sample data, yes: the generator builds it. By meaning a zone name is free text (a lot can call a zone "Disabled Parking").

**9. Every employee works in the lot of the supervisor. Is parking_lot_id redundant?**
No rule forces it, so it is an independent fact (an employee can be transferred). No trigger links the two.

**10. What did you do with derived attributes?**
The 16 derived attributes in the ERD (session duration and state, reservation state, whether a permit expired, invoice totals, ...) are not stored. They are computed by queries and by views such as V_PERMIT_STATUS and V_PAYMENT_TOTAL (BR-05). Only the values in R3 section 6.3 are stored on purpose.

**11. Is the schema in BCNF?**
Not claimed. 3NF is the target. For example, in OPERATOR_PHONE phone_number may determine parking_operator_id, which 3NF allows because the target is a key attribute.

**12. PAYMENT has nine nullable foreign keys. Is that not a design problem?**
Guideline 3 asks for few NULLs. Four of them form an exclusive arc (session, reservation, permit, violation): a CHECK allows exactly one (BR-03). The others (tax, coupon, discount, device, drawer) are optional by meaning. The alternative is a billable-item supertype, which costs one more table and a join.

**13. What is 1NF here and where did you use it?**
No composite, multivalued or nested attributes. Phones of customers and operators, and the photos of violations and incidents, are separate tables (the 4 multivalued-attribute tables). Employees, corporate contacts and merchants have a single phone by design.

**14. How did you find the functional dependencies?**
From the meaning of the columns and the requirements (Lecture 6), table by table, in R3 section 6.4. As a second check, `r3/build/check_fd.py` scans the live data for dependency candidates; 56 turned up, and each was judged by meaning (about 40 were coincidences of the small sample).
