# -*- coding: utf-8 -*-
"""The 16 R4 reports: purpose, SQL (Oracle) and relational algebra.  RA text uses _{...} for subscripts.
Notation follows Lecture 10 and the RA lab (rules/relational_algebra.md): σ π ρ ∪ ∩ − × ⋈ ÷ ℱ, outer joins ⟕ ⟖ ⟗, assignment ←."""

SHARED_RA = [
    ("LOT_OF_SPACE", "π_{parking_space_id, parking_lot_id}(PARKING_SPACE * PARKING_ZONE * PARKING_LEVEL)",
     "the lot of every space (natural joins on parking_zone_id and parking_level_id)"),
    ("LOT_GEO", "π_{parking_lot_id, lot_name, country_name, currency_id, currency_code}(PARKING_LOT * DISTRICT * CITY * COUNTRY * CURRENCY)",
     "the lot with its country and currency (natural joins on district_id, city_id, country_id and currency_id)"),
    ("PAY_LOT", "π_{payment_id, created_at, base_amount, discount_value, tax_amount, parking_lot_id}( π_{payment_id, parking_session_id, created_at, base_amount, discount_value, tax_amount}(σ_{parking_session_id IS NOT NULL}(PAYMENT)) * PARKING_SESSION * LOT_OF_SPACE )\n"
                "  ∪ π_{payment_id, created_at, base_amount, discount_value, tax_amount, parking_lot_id}( π_{payment_id, reservation_id, created_at, base_amount, discount_value, tax_amount}(σ_{reservation_id IS NOT NULL}(PAYMENT)) * RESERVATION * LOT_OF_SPACE )\n"
                "  ∪ π_{payment_id, created_at, base_amount, discount_value, tax_amount, parking_lot_id}( π_{payment_id, monthly_permit_id, created_at, base_amount, discount_value, tax_amount}(σ_{monthly_permit_id IS NOT NULL}(PAYMENT)) * MONTHLY_PERMIT * SUBSCRIPTION_PLAN )\n"
                "  ∪ π_{payment_id, created_at, base_amount, discount_value, tax_amount, parking_lot_id}( π_{payment_id, violation_id, created_at, base_amount, discount_value, tax_amount}(σ_{violation_id IS NOT NULL}(PAYMENT)) * VIOLATION )",
     "every payment with the lot it belongs to. A payment pays exactly one of session, reservation, permit or violation (exclusive arc), so the four branches never overlap. "
     "Each payment is projected to ONE of the four foreign keys before the natural join, because PAYMENT and PARKING_SESSION share three attribute names and a natural join on all of them would compare NULLs. "
     "Amount paid = base_amount − discount_value + tax_amount (a computed column; refunds are in report 15)"),
    ("RATE", "ρ_{(from_currency_id, rate_month, to_currency_id, rate)}(π_{from_currency_id, rate_date, to_currency_id, rate}(EXCHANGE_RATE)) * ρ_{(to_currency_id)}(π_{currency_id}(σ_{currency_code='EGP'}(CURRENCY)))",
     "the rates to EGP (natural join on to_currency_id with the EGP currency)"),
]

REPORTS = [
# ---------------------------------------------------------------------------------------------------------------- 1
dict(n=1, title="Current occupancy per lot and zone",
     purpose="For each lot and zone, how many spaces are in each status right now (available, occupied, reserved, blocked, out of service). Used by the manager at the start of a shift.",
     features="JOIN of 4 tables, GROUP BY, COUNT",
     sql="""SELECT l.lot_name, z.zone_code, s.space_status, COUNT(*) AS spaces
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
JOIN parking_space s  ON s.parking_zone_id  = z.parking_zone_id
GROUP BY l.lot_name, z.zone_code, s.space_status
ORDER BY l.lot_name, z.zone_code, s.space_status""",
     ra="""J ← PARKING_LOT * PARKING_LEVEL * PARKING_ZONE * PARKING_SPACE
RESULT ← ρ_{(lot_name, zone_code, space_status, spaces)}( _{lot_name, zone_code, space_status}ℱ_{COUNT parking_space_id}(J) )""",
     note="ORDER BY only arranges the output (not part of relational algebra)."),
# ---------------------------------------------------------------------------------------------------------------- 2
dict(n=2, title="Occupancy rate by hour of day per lot",
     purpose="For each lot and each hour of the day, the average share of its spaces that were occupied over the last 30 days. It shows when each lot is busy and supports pricing by time of day.",
     features="CROSS JOIN of generated days and hours, LEFT JOIN, GROUP BY, COUNT",
     sql="""WITH days AS (SELECT TRUNC(SYSDATE) - LEVEL AS d FROM dual CONNECT BY LEVEL <= 30),
     hrs  AS (SELECT LEVEL - 1 AS h FROM dual CONNECT BY LEVEL <= 24),
     slots AS (
       SELECT /*+ MATERIALIZE */ hrs.h, CAST(days.d + (hrs.h + 0.5) / 24 AS TIMESTAMP) AS sample_ts
       FROM days CROSS JOIN hrs),
     lot_of_space AS (
       SELECT sp.parking_space_id, lv.parking_lot_id
       FROM parking_space sp
       JOIN parking_zone  z  ON z.parking_zone_id   = sp.parking_zone_id
       JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id),
     lot_sessions AS (
       SELECT los.parking_lot_id, s.entry_time, NVL(s.exit_time, TIMESTAMP '9999-12-31 00:00:00') AS exit_ts
       FROM parking_session s
       JOIN lot_of_space los ON los.parking_space_id = s.parking_space_id
       WHERE s.entry_time <= CAST(TRUNC(SYSDATE) AS TIMESTAMP)
         AND (s.exit_time IS NULL OR s.exit_time > CAST(TRUNC(SYSDATE) - 30 AS TIMESTAMP))),
     cap AS (
       SELECT parking_lot_id, COUNT(*) AS spaces
       FROM lot_of_space
       GROUP BY parking_lot_id),
     occ AS (
       SELECT /*+ USE_MERGE(ls sl) */ ls.parking_lot_id, sl.h, COUNT(*) AS in_use
       FROM lot_sessions ls
       JOIN slots sl
         ON sl.sample_ts >= ls.entry_time
        AND sl.sample_ts <  ls.exit_ts
       GROUP BY ls.parking_lot_id, sl.h)
SELECT l.lot_name, hrs.h AS hour_of_day,
       ROUND(100 * NVL(o.in_use, 0) / (30 * c.spaces), 1) AS occupancy_pct
FROM parking_lot l
JOIN cap c ON c.parking_lot_id = l.parking_lot_id
CROSS JOIN hrs
LEFT JOIN occ o ON o.parking_lot_id = l.parking_lot_id AND o.h = hrs.h
ORDER BY l.lot_name, hrs.h""",
     ra="""DAYS ← the 30 dates before today          HOURS ← {0, 1, …, 23}          (generated relations, not stored)
CAP ← _{parking_lot_id}ℱ_{COUNT parking_space_id}(LOT_OF_SPACE)
LS ← π_{parking_lot_id, entry_time, exit_time}(PARKING_SESSION * LOT_OF_SPACE)
SAMPLE ← π_{parking_lot_id, lot_name, spaces, d, h}( (PARKING_LOT * CAP) × DAYS × HOURS )
J ← SAMPLE ⟕_{SAMPLE.parking_lot_id = LS.parking_lot_id ∧ entry_time ≤ d + (h+0.5)/24 ∧ (exit_time IS NULL ∨ exit_time > d + (h+0.5)/24)} LS
G ← _{lot_name, h, spaces}ℱ_{COUNT entry_time → in_use}(J)
RESULT ← π_{lot_name, h, 100 · in_use / (30 · spaces)}(G)""",
     note="Each (day, hour) is sampled at half past the hour; the count is the number of sessions in progress then. The percentage is a computed column. The SRS table names the occupancy log as the source; the sessions are used instead because one session row holds both the entry and the exit, so the algebra needs no window function (the log records the same events)."),
# ---------------------------------------------------------------------------------------------------------------- 3a
dict(n="3a", title="Daily revenue per lot, last 14 days",
     purpose="Amount paid per lot per day over the last 14 days, in each lot's own currency.",
     features="UNION ALL (inside the CTE), multi-table JOIN, SUM, GROUP BY",
     sql="""WITH recent_pay AS (
  SELECT p.created_at, p.base_amount - p.discount_value + p.tax_amount AS total,
         p.parking_session_id, p.reservation_id, p.monthly_permit_id, p.violation_id
  FROM payment p
  WHERE p.created_at >= TRUNC(SYSDATE) - 13 AND p.created_at <= SYSDATE),
lot_of_space AS (
  SELECT sp.parking_space_id, lv.parking_lot_id
  FROM parking_space sp
  JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id),
pay_lot AS (
  SELECT p.created_at, p.total, los.parking_lot_id
  FROM recent_pay p
  JOIN parking_session s ON s.parking_session_id = p.parking_session_id
  JOIN lot_of_space los  ON los.parking_space_id = s.parking_space_id
  WHERE p.parking_session_id IS NOT NULL
  UNION ALL
  SELECT p.created_at, p.total, los.parking_lot_id
  FROM recent_pay p
  JOIN reservation r     ON r.reservation_id     = p.reservation_id
  JOIN lot_of_space los  ON los.parking_space_id = r.parking_space_id
  WHERE p.reservation_id IS NOT NULL
  UNION ALL
  SELECT p.created_at, p.total, pl.parking_lot_id
  FROM recent_pay p
  JOIN monthly_permit mp    ON mp.monthly_permit_id    = p.monthly_permit_id
  JOIN subscription_plan pl ON pl.subscription_plan_id = mp.subscription_plan_id
  WHERE p.monthly_permit_id IS NOT NULL
  UNION ALL
  SELECT p.created_at, p.total, v.parking_lot_id
  FROM recent_pay p
  JOIN violation v ON v.violation_id = p.violation_id
  WHERE p.violation_id IS NOT NULL),
daily_lot AS (
  SELECT parking_lot_id, TRUNC(created_at) AS pay_day,
         COUNT(*) AS payments, SUM(total) AS revenue
  FROM pay_lot
  GROUP BY parking_lot_id, TRUNC(created_at))
SELECT l.lot_name, cu.currency_code, dl.pay_day, dl.payments, dl.revenue
FROM daily_lot dl
JOIN parking_lot l ON l.parking_lot_id = dl.parking_lot_id
JOIN district d    ON d.district_id    = l.district_id
JOIN city ci       ON ci.city_id       = d.city_id
JOIN country co    ON co.country_id    = ci.country_id
JOIN currency cu   ON cu.currency_id   = co.currency_id
ORDER BY l.lot_name, dl.pay_day""",
     ra="""X ← σ_{created_at ≥ today − 13 ∧ created_at ≤ now}(PAY_LOT) * LOT_GEO
Y ← π_{lot_name, currency_code, pay_day, payment_id, base_amount, discount_value, tax_amount}(X)          pay_day = date part of created_at (computed attribute)
RESULT ← _{lot_name, currency_code, pay_day}ℱ_{COUNT payment_id, SUM (base_amount − discount_value + tax_amount)}(Y)""",
     note="PAY_LOT is defined in 'Shared definitions'. day(created_at) is the date part of the timestamp (computed attribute)."),
# ---------------------------------------------------------------------------------------------------------------- 3b
dict(n="3b", title="Monthly revenue per lot (months above 1,000)",
     purpose="Amount paid per lot per month, keeping only the months where a lot collected more than 1,000 in its own currency.",
     features="SUM, GROUP BY, HAVING",
     sql="""WITH lot_of_space AS (
  SELECT sp.parking_space_id, lv.parking_lot_id
  FROM parking_space sp
  JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id),
monthly_lot AS (
  SELECT COALESCE(los.parking_lot_id, pl.parking_lot_id, v.parking_lot_id) AS parking_lot_id,
         TO_CHAR(p.created_at, 'YYYY-MM') AS month,
         COUNT(*) AS payments,
         SUM(p.base_amount - p.discount_value + p.tax_amount) AS revenue
  FROM payment p
  LEFT JOIN parking_session s    ON s.parking_session_id    = p.parking_session_id
  LEFT JOIN reservation r        ON r.reservation_id        = p.reservation_id
  LEFT JOIN lot_of_space los     ON los.parking_space_id    = COALESCE(s.parking_space_id, r.parking_space_id)
  LEFT JOIN monthly_permit mp    ON mp.monthly_permit_id    = p.monthly_permit_id
  LEFT JOIN subscription_plan pl ON pl.subscription_plan_id = mp.subscription_plan_id
  LEFT JOIN violation v          ON v.violation_id          = p.violation_id
  GROUP BY COALESCE(los.parking_lot_id, pl.parking_lot_id, v.parking_lot_id), TO_CHAR(p.created_at, 'YYYY-MM')
  HAVING SUM(p.base_amount - p.discount_value + p.tax_amount) > 1000)
SELECT l.lot_name, cu.currency_code, ml.month, ml.payments, ml.revenue
FROM monthly_lot ml
JOIN parking_lot l ON l.parking_lot_id = ml.parking_lot_id
JOIN district d    ON d.district_id    = l.district_id
JOIN city ci       ON ci.city_id       = d.city_id
JOIN country co    ON co.country_id    = ci.country_id
JOIN currency cu   ON cu.currency_id   = co.currency_id
ORDER BY l.lot_name, ml.month""",
     ra="""X ← PAY_LOT * LOT_GEO
Y ← π_{lot_name, currency_code, month, payment_id, base_amount, discount_value, tax_amount}(X)          month = year and month of created_at (computed attribute)
G ← ρ_{(lot_name, currency_code, month, payments, revenue)}( _{lot_name, currency_code, month}ℱ_{COUNT payment_id, SUM (base_amount − discount_value + tax_amount)}(Y) )
RESULT ← σ_{revenue > 1000}(G)""",
     note="HAVING is a selection σ applied after the grouping ℱ. month(created_at) is the year-month of the timestamp (computed attribute)."),
# ---------------------------------------------------------------------------------------------------------------- 4
dict(n=4, title="Revenue per country in EGP",
     purpose="Total amount paid in each country, shown in its own currency and converted to Egyptian pounds with the exchange rate of the month of each payment. Head office reports in one currency.",
     features="UNION ALL (CTE), JOIN of 8 tables, LEFT JOIN on exchange rates, SUM, GROUP BY",
     sql="""WITH lot_of_space AS (
  SELECT sp.parking_space_id, lv.parking_lot_id
  FROM parking_space sp
  JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id),
lot_month AS (
  SELECT COALESCE(los.parking_lot_id, pl.parking_lot_id, v.parking_lot_id) AS parking_lot_id,
         TRUNC(p.created_at, 'MM') AS pay_month,
         SUM(p.base_amount - p.discount_value + p.tax_amount) AS total
  FROM payment p
  LEFT JOIN parking_session s    ON s.parking_session_id    = p.parking_session_id
  LEFT JOIN reservation r        ON r.reservation_id        = p.reservation_id
  LEFT JOIN lot_of_space los     ON los.parking_space_id    = COALESCE(s.parking_space_id, r.parking_space_id)
  LEFT JOIN monthly_permit mp    ON mp.monthly_permit_id    = p.monthly_permit_id
  LEFT JOIN subscription_plan pl ON pl.subscription_plan_id = mp.subscription_plan_id
  LEFT JOIN violation v          ON v.violation_id          = p.violation_id
  GROUP BY COALESCE(los.parking_lot_id, pl.parking_lot_id, v.parking_lot_id), TRUNC(p.created_at, 'MM'))
SELECT co.country_name, cu.currency_code,
       SUM(lm.total) AS revenue_local,
       ROUND(SUM(lm.total * CASE WHEN cu.currency_code = 'EGP' THEN 1 ELSE er.rate END), 2) AS revenue_egp
FROM lot_month lm
JOIN parking_lot l ON l.parking_lot_id = lm.parking_lot_id
JOIN district d    ON d.district_id    = l.district_id
JOIN city ci       ON ci.city_id       = d.city_id
JOIN country co    ON co.country_id    = ci.country_id
JOIN currency cu   ON cu.currency_id   = co.currency_id
LEFT JOIN exchange_rate er
       ON er.from_currency_id = cu.currency_id
      AND er.to_currency_id   = (SELECT currency_id FROM currency WHERE currency_code = 'EGP')
      AND er.rate_date        = lm.pay_month
GROUP BY co.country_name, cu.currency_code
ORDER BY revenue_egp DESC""",
     ra="""X ← PAY_LOT * LOT_GEO
J ← X ⟕_{currency_id = from_currency_id ∧ month_start(created_at) = rate_month} RATE
K ← π_{country_name, currency_code, amount, amount_egp}(J)          amount = base_amount − discount_value + tax_amount;  amount_egp = amount · rate',  rate' = 1 if currency_code = 'EGP' else rate  (computed attributes)
RESULT ← ρ_{(country_name, currency_code, revenue_local, revenue_egp)}( _{country_name, currency_code}ℱ_{SUM amount, SUM amount_egp}(K) )""",
     note="Rates are stored on the first day of each month, so the join compares the payment's month start with rate_date. Egypt has no EGP→EGP row, so the rate is taken as 1 only when the currency is EGP (CASE); for any other currency a missing rate stays NULL and is visible, never silently treated as 1. The products are computed columns inside ℱ."),
# ---------------------------------------------------------------------------------------------------------------- 5
dict(n=5, title="Revenue by vehicle type and space type (EGP)",
     purpose="How much parking sessions earn for each combination of vehicle type and space type, in EGP before tax. Helps decide the vehicle and space multipliers.",
     features="Multi-table JOIN (11 tables), SUM, COUNT, GROUP BY",
     sql="""WITH base AS (
  SELECT v.vehicle_model_id, sp.space_type_id, lv.parking_lot_id,
         TRUNC(p.created_at, 'MM') AS pay_month,
         COUNT(*) AS payments,
         SUM(p.base_amount - p.discount_value) AS net
  FROM payment p
  JOIN parking_session s  ON s.parking_session_id = p.parking_session_id
  JOIN vehicle v          ON v.vehicle_id         = s.vehicle_id
  JOIN parking_space sp   ON sp.parking_space_id  = s.parking_space_id
  JOIN parking_zone z     ON z.parking_zone_id    = sp.parking_zone_id
  JOIN parking_level lv   ON lv.parking_level_id  = z.parking_level_id
  WHERE p.parking_session_id IS NOT NULL
  GROUP BY v.vehicle_model_id, sp.space_type_id, lv.parking_lot_id, TRUNC(p.created_at, 'MM'))
SELECT vt.type_name AS vehicle_type, st.type_name AS space_type,
       SUM(b.payments) AS payments,
       ROUND(SUM(b.net * CASE WHEN cu.currency_code = 'EGP' THEN 1 ELSE er.rate END), 2) AS revenue_egp
FROM base b
JOIN vehicle_model vm ON vm.vehicle_model_id = b.vehicle_model_id
JOIN vehicle_type vt  ON vt.vehicle_type_id  = vm.vehicle_type_id
JOIN space_type st    ON st.space_type_id    = b.space_type_id
JOIN parking_lot l    ON l.parking_lot_id    = b.parking_lot_id
JOIN district d       ON d.district_id       = l.district_id
JOIN city ci          ON ci.city_id          = d.city_id
JOIN country co       ON co.country_id       = ci.country_id
JOIN currency cu      ON cu.currency_id      = co.currency_id
LEFT JOIN exchange_rate er
       ON er.from_currency_id = co.currency_id
      AND er.to_currency_id   = (SELECT currency_id FROM currency WHERE currency_code = 'EGP')
      AND er.rate_date        = b.pay_month
GROUP BY vt.type_name, st.type_name
ORDER BY vt.type_name, st.type_name""",
     ra="""SPAY ← π_{payment_id, parking_session_id, created_at, base_amount, discount_value}(σ_{parking_session_id IS NOT NULL}(PAYMENT))
V ← π_{vehicle_id, vehicle_type}( VEHICLE * VEHICLE_MODEL * ρ_{(vehicle_type_id, vehicle_type)}(π_{vehicle_type_id, type_name}(VEHICLE_TYPE)) )          the plate's country_id is projected away
S ← π_{parking_space_id, space_type}( PARKING_SPACE * ρ_{(space_type_id, space_type)}(π_{space_type_id, type_name}(SPACE_TYPE)) )
X ← SPAY * π_{parking_session_id, vehicle_id, parking_space_id}(PARKING_SESSION) * V * S * LOT_OF_SPACE * LOT_GEO
J ← X ⟕_{currency_id = from_currency_id ∧ month_start(created_at) = rate_month} RATE
RESULT ← ρ_{(vehicle_type, space_type, payments, revenue_egp)}( _{vehicle_type, space_type}ℱ_{COUNT payment_id, SUM ((base_amount − discount_value) · rate')}(J) )          rate' = 1 if currency_code = 'EGP' else rate""",
     note="Only session payments have a vehicle and a space, so reservation, permit and fine payments are not in this report. RATE is one of the shared definitions."),
# ---------------------------------------------------------------------------------------------------------------- 6
dict(n=6, title="Busiest lot(s)",
     purpose="The lot, or lots in a tie, with the highest number of parking sessions. ORDER BY and top-N have no relational algebra, so the highest count is found with MAX in a subquery.",
     features="GROUP BY, COUNT, MAX in a subquery, JOIN",
     sql="""WITH sessions_per_lot AS (
  SELECT lv.parking_lot_id, COUNT(*) AS sessions,
         MAX(COUNT(*)) OVER () AS max_sessions
  FROM parking_session s
  JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
  JOIN parking_zone  z  ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
  GROUP BY lv.parking_lot_id)
SELECT l.lot_name, x.sessions
FROM sessions_per_lot x
JOIN parking_lot l ON l.parking_lot_id = x.parking_lot_id
WHERE x.sessions = x.max_sessions""",
     ra="""N ← ρ_{(parking_lot_id, sessions)}( _{parking_lot_id}ℱ_{COUNT parking_session_id}(PARKING_SESSION * LOT_OF_SPACE) )
M ← ρ_{(max_sessions)}( ℱ_{MAX sessions}(N) )
RESULT ← π_{lot_name, sessions}( PARKING_LOT * σ_{sessions = max_sessions}(N × M) )""",
     note="N × M pairs every lot's count with the single maximum row; the selection keeps the lots equal to the maximum."),
# ---------------------------------------------------------------------------------------------------------------- 7
dict(n=7, title="Sessions longer than twice their lot's average",
     purpose="Closed sessions that lasted more than twice the average closed session of the same lot, to spot unusual stays (candidates for lost-ticket or overstay checks).",
     features="Nested (correlated) subquery, AVG, JOIN",
     sql="""WITH ses AS (
  SELECT s.parking_session_id, lv.parking_lot_id,
         (CAST(s.exit_time AS DATE) - CAST(s.entry_time AS DATE)) * 1440 AS minutes,
         AVG((CAST(s.exit_time AS DATE) - CAST(s.entry_time AS DATE)) * 1440)
           OVER (PARTITION BY lv.parking_lot_id) AS lot_avg
  FROM parking_session s
  JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
  JOIN parking_zone  z  ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
  WHERE s.exit_time IS NOT NULL)
SELECT l.lot_name, x.parking_session_id, ROUND(x.minutes) AS minutes,
       ROUND(x.lot_avg) AS lot_average
FROM ses x
JOIN parking_lot l ON l.parking_lot_id = x.parking_lot_id
WHERE x.minutes > 2 * x.lot_avg
ORDER BY x.minutes DESC""",
     ra="""SES ← π_{parking_session_id, parking_lot_id, minutes}( σ_{exit_time IS NOT NULL}(PARKING_SESSION) * LOT_OF_SPACE )          minutes = exit_time − entry_time (computed attribute)
A ← ρ_{(parking_lot_id, avg_minutes)}( _{parking_lot_id}ℱ_{AVERAGE minutes}(SES) )
RESULT ← π_{lot_name, parking_session_id, minutes, avg_minutes}( PARKING_LOT * σ_{minutes > 2 · avg_minutes}(SES * A) )""",
     note="The correlated subquery of the SQL is the grouped average A joined back on parking_lot_id."),
# ---------------------------------------------------------------------------------------------------------------- 8
dict(n=8, title="Customers with a permit and a reservation",
     purpose="Customers who hold a monthly permit and also book reservations: good targets for a combined offer.",
     features="INTERSECT, IN, JOIN",
     sql="""SELECT c.customer_id, c.first_name, c.last_name, c.email
FROM customer c
WHERE c.customer_id IN (
        SELECT customer_id FROM monthly_permit WHERE customer_id IS NOT NULL
        INTERSECT
        SELECT customer_id FROM reservation)
ORDER BY c.last_name, c.first_name""",
     ra="""P ← π_{customer_id}(σ_{customer_id IS NOT NULL}(MONTHLY_PERMIT))
R ← π_{customer_id}(RESERVATION)
BOTH ← P ∩ R
RESULT ← π_{customer_id, first_name, last_name, email}(CUSTOMER * BOTH)""",
     note="Corporate permits have no customer_id and are removed first."),
# ---------------------------------------------------------------------------------------------------------------- 9
dict(n=9, title="Vehicles registered but never parked",
     purpose="Vehicles in the register that have never had a parking session, so the owners could be contacted or the records cleaned.",
     features="MINUS, IN, JOIN of 4 tables",
     sql="""SELECT v.vehicle_id, v.plate_number, co.iso_code, vt.type_name AS vehicle_type, vm.make, vm.model_name
FROM vehicle v
JOIN country co       ON co.country_id       = v.country_id
JOIN vehicle_model vm ON vm.vehicle_model_id = v.vehicle_model_id
JOIN vehicle_type vt  ON vt.vehicle_type_id  = vm.vehicle_type_id
WHERE v.vehicle_id IN (
        SELECT vehicle_id FROM vehicle
        MINUS
        SELECT vehicle_id FROM parking_session)
ORDER BY v.plate_number""",
     ra="""NEVER ← π_{vehicle_id}(VEHICLE) − π_{vehicle_id}(PARKING_SESSION)
RESULT ← π_{vehicle_id, plate_number, iso_code, type_name, make, model_name}( NEVER * VEHICLE * COUNTRY * VEHICLE_MODEL * VEHICLE_TYPE )""",
     note="VEHICLE_MODEL and VEHICLE_TYPE both have the attribute vehicle_type_id, so VEHICLE * VEHICLE_MODEL joins on vehicle_model_id and the result joins VEHICLE_TYPE on vehicle_type_id; country and currency attributes are projected away."),
dict(n="9b", title="Vehicles that have parked in every lot of Egypt",
     purpose="Loyal vehicles: those that have a parking session in EVERY lot of the country 'EG' (a 'for all' question, so relational division). Useful for a loyalty offer in Egypt.",
     features="Relational division (NOT EXISTS ... NOT EXISTS), JOIN of 4 tables",
     sql="""WITH eg_lots AS (
  SELECT /*+ MATERIALIZE */ l.parking_lot_id
  FROM parking_lot l
  JOIN district d ON d.district_id = l.district_id
  JOIN city ci    ON ci.city_id    = d.city_id
  JOIN country co ON co.country_id = ci.country_id
  WHERE co.iso_code = 'EG'),
veh_lots AS (
  SELECT /*+ MATERIALIZE */ DISTINCT s.vehicle_id, lv.parking_lot_id
  FROM parking_session s
  JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
  JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id)
SELECT v.vehicle_id, v.plate_number
FROM vehicle v
WHERE NOT EXISTS (
        SELECT 1
        FROM eg_lots e
        WHERE NOT EXISTS (
                SELECT 1
                FROM veh_lots vl
                WHERE vl.vehicle_id = v.vehicle_id AND vl.parking_lot_id = e.parking_lot_id))
ORDER BY v.plate_number""",
     ra="""VL ← π_{vehicle_id, parking_lot_id}(PARKING_SESSION * LOT_OF_SPACE)
EG ← π_{parking_lot_id}( PARKING_LOT * DISTRICT * CITY * σ_{iso_code = 'EG'}(COUNTRY) )
RESULT ← π_{vehicle_id, plate_number}( (VL ÷ EG) * VEHICLE )""",
     note="Division: VL(vehicle_id, parking_lot_id) ÷ EG(parking_lot_id) gives the vehicle_id values that are paired with every lot of EG. In SQL it is the double NOT EXISTS (there is no lot of Egypt in which the vehicle has no session)."),
# ---------------------------------------------------------------------------------------------------------------- 10
dict(n=10, title="Contact list of customers and employees",
     purpose="One list of everyone the company may need to contact: customers (with an e-mail address on file, phone if they have one) and employees, with name, kind, e-mail and phone.",
     features="UNION, LIKE, LEFT JOIN",
     sql="""SELECT c.first_name || ' ' || c.last_name AS full_name, 'Customer' AS kind, c.email, cp.phone_number AS phone
FROM customer c
LEFT JOIN customer_phone cp ON cp.customer_id = c.customer_id
WHERE c.email LIKE '%_@_%._%'
UNION
SELECT e.first_name || ' ' || e.last_name, e.job_role, e.email, e.phone
FROM employee e
ORDER BY 1""",
     ra="""C ← ρ_{(full_name, kind, email, phone)}( π_{name, kind, email, phone_number}( σ_{email LIKE '%_@_%._%'}(CUSTOMER ⟕ CUSTOMER_PHONE) ) )          name = first_name ∘ ' ' ∘ last_name and kind = 'Customer' (computed attributes)
E ← ρ_{(full_name, kind, email, phone)}( π_{name, job_role, email, phone}(EMPLOYEE) )          name = first_name ∘ ' ' ∘ last_name
RESULT ← C ∪ E""",
     note="∘ is string concatenation, and the constant 'Customer' is a computed column (extended projection). Both operands have four compatible attributes, so ∪ is allowed; duplicates are removed."),
# ---------------------------------------------------------------------------------------------------------------- 11
dict(n=11, title="Reservation no-show rate",
     purpose="For each lot, how many reservations were made, cancelled, used and missed (no-show), and the no-show rate among reservations that were not cancelled and whose window has ended. Lots without reservations still appear.",
     features="LEFT (outer) JOIN, CASE, GROUP BY, SUM, COUNT",
     sql="""SELECT l.lot_name,
       COUNT(r.reservation_id) AS reservations,
       SUM(CASE WHEN r.cancelled_at IS NOT NULL THEN 1 ELSE 0 END) AS cancelled,
       SUM(CASE WHEN r.cancelled_at IS NULL AND ses.parking_session_id IS NOT NULL THEN 1 ELSE 0 END) AS used,
       SUM(CASE WHEN r.cancelled_at IS NULL AND r.end_time < SYSTIMESTAMP AND ses.parking_session_id IS NULL THEN 1 ELSE 0 END) AS no_show,
       ROUND(100 * SUM(CASE WHEN r.cancelled_at IS NULL AND r.end_time < SYSTIMESTAMP AND ses.parking_session_id IS NULL THEN 1 ELSE 0 END)
             / NULLIF(SUM(CASE WHEN r.cancelled_at IS NULL AND r.end_time < SYSTIMESTAMP THEN 1 ELSE 0 END), 0), 1) AS no_show_pct
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
JOIN parking_space sp ON sp.parking_zone_id = z.parking_zone_id
LEFT JOIN reservation r     ON r.parking_space_id = sp.parking_space_id
LEFT JOIN parking_session ses ON ses.reservation_id = r.reservation_id
GROUP BY l.lot_name
ORDER BY l.lot_name""",
     ra="""LS ← PARKING_LOT * PARKING_LEVEL * PARKING_ZONE * PARKING_SPACE
S ← ρ_{(reservation_id, session_id)}(π_{reservation_id, parking_session_id}(PARKING_SESSION))
J ← (LS ⟕ RESERVATION) ⟕ S
TOTAL(lot_name, reservations) ← _{lot_name}ℱ_{COUNT reservation_id}(J)
CANCELLED(lot_name, cancelled) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NOT NULL}(J))
USED(lot_name, used) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NULL ∧ session_id IS NOT NULL}(J))
ENDED(lot_name, ended) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NULL ∧ end_time < now}(J))
NOSHOW(lot_name, no_show) ← _{lot_name}ℱ_{COUNT reservation_id}(σ_{cancelled_at IS NULL ∧ end_time < now ∧ session_id IS NULL}(J))
RESULT ← TOTAL ⟕ CANCELLED ⟕ USED ⟕ NOSHOW ⟕ ENDED          joined on lot_name; a missing count is 0; no_show_pct = 100 · no_show / ended (computed attribute)""",
     note="Each CASE counter of the SQL is a COUNT over a selection of the outer-joined relation J. Lots with no matching row get 0 or NULL in the extra columns."),
# ---------------------------------------------------------------------------------------------------------------- 12
dict(n=12, title="Permits expiring in 30 days",
     purpose="Active or suspended monthly permits whose end date falls between today and 30 days from now, with the holder (customer or company), lot and plan, so the office can offer a renewal.",
     features="Date conditions (BETWEEN), IN, LEFT JOINs, COALESCE",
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
     ra="""E ← σ_{permit_status IN ('ACTIVE','SUSPENDED') ∧ end_date ≥ today ∧ end_date ≤ today + 30}(MONTHLY_PERMIT)
J ← ((E * SUBSCRIPTION_PLAN * PARKING_LOT) ⟕ CUSTOMER) ⟕ CORPORATE_ACCOUNT
RESULT ← π_{monthly_permit_id, holder, lot_name, plan_name, end_date, days_left}(J)          holder = first_name ∘ ' ' ∘ last_name if the permit has a customer, else company_name;  days_left = end_date − today  (computed attributes)""",
     note="holder is the customer's name or, for a corporate permit, the company name (COALESCE). days_left is a computed column."),
# ---------------------------------------------------------------------------------------------------------------- 13
dict(n=13, title="Unpaid violations",
     purpose="Violations for which no payment has been recorded, with the vehicle, lot and how many days they have been open. The enforcement officer uses it to follow up fines.",
     features="NOT EXISTS, JOIN of 5 tables",
     sql="""SELECT v.violation_id, vt.type_name AS violation, ve.plate_number, l.lot_name, v.issued_at, v.fine_amount,
       TRUNC(SYSDATE) - TRUNC(v.issued_at) AS days_open
FROM violation v
JOIN violation_type vt ON vt.violation_type_id = v.violation_type_id
JOIN vehicle ve        ON ve.vehicle_id        = v.vehicle_id
JOIN parking_lot l     ON l.parking_lot_id     = v.parking_lot_id
WHERE NOT EXISTS (SELECT 1 FROM payment p WHERE p.violation_id = v.violation_id)
ORDER BY v.issued_at""",
     ra="""UNPAID ← π_{violation_id}(VIOLATION) − π_{violation_id}(σ_{violation_id IS NOT NULL}(PAYMENT))
RESULT ← π_{violation_id, type_name, plate_number, lot_name, issued_at, fine_amount, today − issued_at}( UNPAID * VIOLATION * VIOLATION_TYPE * VEHICLE * PARKING_LOT )""",
     note="NOT EXISTS is the SQL form of the relational difference: all violations minus those that have a payment."),
# ---------------------------------------------------------------------------------------------------------------- 14
dict(n=14, title="Cashier drawer variance",
     purpose="For every closed cash drawer session with a difference, the money counted at closing against the expected balance (opening balance + cash payments − cash refunds, BR-18). The finance officer investigates the differences.",
     features="JOINs with derived tables, SUM, outer join",
     sql="""SELECT d.cash_drawer_session_id, e.first_name || ' ' || e.last_name AS cashier, l.lot_name,
       TRUNC(d.opened_at) AS day, d.opening_balance,
       NVL(pay.cash_in, 0)  AS cash_payments,
       NVL(ref.cash_out, 0) AS cash_refunds,
       d.opening_balance + NVL(pay.cash_in, 0) - NVL(ref.cash_out, 0) AS expected,
       d.counted_balance,
       d.counted_balance - (d.opening_balance + NVL(pay.cash_in, 0) - NVL(ref.cash_out, 0)) AS variance
FROM cash_drawer_session d
JOIN employee e ON e.employee_id = d.cashier_id
JOIN gate g     ON g.gate_id     = d.gate_id
JOIN parking_lot l ON l.parking_lot_id = g.parking_lot_id
LEFT JOIN (SELECT cash_drawer_session_id, SUM(base_amount - discount_value + tax_amount) AS cash_in
           FROM payment WHERE cash_drawer_session_id IS NOT NULL
           GROUP BY cash_drawer_session_id) pay ON pay.cash_drawer_session_id = d.cash_drawer_session_id
LEFT JOIN (SELECT p.cash_drawer_session_id, SUM(r.refund_amount) AS cash_out
           FROM refund r JOIN payment p ON p.payment_id = r.payment_id
           WHERE p.cash_drawer_session_id IS NOT NULL
           GROUP BY p.cash_drawer_session_id) ref ON ref.cash_drawer_session_id = d.cash_drawer_session_id
WHERE d.closed_at IS NOT NULL
  AND d.counted_balance <> d.opening_balance + NVL(pay.cash_in, 0) - NVL(ref.cash_out, 0)
ORDER BY ABS(d.counted_balance - (d.opening_balance + NVL(pay.cash_in, 0) - NVL(ref.cash_out, 0))) DESC, d.cash_drawer_session_id""",
     ra="""PAY(cash_drawer_session_id, cash_in) ← _{cash_drawer_session_id}ℱ_{SUM (base_amount − discount_value + tax_amount)}(σ_{cash_drawer_session_id IS NOT NULL}(PAYMENT))
REF(cash_drawer_session_id, cash_out) ← _{cash_drawer_session_id}ℱ_{SUM refund_amount}(π_{cash_drawer_session_id, refund_amount}(σ_{cash_drawer_session_id IS NOT NULL}(REFUND * PAYMENT)))
D ← σ_{closed_at IS NOT NULL}(CASH_DRAWER_SESSION)
J ← ((D ⟕ PAY) ⟕ REF) * ρ_{(cashier_id, cashier_first, cashier_last)}(π_{employee_id, first_name, last_name}(EMPLOYEE)) * GATE * PARKING_LOT
RESULT ← σ_{counted_balance ≠ opening_balance + cash_in − cash_out}(J)          a missing cash_in or cash_out is 0; expected = opening_balance + cash_in − cash_out and variance = counted_balance − expected (computed attributes)""",
     note="Cash payments of a drawer are the payments that point to it; the refunds are those of the same payments (a refund is paid at the drawer that took the payment)."),
# ---------------------------------------------------------------------------------------------------------------- 15
dict(n=15, title="Refunds by payment method and currency",
     purpose="For each currency and payment method (cash, card, wallet): how many payments were made, the amount paid, how many were refunded in whole or part, the amount refunded and the refund ratio. EGP and SAR are never added together.",
     features="UNION ALL (CTE), JOIN, LEFT JOIN, GROUP BY, SUM, ratio",
     sql="""WITH lot_of_space AS (
  SELECT sp.parking_space_id, lv.parking_lot_id
  FROM parking_space sp
  JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id),
rf AS (
  SELECT payment_id, SUM(refund_amount) AS refunded
  FROM refund
  GROUP BY payment_id),
lot_method AS (
  SELECT COALESCE(los.parking_lot_id, pl.parking_lot_id, v.parking_lot_id) AS parking_lot_id,
         p.payment_method,
         COUNT(*) AS payments,
         SUM(p.base_amount - p.discount_value + p.tax_amount) AS paid,
         COUNT(rf.payment_id) AS refunded_payments,
         NVL(SUM(rf.refunded), 0) AS refunded
  FROM payment p
  LEFT JOIN parking_session s    ON s.parking_session_id    = p.parking_session_id
  LEFT JOIN reservation r        ON r.reservation_id        = p.reservation_id
  LEFT JOIN lot_of_space los     ON los.parking_space_id    = COALESCE(s.parking_space_id, r.parking_space_id)
  LEFT JOIN monthly_permit mp    ON mp.monthly_permit_id    = p.monthly_permit_id
  LEFT JOIN subscription_plan pl ON pl.subscription_plan_id = mp.subscription_plan_id
  LEFT JOIN violation v          ON v.violation_id          = p.violation_id
  LEFT JOIN rf                   ON rf.payment_id           = p.payment_id
  GROUP BY COALESCE(los.parking_lot_id, pl.parking_lot_id, v.parking_lot_id), p.payment_method)
SELECT cu.currency_code, lm.payment_method,
       SUM(lm.payments) AS payments,
       SUM(lm.paid) AS paid,
       SUM(lm.refunded_payments) AS refunded_payments,
       SUM(lm.refunded) AS refunded,
       ROUND(100 * SUM(lm.refunded) / SUM(lm.paid), 2) AS refund_pct
FROM lot_method lm
JOIN parking_lot l ON l.parking_lot_id = lm.parking_lot_id
JOIN district d    ON d.district_id    = l.district_id
JOIN city ci       ON ci.city_id       = d.city_id
JOIN country co    ON co.country_id    = ci.country_id
JOIN currency cu   ON cu.currency_id   = co.currency_id
GROUP BY cu.currency_code, lm.payment_method
ORDER BY cu.currency_code, lm.payment_method""",
     ra="""RF(payment_id, refunded) ← _{payment_id}ℱ_{SUM refund_amount}(REFUND)
X ← PAY_LOT * LOT_GEO * π_{payment_id, payment_method}(PAYMENT)
J ← X ⟕ RF
RESULT ← ρ_{(currency_code, payment_method, payments, paid, refunded_payments, refunded)}( _{currency_code, payment_method}ℱ_{COUNT payment_id, SUM amount, COUNT refunded, SUM refunded}(J) )          amount = base_amount − discount_value + tax_amount;  refund_pct = 100 · refunded / paid (computed attribute)""",
     note="Amounts are grouped by currency, so EGP and SAR are never added. PAY_LOT and LOT_GEO are the shared definitions (every payment with its lot, every lot with its country and currency)."),
# ---------------------------------------------------------------------------------------------------------------- 16
dict(n=16, title="Under-used lots and suggested price cut",
     purpose="Lots whose average occupancy over the last 30 days is below 40%, shown with the district's demand level and, as a suggestion only, the current tariff prices lowered by 10%. No price is changed.",
     features="Subquery (derived table), aggregate with arithmetic, HAVING, JOIN of 7 tables",
     sql="""WITH lot_of_space AS (
  SELECT sp.parking_space_id, lv.parking_lot_id
  FROM parking_space sp
  JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id),
cap AS (
  SELECT parking_lot_id, COUNT(*) AS spaces
  FROM lot_of_space
  GROUP BY parking_lot_id),
occ AS (
  SELECT los.parking_lot_id,
         SUM(GREATEST(0, (LEAST(CAST(NVL(s.exit_time, SYSTIMESTAMP) AS DATE), SYSDATE)
                        - GREATEST(CAST(s.entry_time AS DATE), SYSDATE - 30)) * 1440)) AS occupied_minutes
  FROM parking_session s
  JOIN lot_of_space los ON los.parking_space_id = s.parking_space_id
  WHERE s.exit_time IS NULL OR s.exit_time >= SYSDATE - 30
  GROUP BY los.parking_lot_id),
under_lots AS (
  SELECT l.parking_lot_id, l.lot_name, d.district_name, d.demand_level,
         ROUND(100 * NVL(o.occupied_minutes, 0) / (c.spaces * 30 * 1440), 1) AS occupancy_pct
  FROM parking_lot l
  JOIN district d ON d.district_id = l.district_id
  JOIN cap c      ON c.parking_lot_id = l.parking_lot_id
  LEFT JOIN occ o ON o.parking_lot_id = l.parking_lot_id
  WHERE 100 * NVL(o.occupied_minutes, 0) / (c.spaces * 30 * 1440) < 40)
SELECT u.lot_name, u.district_name, u.demand_level, u.occupancy_pct,
       tr.from_minute, tr.to_minute,
       ROUND(AVG(tr.price), 2) AS current_price,
       ROUND(AVG(tr.price) * 0.9, 2) AS suggested_price
FROM under_lots u
JOIN parking_level lv ON lv.parking_lot_id = u.parking_lot_id
JOIN parking_zone z   ON z.parking_level_id = lv.parking_level_id
JOIN tariff t         ON t.parking_zone_id = z.parking_zone_id AND t.valid_to IS NULL
JOIN tariff_rule tr   ON tr.tariff_id = t.tariff_id
GROUP BY u.lot_name, u.district_name, u.demand_level, u.occupancy_pct, tr.from_minute, tr.to_minute
ORDER BY u.lot_name, tr.from_minute""",
     ra="""CAP ← _{parking_lot_id}ℱ_{COUNT parking_space_id}(LOT_OF_SPACE)
OCC(parking_lot_id, occupied_minutes) ← _{parking_lot_id}ℱ_{SUM overlap_minutes}( PARKING_SESSION * LOT_OF_SPACE )          overlap_minutes = minutes of the session inside the last 30 days (computed attribute)
LOT_OCC ← π_{parking_lot_id}(PARKING_LOT) ⟕ OCC          a lot with no session has no occupied minutes (0)
LOT_OF_ZONE ← π_{parking_zone_id, parking_lot_id}(PARKING_ZONE * PARKING_LEVEL)
PRICES ← π_{parking_lot_id, from_minute, to_minute, price}( LOT_OF_ZONE * σ_{valid_to IS NULL}(TARIFF) * TARIFF_RULE )
J ← PARKING_LOT * DISTRICT * CAP * LOT_OCC * PRICES
G ← _{lot_name, district_name, demand_level, spaces, occupied_minutes, from_minute, to_minute}ℱ_{AVERAGE price}(J)
RESULT ← σ_{100 · occupied_minutes / (spaces · 30 · 1440) < 40}(G)          occupancy_pct and suggested_price = 0.9 · price are computed attributes""",
     note="Occupancy = occupied space-minutes ÷ (spaces × minutes in 30 days). HAVING is a selection after the grouping. The 10% reduction is only displayed."),
]
