# -*- coding: utf-8 -*-
"""The R4 reports: purpose, SQL (Oracle), the relational algebra as numbered steps with a plain sentence each, and the explain-sheet text.
Algebra text uses _{...} for subscripts. Notation follows Lecture 10 and the RA lab (rules/relational_algebra.md).
A step is (formula, in words, extra); the extra line is "Computed: ..." or "Note: ..." or empty."""

SHARED = [
    ('LOT_OF_SPACE', '', [
        ('LOT_OF_SPACE ← π_{parking_space_id, parking_lot_id}(PARKING_SPACE * PARKING_ZONE * PARKING_LEVEL)', 'The lot of every space. A space knows its zone, a zone knows its level and a level knows its lot, so we join the three tables (on parking_zone_id and parking_level_id).', ''),
    ]),
    ('LOT_GEO', '', [
        ('LOT_GEO ← π_{parking_lot_id, lot_name, country_name, currency_id, currency_code}(PARKING_LOT * DISTRICT * CITY * COUNTRY * CURRENCY)', 'Each lot with its country and its currency (natural joins on district_id, city_id, country_id and currency_id).', ''),
    ]),
    ('PAY_LOT', 'Every payment of a parking session with the lot of its space. Reports 3a, 3b, 4 and 15 all start from the payments of parking sessions, so this step is defined once. Reservation, permit and fine payments are not counted in them. PAYMENT is first cut down to payment_id, parking_session_id, created_at and the three amount columns, because PAYMENT and PARKING_SESSION share three column names (parking_session_id, reservation_id, monthly_permit_id) and a natural join on all of them would compare NULLs.', [
        ('PAY_LOT ← π_{payment_id, created_at, base_amount, discount_value, tax_amount, parking_lot_id}( π_{payment_id, parking_session_id, created_at, base_amount, discount_value, tax_amount}(σ_{parking_session_id IS NOT NULL}(PAYMENT)) * PARKING_SESSION * LOT_OF_SPACE )', 'The payments of parking sessions, each with the lot of its space.', 'Note: the amount paid is base_amount − discount_value + tax_amount. Refunds are in report 15.'),
    ]),
    ('RATE', '', [
        ("RATE ← ρ_{(from_currency_id, rate_month, to_currency_id, rate)}(π_{from_currency_id, rate_date, to_currency_id, rate}(EXCHANGE_RATE)) * ρ_{(to_currency_id)}(π_{currency_id}(σ_{currency_code='EGP'}(CURRENCY)))", 'The exchange rates to EGP: the rate table joined with the EGP currency on to_currency_id. rate_date is renamed rate_month.', ''),
    ]),
]

REPORTS = [
dict(n=1, title='Current occupancy per lot and zone',
     purpose='For each lot and zone, how many spaces are in each status right now (available, occupied, reserved, blocked, out of service). The manager checks it at the start of a shift.',
     features='JOIN of 4 tables, GROUP BY, COUNT',
     sql="""SELECT l.lot_name, z.zone_code, s.space_status, COUNT(*) AS spaces
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
JOIN parking_space s  ON s.parking_zone_id  = z.parking_zone_id
GROUP BY l.lot_name, z.zone_code, s.space_status
ORDER BY l.lot_name, z.zone_code, s.space_status""",
     steps=[
        ('J ← PARKING_LOT * PARKING_LEVEL * PARKING_ZONE * PARKING_SPACE', 'Join the four tables, so that every space is on one row together with its zone, its level and its lot.', ''),
        ('RESULT ← ρ_{(lot_name, zone_code, space_status, spaces)}( _{lot_name, zone_code, space_status}ℱ_{COUNT parking_space_id}(J) )', 'Group by lot, zone and status, and count the spaces in each group. ρ only gives names to the output columns.', ''),
    ],
     note='ORDER BY only sorts the output. It has no form in relational algebra.',
     say='A space only knows its zone, a zone only knows its level and a level only knows its lot. We join those four tables, group by lot, zone and status, and count the spaces in each group.',
     qa=[
        ('Why four tables?', 'The lot name is not stored on the space. To get from a space to its lot we follow the chain space, zone, level, lot.'),
        ('Why is the status in the GROUP BY?', "We want one row for each lot, zone and status, for example 'Lot A, zone B, occupied: 12'. Without the status we would only get the total number of spaces."),
    ]),
dict(n=2, title='Entries per hour of day per lot',
     purpose='For each lot, how many vehicles entered in each hour of the day (0 to 23), counting all sessions on record. The hours with the biggest counts are the busy hours of that lot.',
     features='JOIN of 5 tables, GROUP BY, COUNT, TO_CHAR',
     sql="""SELECT l.lot_name, TO_NUMBER(TO_CHAR(s.entry_time, 'HH24')) AS hour_of_day, COUNT(*) AS entries
FROM parking_session s
JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
JOIN parking_lot l    ON l.parking_lot_id    = lv.parking_lot_id
GROUP BY l.lot_name, TO_NUMBER(TO_CHAR(s.entry_time, 'HH24'))
ORDER BY l.lot_name, hour_of_day""",
     steps=[
        ('LS ← π_{parking_lot_id, entry_time}(PARKING_SESSION * LOT_OF_SPACE)', 'Every session with the lot of its space. We keep only the lot and the entry time.', ''),
        ('X ← LS * π_{parking_lot_id, lot_name}(PARKING_LOT)', 'Attach the name of the lot.', ''),
        ('Y ← π_{lot_name, hour_of_day, entry_time}(X)', 'Keep lot_name and entry_time, and add hour_of_day, the hour of entry_time (0 to 23).', 'Computed: hour_of_day = hour of entry_time'),
        ('RESULT ← ρ_{(lot_name, hour_of_day, entries)}( _{lot_name, hour_of_day}ℱ_{COUNT entry_time}(Y) )', 'Group by lot and hour and count the sessions.', ''),
    ],
     note='We count entries, not the number of cars parked at each hour. That is enough to show when each lot is busy, and it needs only one GROUP BY. An hour with no entry has no row.',
     say='We take every session, find its lot, and cut the entry time down to its hour. Then we count the sessions per lot and hour. The big numbers are the busy hours.',
     qa=[
        ('Why count entries and not the occupancy?', 'Occupancy needs a row for every lot, day and hour and a count of the sessions still running at that moment. That is a long query. The entries per hour show the same busy and quiet hours in one GROUP BY.'),
        ('Why does an hour with no entry not show?', 'GROUP BY only makes groups from rows that exist. An hour with no session has no row, so it is simply missing.'),
        ('Why TO_CHAR?', "TO_CHAR(entry_time, 'HH24') cuts the hour out of the time. TO_NUMBER makes it a number so the hours sort 0, 1, 2 and not as text."),
    ]),
dict(n='3a', title='Daily revenue per lot, last 14 days',
     purpose="Amount paid for parking sessions per lot per day over the last 14 days, in each lot's own currency.",
     features='JOIN of 6 tables, SUM, COUNT, GROUP BY, date condition',
     sql="""SELECT l.lot_name, TRUNC(p.created_at) AS pay_day, COUNT(*) AS payments,
       SUM(p.base_amount - p.discount_value + p.tax_amount) AS revenue
FROM payment p
JOIN parking_session s ON s.parking_session_id = p.parking_session_id
JOIN parking_space sp  ON sp.parking_space_id  = s.parking_space_id
JOIN parking_zone z    ON z.parking_zone_id    = sp.parking_zone_id
JOIN parking_level lv  ON lv.parking_level_id  = z.parking_level_id
JOIN parking_lot l     ON l.parking_lot_id     = lv.parking_lot_id
WHERE p.created_at >= TRUNC(SYSDATE) - 13 AND p.created_at <= SYSDATE
GROUP BY l.lot_name, TRUNC(p.created_at)
ORDER BY l.lot_name, pay_day""",
     steps=[
        ('X ← σ_{created_at ≥ today − 13 ∧ created_at ≤ now}(PAY_LOT) * π_{parking_lot_id, lot_name}(PARKING_LOT)', 'Keep the payments of the last 14 days (today and the 13 days before) and attach the name of each lot. PAY_LOT is in the shared definitions.', ''),
        ('Y ← π_{lot_name, pay_day, payment_id, base_amount, discount_value, tax_amount}(X)', 'Keep lot_name, the payment id and the three amounts, and add pay_day, the date part of created_at.', 'Computed: pay_day = date part of created_at'),
        ('RESULT ← _{lot_name, pay_day}ℱ_{COUNT payment_id, SUM (base_amount − discount_value + tax_amount)}(Y)', 'Group by lot and day. Count the payments and add up the amounts paid.', ''),
    ],
     note='A payment does not store its lot. The SQL follows the keys: payment, session, space, zone, level, lot. Only payments of parking sessions are counted. Reservation, permit and fine payments are left out. A lot has one currency, so its amounts are never mixed.',
     say='A payment points to a session, the session to a space, and the space to a zone, a level and a lot. We follow those keys, keep the last 14 days, and group by lot and day.',
     qa=[
        ('Why is the lot not in the payment table?', 'A lot is found through the session, so storing it in PAYMENT would repeat a fact the keys already give. We follow the keys with joins.'),
        ('Why is the currency not in the result?', 'Each lot has one currency (EGP for Egypt, SAR for Saudi Arabia), so the numbers of a lot are never mixed. Report 4 shows the currency and the conversion.'),
        ('Are reservation, permit and fine payments included?', 'No. This report counts the payments of parking sessions only, to keep the query short and easy to explain.'),
    ]),
dict(n='3b', title='Monthly revenue per lot (months above 1,000)',
     purpose='Amount paid for parking sessions per lot per month. Only the months where a lot collected more than 1,000 in its own currency are kept.',
     features='JOIN of 6 tables, SUM, COUNT, GROUP BY, HAVING',
     sql="""SELECT l.lot_name, TO_CHAR(p.created_at, 'YYYY-MM') AS month, COUNT(*) AS payments,
       SUM(p.base_amount - p.discount_value + p.tax_amount) AS revenue
FROM payment p
JOIN parking_session s ON s.parking_session_id = p.parking_session_id
JOIN parking_space sp  ON sp.parking_space_id  = s.parking_space_id
JOIN parking_zone z    ON z.parking_zone_id    = sp.parking_zone_id
JOIN parking_level lv  ON lv.parking_level_id  = z.parking_level_id
JOIN parking_lot l     ON l.parking_lot_id     = lv.parking_lot_id
GROUP BY l.lot_name, TO_CHAR(p.created_at, 'YYYY-MM')
HAVING SUM(p.base_amount - p.discount_value + p.tax_amount) > 1000
ORDER BY l.lot_name, month""",
     steps=[
        ('X ← PAY_LOT * π_{parking_lot_id, lot_name}(PARKING_LOT)', 'Every session payment with the name of its lot.', ''),
        ('Y ← π_{lot_name, month, payment_id, base_amount, discount_value, tax_amount}(X)', 'Keep lot_name, the payment id and the three amounts, and add month, the year and month of created_at.', 'Computed: month = year and month of created_at'),
        ('G ← ρ_{(lot_name, month, payments, revenue)}( _{lot_name, month}ℱ_{COUNT payment_id, SUM (base_amount − discount_value + tax_amount)}(Y) )', 'Group by lot and month. Count the payments and add up the amounts paid.', ''),
        ('RESULT ← σ_{revenue > 1000}(G)', 'Keep the groups with revenue above 1,000. This is the HAVING.', ''),
    ],
     note='HAVING is a selection (σ) done after the grouping (ℱ). A WHERE would filter single payments before the grouping, which is not what we want here. Only payments of parking sessions are counted.',
     say='Same idea as report 3a, but grouped by month. At the end we keep only the months whose total is above 1,000. A condition on a total can only be checked after the grouping, so it is a HAVING.',
     qa=[
        ('What is the difference between WHERE and HAVING?', 'WHERE filters single rows before they are grouped. HAVING filters the groups after the grouping. Our condition is on a sum, and the sum only exists after the grouping.'),
        ('Is 1,000 the same in every lot?', 'It is the same number, but each lot uses its own currency, so 1,000 EGP and 1,000 SAR are different amounts.'),
    ]),
dict(n=4, title='Revenue per country in EGP',
     purpose='Total amount paid for parking sessions in each country, in its own currency and converted to Egyptian pounds with the exchange rate of the month of each payment. Head office reports in one currency.',
     features='JOIN of 10 tables, LEFT JOIN on exchange rates, scalar subquery, SUM, GROUP BY',
     sql="""SELECT co.country_name, cu.currency_code,
       SUM(p.base_amount - p.discount_value + p.tax_amount) AS revenue_local,
       ROUND(SUM((p.base_amount - p.discount_value + p.tax_amount)
                 * CASE WHEN cu.currency_code = 'EGP' THEN 1 ELSE er.rate END), 2) AS revenue_egp
FROM payment p
JOIN parking_session s ON s.parking_session_id = p.parking_session_id
JOIN parking_space sp  ON sp.parking_space_id  = s.parking_space_id
JOIN parking_zone z    ON z.parking_zone_id    = sp.parking_zone_id
JOIN parking_level lv  ON lv.parking_level_id  = z.parking_level_id
JOIN parking_lot l     ON l.parking_lot_id     = lv.parking_lot_id
JOIN district d  ON d.district_id  = l.district_id
JOIN city ci     ON ci.city_id     = d.city_id
JOIN country co  ON co.country_id  = ci.country_id
JOIN currency cu ON cu.currency_id = co.currency_id
LEFT JOIN exchange_rate er ON er.from_currency_id = cu.currency_id
      AND er.to_currency_id = (SELECT currency_id FROM currency WHERE currency_code = 'EGP')
      AND er.rate_date      = TRUNC(p.created_at, 'MM')
GROUP BY co.country_name, cu.currency_code
ORDER BY revenue_egp DESC""",
     steps=[
        ('X ← PAY_LOT * LOT_GEO', 'Every payment with its lot, country and currency.', ''),
        ('J ← X ⟕_{currency_id = from_currency_id ∧ month_start(created_at) = rate_month} RATE', 'Left outer join the exchange rate to EGP for the month of each payment. A payment keeps its row even if no rate exists.', ''),
        ('K ← π_{country_name, currency_code, amount, amount_egp}(J)', 'Work out the amount of each payment and its value in EGP.', "Computed: amount = base_amount − discount_value + tax_amount; amount_egp = amount · rate', rate' = 1 if currency_code = 'EGP' else rate"),
        ('RESULT ← ρ_{(country_name, currency_code, revenue_local, revenue_egp)}( _{country_name, currency_code}ℱ_{SUM amount, SUM amount_egp}(K) )', 'Group by country and currency and add up both amounts.', ''),
    ],
     note="Only payments of parking sessions are counted. Rates are stored on the first day of each month, so the join compares the first day of the payment's month with rate_date. There is no EGP-to-EGP row, so the rate is 1 only when the currency is EGP (CASE). For any other currency a missing rate stays NULL, and SUM ignores NULL, so a payment without a rate adds nothing to revenue_egp (the total is then too small; it is never treated as 1 by mistake). The sample data has a rate for every month of 2026.",
     say='First we find the lot, country and currency of every payment. Then we look up the exchange rate of the month of the payment and multiply. At the end we add up per country.',
     qa=[
        ('Why a LEFT JOIN to exchange_rate?', 'So a payment is not lost from the local total when its month has no rate. Its EGP value is then NULL and SUM ignores it, so revenue_egp would be too small. The sample data has a rate for every month of 2026.'),
        ('Why the CASE for EGP?', 'The rate table has no EGP-to-EGP row. Without the CASE every Egyptian payment would get a NULL rate.'),
        ('What is the subquery for?', "It looks up the id of the currency with the code 'EGP', so no id is typed by hand."),
    ]),
dict(n=5, title='Revenue by vehicle type and space type (Egypt, EGP)',
     purpose='How much parking sessions in Egyptian lots earn for each combination of vehicle type and space type, in EGP before tax. It helps to decide the vehicle and space multipliers.',
     features='JOIN of 13 tables, SUM, COUNT, GROUP BY, WHERE',
     sql="""SELECT vt.type_name AS vehicle_type, st.type_name AS space_type, COUNT(*) AS payments,
       SUM(p.base_amount - p.discount_value) AS revenue_egp
FROM payment p
JOIN parking_session s ON s.parking_session_id = p.parking_session_id
JOIN vehicle v         ON v.vehicle_id         = s.vehicle_id
JOIN vehicle_model vm  ON vm.vehicle_model_id  = v.vehicle_model_id
JOIN vehicle_type vt   ON vt.vehicle_type_id   = vm.vehicle_type_id
JOIN parking_space sp  ON sp.parking_space_id  = s.parking_space_id
JOIN space_type st     ON st.space_type_id     = sp.space_type_id
JOIN parking_zone z    ON z.parking_zone_id    = sp.parking_zone_id
JOIN parking_level lv  ON lv.parking_level_id  = z.parking_level_id
JOIN parking_lot l     ON l.parking_lot_id     = lv.parking_lot_id
JOIN district d        ON d.district_id        = l.district_id
JOIN city ci           ON ci.city_id           = d.city_id
JOIN country co        ON co.country_id        = ci.country_id
WHERE co.country_name = 'Egypt'
GROUP BY vt.type_name, st.type_name
ORDER BY vt.type_name, st.type_name""",
     steps=[
        ('SPAY ← π_{payment_id, parking_session_id, created_at, base_amount, discount_value}(σ_{parking_session_id IS NOT NULL}(PAYMENT))', 'Keep only the payments of parking sessions, with their id, session, date and the two amounts used here.', ''),
        ('V ← π_{vehicle_id, vehicle_type}( VEHICLE * VEHICLE_MODEL * ρ_{(vehicle_type_id, vehicle_type)}(π_{vehicle_type_id, type_name}(VEHICLE_TYPE)) )', 'Each vehicle with the name of its type. The type name is renamed to vehicle_type.', "Note: the plate's country_id is projected away, so it does not clash with other country columns."),
        ('S ← π_{parking_space_id, space_type}( PARKING_SPACE * ρ_{(space_type_id, space_type)}(π_{space_type_id, type_name}(SPACE_TYPE)) )', 'Each space with the name of its type. The type name is renamed to space_type.', ''),
        ("X ← σ_{country_name = 'Egypt'}( SPAY * π_{parking_session_id, vehicle_id, parking_space_id}(PARKING_SESSION) * V * S * LOT_OF_SPACE * LOT_GEO )", 'Join the payments to their session, vehicle, space, lot, country and currency. Keep only the lots in Egypt.', ''),
        ('RESULT ← ρ_{(vehicle_type, space_type, payments, revenue_egp)}( _{vehicle_type, space_type}ℱ_{COUNT payment_id, SUM (base_amount − discount_value)}(X) )', 'Group by vehicle type and space type. Count the payments and add up the amount, before tax.', ''),
    ],
     note='Only session payments have a vehicle and a space, so payments for reservations, permits and fines are not in this report. Egyptian lots all use EGP, so no exchange rate is needed. Report 4 shows the conversion.',
     say='A session payment leads to a vehicle, and through it to a vehicle type. It also leads to a space, and through it to a space type. We join all of that, keep the Egyptian lots, and group by the two types.',
     qa=[
        ('Why so many tables?', 'Every table is one foreign key step. Vehicle type: payment, session, vehicle, model, type. Space type: session, space, type. Country: space, zone, level, lot, district, city, country.'),
        ('Why only Egypt?', 'Egyptian lots all pay in EGP, so the amounts can be added without a conversion. Saudi lots pay in SAR and would need the exchange rate join. Report 4 already shows that join.'),
        ('Why are other payments left out?', 'Only a session has a vehicle and a space. Reservations, permits and fines have no vehicle type or space type to group by.'),
        ('Why before tax?', 'The report is about what the vehicle and space multipliers earn, so tax is left out. We use base_amount − discount_value.'),
    ]),
dict(n=6, title='Busiest lot(s)',
     purpose='The lot, or the lots in a tie, with the most parking sessions. Relational algebra has no ORDER BY or top-N, so the highest count is found with MAX.',
     features='WITH step, GROUP BY, COUNT, MAX in a subquery, JOIN',
     sql="""WITH sessions_per_lot AS (
  SELECT lv.parking_lot_id, COUNT(*) AS sessions
  FROM parking_session s
  JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
  JOIN parking_zone  z  ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
  GROUP BY lv.parking_lot_id)
SELECT l.lot_name, x.sessions
FROM sessions_per_lot x
JOIN parking_lot l ON l.parking_lot_id = x.parking_lot_id
WHERE x.sessions = (SELECT MAX(sessions) FROM sessions_per_lot)""",
     steps=[
        ('N ← ρ_{(parking_lot_id, sessions)}( _{parking_lot_id}ℱ_{COUNT parking_session_id}(PARKING_SESSION * LOT_OF_SPACE) )', 'Count the sessions of each lot.', ''),
        ('M ← ρ_{(max_sessions)}( ℱ_{MAX sessions}(N) )', 'The highest of those counts. It is a single row.', ''),
        ('RESULT ← π_{lot_name, sessions}( PARKING_LOT * σ_{sessions = max_sessions}(N × M) )', "Put that single row next to every lot's count, keep the lots whose count equals the maximum, and show the lot name.", ''),
    ],
     note='N × M puts the one maximum row next to every lot. The selection then keeps the lots that are equal to it.',
     say='We count the sessions of each lot, take the highest count with MAX, and keep the lots whose count equals it. In a tie, all tied lots are shown.',
     qa=[
        ('Why not ORDER BY and take the first row?', 'Algebra has no ordering, and with a tie we would show only one of the lots. MAX shows every lot that ties.'),
        ('What does the subquery do?', 'It works out the highest count once. The outer query compares the count of each lot with it.'),
    ]),
dict(n=7, title="Sessions longer than twice their lot's average",
     purpose='Closed sessions that lasted more than twice the average closed session of the same lot. They point to unusual stays, for example a lost ticket or an overstay.',
     features='WITH step, nested (correlated) subquery, AVG, JOIN',
     sql="""WITH ses AS (
  SELECT s.parking_session_id, lv.parking_lot_id, s.entry_time, s.exit_time,
         (CAST(s.exit_time AS DATE) - CAST(s.entry_time AS DATE)) * 1440 AS minutes
  FROM parking_session s
  JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
  JOIN parking_zone  z  ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
  WHERE s.exit_time IS NOT NULL)
SELECT l.lot_name, x.parking_session_id, ROUND(x.minutes) AS minutes,
       ROUND((SELECT AVG(y.minutes) FROM ses y
              WHERE y.parking_lot_id = x.parking_lot_id)) AS lot_average
FROM ses x
JOIN parking_lot l ON l.parking_lot_id = x.parking_lot_id
WHERE x.minutes > 2 * (SELECT AVG(y.minutes) FROM ses y WHERE y.parking_lot_id = x.parking_lot_id)
ORDER BY x.minutes DESC""",
     steps=[
        ('SES ← π_{parking_session_id, parking_lot_id, minutes}( σ_{exit_time IS NOT NULL}(PARKING_SESSION) * LOT_OF_SPACE )', 'Closed sessions only (exit_time is not empty), each with its lot.', 'Computed: minutes = exit_time − entry_time'),
        ('A ← ρ_{(parking_lot_id, avg_minutes)}( _{parking_lot_id}ℱ_{AVERAGE minutes}(SES) )', 'The average length of a stay in each lot.', ''),
        ('RESULT ← π_{lot_name, parking_session_id, minutes, avg_minutes}( PARKING_LOT * σ_{minutes > 2 · avg_minutes}(SES * A) )', 'Join each session to the average of its lot, keep the sessions longer than twice that average, and show the lot name.', ''),
    ],
     note='The correlated subquery in the SQL is the grouped average A, joined back on parking_lot_id.',
     say='For each lot we work out the average stay. A session is unusual when it is longer than twice the average of its own lot. In SQL the average is calculated again for every row. In algebra it is a grouped table that we join back.',
     qa=[
        ('What is correlated about the subquery?', 'The inner AVG uses the lot of the outer row (x.parking_lot_id), so it is calculated again for the lot of every session.'),
        ('Why only closed sessions?', 'An open session has no exit time yet, so it has no length.'),
    ]),
dict(n=8, title='Customers with a permit and a reservation',
     purpose='Customers who have ever held a monthly permit (expired or cancelled ones count too) and have ever made a reservation (cancelled ones count too). They are good targets for a combined offer.',
     features='INTERSECT, IN',
     sql="""SELECT c.customer_id, c.first_name, c.last_name, c.email
FROM customer c
WHERE c.customer_id IN (
        SELECT customer_id FROM monthly_permit WHERE customer_id IS NOT NULL
        INTERSECT
        SELECT customer_id FROM reservation)
ORDER BY c.last_name, c.first_name""",
     steps=[
        ('P ← π_{customer_id}(σ_{customer_id IS NOT NULL}(MONTHLY_PERMIT))', 'The customer ids that have a permit. Corporate permits have no customer, so they are removed first.', ''),
        ('R ← π_{customer_id}(RESERVATION)', 'The customer ids that have a reservation.', ''),
        ('BOTH ← P ∩ R', 'Keep the ids that are in both lists. This is the intersection.', ''),
        ('RESULT ← π_{customer_id, first_name, last_name, email}(CUSTOMER * BOTH)', 'Join back to CUSTOMER for the name and the e-mail.', ''),
    ],
     note='Corporate permits have no customer_id. They are removed first, so that NULL does not appear in the list.',
     say='We make two lists of customer ids: customers with a permit and customers with a reservation. The ids that are in both lists are the intersection. Then we fetch their names.',
     qa=[
        ('What does INTERSECT do?', 'It keeps the rows that appear in both queries, and it removes duplicates.'),
        ('Why IS NOT NULL on the permits?', 'A permit can belong to a company instead of a customer, so customer_id can be empty. Those rows are not customers.'),
    ]),
dict(n=9, title='Vehicles registered but never parked',
     purpose='Vehicles in the register that never had a parking session. The owners can be contacted, or the records can be cleaned up.',
     features='MINUS, IN, JOIN of 4 tables',
     sql="""SELECT v.vehicle_id, v.plate_number, co.iso_code,
       vt.type_name AS vehicle_type, vm.make, vm.model_name
FROM vehicle v
JOIN country co       ON co.country_id       = v.country_id
JOIN vehicle_model vm ON vm.vehicle_model_id = v.vehicle_model_id
JOIN vehicle_type vt  ON vt.vehicle_type_id  = vm.vehicle_type_id
WHERE v.vehicle_id IN (
        SELECT vehicle_id FROM vehicle
        MINUS
        SELECT vehicle_id FROM parking_session)
ORDER BY v.plate_number""",
     steps=[
        ('NEVER ← π_{vehicle_id}(VEHICLE) − π_{vehicle_id}(PARKING_SESSION)', 'All vehicle ids minus the vehicle ids that appear in a session. What is left never parked.', ''),
        ('RESULT ← π_{vehicle_id, plate_number, iso_code, type_name, make, model_name}( NEVER * VEHICLE * COUNTRY * VEHICLE_MODEL * VEHICLE_TYPE )', 'Join those ids to the vehicle, its country, its model and its type, to show the details.', ''),
    ],
     note='VEHICLE_MODEL and VEHICLE_TYPE both have vehicle_type_id. VEHICLE * VEHICLE_MODEL joins on vehicle_model_id, and then VEHICLE_TYPE is joined on vehicle_type_id. The country and currency columns that are not needed are projected away.',
     say='We take every vehicle id and subtract the ids that appear in parking sessions. What remains are vehicles that never parked. Then we show their details.',
     qa=[
        ('Why MINUS?', 'MINUS is the direct SQL form of the difference (−) in algebra: all vehicles minus the vehicles that have a session.'),
        ('Could we use NOT IN?', 'Yes, but NOT IN returns no rows at all if the inner list contains a NULL. MINUS does not have that problem.'),
    ]),
dict(n='9b', title='Vehicles that have parked in every lot of Egypt',
     purpose="Vehicles that parked in every lot of the country EG. A 'for all' question, which is relational division. It could be used for a loyalty offer in Egypt.",
     features='Relational division (NOT EXISTS ... NOT EXISTS), JOIN of 4 tables',
     sql="""SELECT v.vehicle_id, v.plate_number
FROM vehicle v
WHERE NOT EXISTS (
        SELECT l.parking_lot_id
        FROM parking_lot l
        JOIN district d  ON d.district_id = l.district_id
        JOIN city ci     ON ci.city_id    = d.city_id
        JOIN country co  ON co.country_id = ci.country_id
        WHERE co.iso_code = 'EG'
          AND NOT EXISTS (
                SELECT 1
                FROM parking_session s
                JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
                JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
                JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
                WHERE s.vehicle_id = v.vehicle_id AND lv.parking_lot_id = l.parking_lot_id))
ORDER BY v.plate_number""",
     steps=[
        ('VL ← π_{vehicle_id, parking_lot_id}(PARKING_SESSION * LOT_OF_SPACE)', 'Which vehicle parked in which lot.', ''),
        ("EG ← π_{parking_lot_id}( PARKING_LOT * DISTRICT * CITY * σ_{iso_code = 'EG'}(COUNTRY) )", 'The lots of Egypt.', ''),
        ('RESULT ← π_{vehicle_id, plate_number}( (VL ÷ EG) * VEHICLE )', 'Divide the first list by the second: keep the vehicles that are paired with every lot of Egypt. Then add the plate number.', ''),
    ],
     note='VL(vehicle_id, parking_lot_id) ÷ EG(parking_lot_id) gives the vehicle_id values that appear with every lot of EG. In SQL this is a double NOT EXISTS: there is no lot of Egypt in which the vehicle has no session.',
     say="'In every lot' is a division. We divide the list of vehicle and lot pairs by the list of Egyptian lots. In SQL we say it with a double NOT EXISTS: there is no Egyptian lot in which this vehicle has no session.",
     qa=[
        ('How do you read the double NOT EXISTS?', 'Outer: take a vehicle for which there does not exist a lot of Egypt, such that inner: there does not exist a session of this vehicle in that lot. So no lot of Egypt is missing.'),
        ('Why division and not a join?', 'A join finds the vehicles that parked in some lot. Division needs all of them.'),
    ]),
dict(n=10, title='Contact list of customers and employees',
     purpose='One list of everyone the company may need to contact: customers with a valid-looking e-mail (and a phone number if they have one) and employees. Each row has a name, a kind, an e-mail and a phone.',
     features='UNION, LIKE, LEFT JOIN',
     sql="""SELECT c.first_name || ' ' || c.last_name AS full_name, 'Customer' AS kind,
       c.email, cp.phone_number AS phone
FROM customer c
LEFT JOIN customer_phone cp ON cp.customer_id = c.customer_id
WHERE c.email LIKE '%_@_%._%'
UNION
SELECT e.first_name || ' ' || e.last_name, e.job_role, e.email, e.phone
FROM employee e
ORDER BY 1""",
     steps=[
        ("C ← ρ_{(full_name, kind, email, phone)}( π_{name, kind, email, phone_number}( σ_{email LIKE '%_@_%._%'}(CUSTOMER ⟕ CUSTOMER_PHONE) ) )", "Customers with a valid-looking e-mail, left joined to their phone numbers. Build the full name and set the kind to 'Customer'.", "Computed: name = first_name ∘ ' ' ∘ last_name and kind = 'Customer'"),
        ('E ← ρ_{(full_name, kind, email, phone)}( π_{name, job_role, email, phone}(EMPLOYEE) )', 'Employees, with the job role as the kind.', "Computed: name = first_name ∘ ' ' ∘ last_name"),
        ('RESULT ← C ∪ E', 'Put the two lists together. This is the union.', ''),
    ],
     note='∘ is string concatenation. Both lists have four columns of the same kind, so the union is allowed. Duplicate rows are removed.',
     say='Two SELECTs with the same four columns, one for customers and one for employees. UNION puts them in one list and removes duplicate rows. The LIKE pattern keeps the customers whose e-mail looks like name@domain.xx.',
     qa=[
        ('UNION or UNION ALL?', 'UNION removes duplicate rows. In a contact list an identical row twice is useless.'),
        ('What does the LIKE pattern mean?', "'%_@_%._%' needs at least one character before the @, at least one after it, and then a dot followed by at least one more character. It is a rough check, not a full e-mail validation."),
        ('Why a LEFT JOIN to the phones?', 'A customer without a phone number must still be in the list.'),
    ]),
dict(n=11, title='Reservation no-show rate',
     purpose='For each lot: how many reservations were made, cancelled, used and missed (no-show), and the no-show rate among the reservations that were not cancelled and have already ended. Lots without reservations still appear.',
     features='LEFT (outer) JOIN, CASE, GROUP BY, SUM, COUNT, inline view',
     sql="""SELECT t.lot_name, t.reservations, t.cancelled, t.used, t.no_show,
       ROUND(100 * t.no_show / NULLIF(t.ended, 0), 1) AS no_show_pct
FROM (SELECT l.lot_name,
             COUNT(r.reservation_id) AS reservations,
             SUM(CASE WHEN r.cancelled_at IS NOT NULL THEN 1 ELSE 0 END) AS cancelled,
             SUM(CASE WHEN r.cancelled_at IS NULL AND ses.parking_session_id IS NOT NULL
                      THEN 1 ELSE 0 END) AS used,
             SUM(CASE WHEN r.cancelled_at IS NULL AND r.end_time < SYSTIMESTAMP
                      THEN 1 ELSE 0 END) AS ended,
             SUM(CASE WHEN r.cancelled_at IS NULL AND r.end_time < SYSTIMESTAMP
                       AND ses.parking_session_id IS NULL THEN 1 ELSE 0 END) AS no_show
      FROM parking_lot l
      JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
      JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
      JOIN parking_space sp ON sp.parking_zone_id = z.parking_zone_id
      LEFT JOIN reservation r       ON r.parking_space_id = sp.parking_space_id
      LEFT JOIN parking_session ses ON ses.reservation_id = r.reservation_id
      GROUP BY l.lot_name) t
ORDER BY t.lot_name""",
     steps=[
        ('LS ← PARKING_LOT * PARKING_LEVEL * PARKING_ZONE * PARKING_SPACE', 'Every space with its zone, level and lot.', ''),
        ('S ← ρ_{(reservation_id, session_id)}(π_{reservation_id, parking_session_id}(PARKING_SESSION))', 'The reservation id of each session, renamed so that it can be joined.', ''),
        ('J ← (LS ⟕ RESERVATION) ⟕ S', 'Left outer join the reservations of each space, then the session of each reservation. Lots and spaces without reservations stay in, with empty values.', ''),
        ('TOTAL(lot_name, reservations) ← _{lot_name}ℱ_{COUNT reservation_id}(J)', 'Count all reservations of each lot.', ''),
        ('CANCELLED(lot_name, cancelled) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NOT NULL}(J))', 'Count the reservations that have a cancellation time.', ''),
        ('USED(lot_name, used) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NULL ∧ session_id IS NOT NULL}(J))', 'Count the reservations that were not cancelled and have a session.', ''),
        ('ENDED(lot_name, ended) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NULL ∧ end_time < now}(J))', 'Count the reservations that were not cancelled and whose end time is already past.', ''),
        ('NOSHOW(lot_name, no_show) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NULL ∧ end_time < now ∧ session_id IS NULL}(J))', 'Count the reservations that were not cancelled, have ended and have no session. These are the no-shows.', ''),
        ('RESULT ← π_{lot_name, reservations, cancelled, used, no_show, no_show_pct}(TOTAL ⟕ CANCELLED ⟕ USED ⟕ NOSHOW ⟕ ENDED)', 'Put the counts side by side, one row per lot. An outer join leaves an empty value where a lot has no matching rows. We count that as 0, as the SQL does with SUM(CASE ...).', 'Computed: no_show_pct = 100 · no_show ÷ ended; it is empty (NULL) for a lot where ended = 0.'),
    ],
     note='Each CASE counter in the SQL is a COUNT over a selection of the outer-joined table J. A lot with no matching rows gets 0 or NULL in the extra columns.',
     say='We go from the lot to its spaces, then to the reservations and then to the sessions, all with left joins, so lots without bookings stay in the result. Each SUM(CASE ...) in the SQL is one counter: cancelled, used, no-show. A no-show is a reservation that was not cancelled, has ended, and never got a session.',
     qa=[
        ('What exactly is a no-show?', 'A reservation that was not cancelled, whose end time has passed, and that has no parking session.'),
        ('Why SUM(CASE ...)?', 'It counts only the rows that meet a condition, so one pass over the data gives several different counts.'),
        ('Why NULLIF in the percentage?', 'If a lot has no ended reservation yet, the divisor would be 0. NULLIF turns it into NULL, so we get an empty value instead of an error.'),
    ]),
dict(n=12, title='Permits expiring in 30 days',
     purpose='Active or suspended monthly permits that end within the next 30 days, with the holder (a customer or a company), the lot and the plan. The office uses it to offer renewals.',
     features='Date conditions (BETWEEN), IN, LEFT JOINs, COALESCE',
     sql="""SELECT mp.monthly_permit_id,
       COALESCE(c.first_name || ' ' || c.last_name, ca.company_name) AS holder,
       l.lot_name, pl.plan_name, mp.end_date,
       mp.end_date - TRUNC(SYSDATE) AS days_left
FROM monthly_permit mp
JOIN subscription_plan pl ON pl.subscription_plan_id = mp.subscription_plan_id
JOIN parking_lot l        ON l.parking_lot_id        = pl.parking_lot_id
LEFT JOIN customer c            ON c.customer_id            = mp.customer_id
LEFT JOIN corporate_account ca  ON ca.corporate_account_id  = mp.corporate_account_id
WHERE mp.permit_status IN ('ACTIVE', 'SUSPENDED')
  AND mp.end_date BETWEEN TRUNC(SYSDATE) AND TRUNC(SYSDATE) + 30
ORDER BY mp.end_date""",
     steps=[
        ("E ← σ_{permit_status IN ('ACTIVE','SUSPENDED') ∧ end_date ≥ today ∧ end_date ≤ today + 30}(MONTHLY_PERMIT)", 'Keep the permits that are active or suspended and end between today and 30 days from now.', ''),
        ('J ← ((E * SUBSCRIPTION_PLAN * PARKING_LOT) ⟕ CUSTOMER) ⟕ CORPORATE_ACCOUNT', 'Attach the plan and the lot. Then left outer join the customer and the corporate account, because a permit belongs to one or the other.', ''),
        ('RESULT ← π_{monthly_permit_id, holder, lot_name, plan_name, end_date, days_left}(J)', 'Show the permit, the holder, the lot, the plan, the end date and the days left.', "Computed: holder = the customer's name, or the company name for a corporate permit; days_left = end_date − today"),
    ],
     note="COALESCE in the SQL takes the customer's name when there is one, and the company name otherwise.",
     say='We keep the permits that end in the next 30 days. A permit belongs to a customer or to a company, so both are left joined, and COALESCE shows whichever exists.',
     qa=[
        ('Why two LEFT JOINs?', 'A permit has a customer or a corporate account, one or the other. An inner join on either would remove the permits of the other kind.'),
        ('What does BETWEEN include?', 'Both ends: today and today + 30.'),
        ('What does COALESCE do?', "It returns the first value that is not NULL: the customer's name, or if there is none, the company name."),
    ]),
dict(n=13, title='Unpaid violations',
     purpose='Violations with no payment recorded yet, with the vehicle, the lot and the number of days since they were issued. The enforcement officer uses it to follow up on fines.',
     features='NOT EXISTS, JOIN of 4 tables',
     sql="""SELECT v.violation_id, vt.type_name AS violation, ve.plate_number, l.lot_name,
       v.issued_at, v.fine_amount,
       TRUNC(SYSDATE) - TRUNC(v.issued_at) AS days_open
FROM violation v
JOIN violation_type vt ON vt.violation_type_id = v.violation_type_id
JOIN vehicle ve        ON ve.vehicle_id        = v.vehicle_id
JOIN parking_lot l     ON l.parking_lot_id     = v.parking_lot_id
WHERE NOT EXISTS (SELECT 1 FROM payment p WHERE p.violation_id = v.violation_id)
ORDER BY v.issued_at""",
     steps=[
        ('UNPAID ← π_{violation_id}(VIOLATION) − π_{violation_id}(σ_{violation_id IS NOT NULL}(PAYMENT))', 'All violation ids minus the violation ids that appear in a payment.', ''),
        ('RESULT ← π_{violation_id, type_name, plate_number, lot_name, issued_at, fine_amount, today − issued_at}( UNPAID * VIOLATION * VIOLATION_TYPE * VEHICLE * PARKING_LOT )', 'Join to the violation, its type, its vehicle and its lot. Show the days since it was issued.', 'Computed: days_open = today − issued_at'),
    ],
     note='NOT EXISTS is the SQL form of the difference in algebra: all violations minus those that have a payment.',
     say='We take all violations and remove the ones that have a payment. What is left is unpaid. In SQL we write it with NOT EXISTS.',
     qa=[
        ('Why NOT EXISTS?', 'We want the violations for which no payment exists. NOT EXISTS says exactly that, and it is the SQL form of the difference.'),
        ('Could we use LEFT JOIN and IS NULL?', 'Yes, it gives the same rows. We used NOT EXISTS because it matches the algebra difference directly.'),
    ]),
dict(n=14, title='Cashier drawer variance',
     purpose='For each closed cash drawer session whose count is off: the money counted at closing against the expected balance (opening balance + cash payments − cash refunds, SRS business rule BR-18). The finance officer investigates the differences.',
     features='JOINs, two derived tables (subqueries in FROM), inline view, SUM, outer join',
     sql="""SELECT x.cash_drawer_session_id, x.cashier, x.lot_name, x.counted_balance, x.expected,
       x.counted_balance - x.expected AS variance
FROM (SELECT d.cash_drawer_session_id, e.first_name || ' ' || e.last_name AS cashier,
             l.lot_name, d.counted_balance,
             d.opening_balance + NVL(pay.cash_in, 0) - NVL(ref.cash_out, 0) AS expected
      FROM cash_drawer_session d
      JOIN employee e    ON e.employee_id    = d.cashier_id
      JOIN gate g        ON g.gate_id        = d.gate_id
      JOIN parking_lot l ON l.parking_lot_id = g.parking_lot_id
      LEFT JOIN (SELECT cash_drawer_session_id,
                        SUM(base_amount - discount_value + tax_amount) AS cash_in
                 FROM payment GROUP BY cash_drawer_session_id) pay
             ON pay.cash_drawer_session_id = d.cash_drawer_session_id
      LEFT JOIN (SELECT p.cash_drawer_session_id, SUM(r.refund_amount) AS cash_out
                 FROM refund r JOIN payment p ON p.payment_id = r.payment_id
                 GROUP BY p.cash_drawer_session_id) ref
             ON ref.cash_drawer_session_id = d.cash_drawer_session_id
      WHERE d.closed_at IS NOT NULL) x
WHERE x.counted_balance <> x.expected
ORDER BY ABS(x.counted_balance - x.expected) DESC, x.cash_drawer_session_id""",
     steps=[
        ('PAY(cash_drawer_session_id, cash_in) ← _{cash_drawer_session_id}ℱ_{SUM (base_amount − discount_value + tax_amount)}(σ_{cash_drawer_session_id IS NOT NULL}(PAYMENT))', 'The total of the cash payments taken at each drawer.', ''),
        ('REF(cash_drawer_session_id, cash_out) ← _{cash_drawer_session_id}ℱ_{SUM refund_amount}(π_{cash_drawer_session_id, refund_amount}(σ_{cash_drawer_session_id IS NOT NULL}(REFUND * PAYMENT)))', 'The total of the refunds paid out for those payments, per drawer.', ''),
        ('D ← σ_{closed_at IS NOT NULL}(CASH_DRAWER_SESSION)', 'Only the closed drawer sessions.', ''),
        ('J ← ((D ⟕ PAY) ⟕ REF) * ρ_{(cashier_id, cashier_first, cashier_last)}(π_{employee_id, first_name, last_name}(EMPLOYEE)) * GATE * PARKING_LOT', 'Attach the payments and the refunds with left outer joins (a drawer with none gets 0). Then attach the cashier, the gate and the lot.', ''),
        ('RESULT ← π_{cash_drawer_session_id, cashier_first, cashier_last, lot_name, counted_balance, expected, variance}(σ_{counted_balance ≠ expected}(J))', 'Keep the drawers where the counted balance is not equal to the expected balance, and show the drawer, the cashier, the lot, the counted balance, the expected balance and the variance.', 'Computed: expected = opening_balance + cash_in − cash_out; variance = counted_balance − expected. A missing cash_in or cash_out counts as 0.'),
    ],
     note='The cash payments of a drawer are the payments that point to it. The refunds are the refunds of those same payments, because a refund is paid at the drawer that took the payment.',
     say='For each closed drawer we add up the cash payments and subtract the cash refunds. We add the opening balance to get the expected amount. The drawers where the counted money is different are the ones we show.',
     qa=[
        ('Why are the payments and the refunds summed in separate subqueries?', 'Each must be summed per drawer before the join. If we joined both tables directly, the rows would multiply and the sums would be wrong.'),
        ('What is BR-18?', 'The business rule of the SRS for the expected balance (not one of the database rules R01 to R27): the opening balance plus the cash payments minus the cash refunds.'),
        ('Why LEFT JOIN to those subqueries?', 'A drawer with no payment or no refund must still be checked. Its missing amount counts as 0.'),
        ('Why is the main query inside a bracket?', 'We work out the expected balance once, inside the bracket. The outer query then uses it twice (the filter and the variance) without writing the formula again.'),
    ]),
dict(n=15, title='Refunds by lot and payment method',
     purpose='For each lot and payment method (cash, card, wallet): how many session payments, the amount paid, how many were refunded, the amount refunded and the refund percentage. Each lot has one currency, so EGP and SAR are never added together.',
     features='JOIN of 6 tables, LEFT JOIN to a derived table, GROUP BY, SUM, ratio',
     sql="""SELECT l.lot_name, p.payment_method, COUNT(*) AS payments,
       SUM(p.base_amount - p.discount_value + p.tax_amount) AS paid,
       COUNT(rf.payment_id) AS refunded_payments, NVL(SUM(rf.refunded), 0) AS refunded,
       ROUND(100 * NVL(SUM(rf.refunded), 0)
             / NULLIF(SUM(p.base_amount - p.discount_value + p.tax_amount), 0), 2) AS refund_pct
FROM payment p
JOIN parking_session s ON s.parking_session_id = p.parking_session_id
JOIN parking_space sp  ON sp.parking_space_id  = s.parking_space_id
JOIN parking_zone z    ON z.parking_zone_id    = sp.parking_zone_id
JOIN parking_level lv  ON lv.parking_level_id  = z.parking_level_id
JOIN parking_lot l     ON l.parking_lot_id     = lv.parking_lot_id
LEFT JOIN (SELECT payment_id, SUM(refund_amount) AS refunded FROM refund GROUP BY payment_id) rf
       ON rf.payment_id = p.payment_id
GROUP BY l.lot_name, p.payment_method
ORDER BY l.lot_name, p.payment_method""",
     steps=[
        ('RF(payment_id, refunded) ← _{payment_id}ℱ_{SUM refund_amount}(REFUND)', 'The total refunded for each payment.', ''),
        ('X ← PAY_LOT * π_{parking_lot_id, lot_name}(PARKING_LOT) * π_{payment_id, payment_method}(PAYMENT)', 'Every session payment with the name of its lot and its payment method.', ''),
        ('J ← X ⟕ RF', 'Left outer join the refunds. Payments without a refund stay in, with empty refund columns.', ''),
        ('G ← ρ_{(lot_name, payment_method, payments, paid, refunded_payments, refunded)}( _{lot_name, payment_method}ℱ_{COUNT payment_id, SUM amount, COUNT refunded, SUM refunded}(J) )', 'Group by lot and payment method. Count and add up.', 'Computed: amount = base_amount − discount_value + tax_amount'),
        ('RESULT ← π_{lot_name, payment_method, payments, paid, refunded_payments, refunded, refund_pct}(G)', 'Show the groups and add the refund percentage.', 'Computed: refund_pct = 100 · refunded ÷ paid, rounded to 2 decimals; it is empty (NULL) when paid = 0.'),
    ],
     note='Amounts are grouped by lot, and a lot has one currency, so EGP and SAR are never added. Only payments of parking sessions are counted. PAY_LOT is a shared definition.',
     say='We sum the refunds of each payment first, so that one payment is one row. Then we join them to the session payments and group by lot and payment method. The refund percentage is the refunded amount divided by the amount paid.',
     qa=[
        ('Why sum the refunds in a subquery first?', 'A payment can have several refunds. Summing per payment first gives one row per payment, so the payment is not counted twice.'),
        ('Why group by lot and not by currency?', 'A lot has one currency, so the amounts of one lot can be added. It also saves the four joins from the lot to the currency.'),
    ]),
dict(n=16, title='Under-used lots and suggested price cut',
     purpose='Lots whose average occupancy over the last 30 days (from the sessions that ended in that time) is below 40%, with their current first-hour price and the same price lowered by 10% as a suggestion. No price is changed.',
     features='WITH step, LEFT JOIN, COUNT(DISTINCT), aggregate with arithmetic, JOIN of 4 and 6 tables',
     sql="""WITH lot_use AS (                       -- how busy each lot was in the last 30 days
  SELECT lv.parking_lot_id,
         ROUND(100 * NVL(SUM((CAST(s.exit_time AS DATE) - CAST(s.entry_time AS DATE)) * 1440), 0)
               / (COUNT(DISTINCT sp.parking_space_id) * 30 * 1440), 1) AS occupancy_pct
  FROM parking_level lv
  JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
  JOIN parking_space sp ON sp.parking_zone_id = z.parking_zone_id
  LEFT JOIN parking_session s ON s.parking_space_id = sp.parking_space_id
                             AND s.exit_time >= SYSDATE - 30
  GROUP BY lv.parking_lot_id)
SELECT l.lot_name, u.occupancy_pct,     -- the lots under 40%, with their first-hour price
       ROUND(AVG(tr.price), 2)       AS current_price,
       ROUND(AVG(tr.price) * 0.9, 2) AS suggested_price
FROM lot_use u
JOIN parking_lot   l  ON l.parking_lot_id   = u.parking_lot_id
JOIN parking_level lv ON lv.parking_lot_id  = l.parking_lot_id
JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
JOIN tariff        t  ON t.parking_zone_id  = z.parking_zone_id AND t.valid_to IS NULL
JOIN tariff_rule   tr ON tr.tariff_id       = t.tariff_id AND tr.from_minute = 0
WHERE u.occupancy_pct < 40
GROUP BY l.lot_name, u.occupancy_pct
ORDER BY l.lot_name""",
     steps=[
        ('LOT_OF_ZONE ← π_{parking_zone_id, parking_lot_id}(PARKING_ZONE * PARKING_LEVEL)', 'The lot of every zone.', ''),
        ('LOT_SIZE(parking_lot_id, spaces) ← _{parking_lot_id}ℱ_{COUNT parking_space_id}(LOT_OF_SPACE)', 'The number of spaces in each lot.', ''),
        ('LOT_USED(parking_lot_id, parked_minutes) ← _{parking_lot_id}ℱ_{SUM minutes}( σ_{exit_time ≥ now − 30 days}(PARKING_SESSION) * LOT_OF_SPACE )', 'The minutes parked in each lot by sessions that ended in the last 30 days.', 'Computed: minutes = exit_time − entry_time'),
        ('LOT_USE ← LOT_SIZE ⟕ LOT_USED', 'Put the size and the use side by side. A lot with no session keeps its row, with parked_minutes = 0.', ''),
        ('PRICE(parking_lot_id, first_hour_price) ← _{parking_lot_id}ℱ_{AVERAGE price}( LOT_OF_ZONE * σ_{valid_to IS NULL}(TARIFF) * σ_{from_minute = 0}(TARIFF_RULE) )', 'The average first-hour price of the current tariffs of each lot. A tariff with an empty valid_to is the current one.', ''),
        ('RESULT ← π_{lot_name, occupancy_pct, first_hour_price, suggested_price}( σ_{occupancy_pct < 40}( PARKING_LOT * LOT_USE * PRICE ) )', 'Keep the lots below 40% and show their name, occupancy and prices.', 'Computed: occupancy_pct = 100 · parked_minutes ÷ (spaces · 30 · 1440); suggested_price = 0.9 · first_hour_price'),
    ],
     note='Occupancy is the parked space-minutes divided by (spaces × the minutes in 30 days). A session counts only if it ended in the last 30 days, and it counts in full even if it started before that. A session that is still open counts as 0 minutes. A lot with no sessions has 0%. The 10% reduction is only shown and never stored.',
     say='First we work out how busy each lot was in the last 30 days: the minutes cars were parked, divided by the minutes the spaces could have been used (spaces × 30 days × 1440). Then we keep the lots below 40% and look up their current first-hour price. The suggestion is that price minus 10%. It is only shown.',
     qa=[
        ('Why COUNT(DISTINCT space)?', 'The LEFT JOIN repeats a space once for each of its sessions. DISTINCT counts every space once, so the capacity is right.'),
        ('Why a LEFT JOIN to the sessions?', 'A lot with no session in the last 30 days must still be in the result, with 0%. An inner join would remove exactly the emptiest lots.'),
        ('Why from_minute = 0?', 'A tariff has several bands (0 to 60 minutes, 60 to 180, and so on). The average of all bands is not a real price. The first band is the price of the first hour.'),
        ('Why WHERE for the 40% and not HAVING?', 'The percentage is already worked out in the lot_use step, so the last query only filters rows. HAVING is shown in report 3b.'),
        ('Is a price changed?', 'No. The 10% reduction is only calculated and displayed.'),
    ]),
]
