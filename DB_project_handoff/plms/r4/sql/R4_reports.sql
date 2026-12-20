-- PLMS R4: the 16 DQL reports (Oracle). Run as PARKING after r3/sql/01-05. Each report is a SELECT; nothing is changed.
-- Reports 3a and 3b are the daily and monthly halves of report 3. Generated from r4/build/reports_def.py.
SET PAGESIZE 100 LINESIZE 220

-- ===== Report 1: Current occupancy per lot and zone =====
-- For each lot and zone, how many spaces are in each status right now (available, occupied, reserved, blocked, out of service). Used by the manager at the start of a shift.
-- SQL features: JOIN of 4 tables, GROUP BY, COUNT
SELECT l.lot_name, z.zone_code, s.space_status, COUNT(*) AS spaces
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
JOIN parking_space s  ON s.parking_zone_id  = z.parking_zone_id
GROUP BY l.lot_name, z.zone_code, s.space_status
ORDER BY l.lot_name, z.zone_code, s.space_status;

-- ===== Report 2: Occupancy rate by hour of day per lot =====
-- For each lot and each hour of the day, the average share of its spaces that were occupied over the last 30 days. It shows when each lot is busy and supports pricing by time of day.
-- SQL features: CROSS JOIN of generated days and hours, LEFT JOIN, GROUP BY, COUNT
WITH days AS (SELECT TRUNC(SYSDATE) - LEVEL AS d FROM dual CONNECT BY LEVEL <= 30),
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
ORDER BY l.lot_name, hrs.h;

-- ===== Report 3a: Daily revenue per lot, last 14 days =====
-- Amount paid per lot per day over the last 14 days, in each lot's own currency.
-- SQL features: UNION ALL (inside the CTE), multi-table JOIN, SUM, GROUP BY
WITH recent_pay AS (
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
ORDER BY l.lot_name, dl.pay_day;

-- ===== Report 3b: Monthly revenue per lot (months above 1,000) =====
-- Amount paid per lot per month, keeping only the months where a lot collected more than 1,000 in its own currency.
-- SQL features: SUM, GROUP BY, HAVING
WITH lot_of_space AS (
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
ORDER BY l.lot_name, ml.month;

-- ===== Report 4: Revenue per country in EGP =====
-- Total amount paid in each country, shown in its own currency and converted to Egyptian pounds with the exchange rate of the month of each payment. Head office reports in one currency.
-- SQL features: UNION ALL (CTE), JOIN of 8 tables, LEFT JOIN on exchange rates, SUM, GROUP BY
WITH lot_of_space AS (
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
ORDER BY revenue_egp DESC;

-- ===== Report 5: Revenue by vehicle type and space type (EGP) =====
-- How much parking sessions earn for each combination of vehicle type and space type, in EGP before tax. Helps decide the vehicle and space multipliers.
-- SQL features: Multi-table JOIN (11 tables), SUM, COUNT, GROUP BY
WITH base AS (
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
ORDER BY vt.type_name, st.type_name;

-- ===== Report 6: Busiest lot(s) =====
-- The lot, or lots in a tie, with the highest number of parking sessions. ORDER BY and top-N have no relational algebra, so the highest count is found with MAX in a subquery.
-- SQL features: GROUP BY, COUNT, MAX in a subquery, JOIN
WITH sessions_per_lot AS (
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
WHERE x.sessions = x.max_sessions;

-- ===== Report 7: Sessions longer than twice their lot's average =====
-- Closed sessions that lasted more than twice the average closed session of the same lot, to spot unusual stays (candidates for lost-ticket or overstay checks).
-- SQL features: Nested (correlated) subquery, AVG, JOIN
WITH ses AS (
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
ORDER BY x.minutes DESC;

-- ===== Report 8: Customers with a permit and a reservation =====
-- Customers who hold a monthly permit and also book reservations: good targets for a combined offer.
-- SQL features: INTERSECT, IN, JOIN
SELECT c.customer_id, c.first_name, c.last_name, c.email
FROM customer c
WHERE c.customer_id IN (
        SELECT customer_id FROM monthly_permit WHERE customer_id IS NOT NULL
        INTERSECT
        SELECT customer_id FROM reservation)
ORDER BY c.last_name, c.first_name;

-- ===== Report 9: Vehicles registered but never parked =====
-- Vehicles in the register that have never had a parking session, so the owners could be contacted or the records cleaned.
-- SQL features: MINUS, IN, JOIN of 4 tables
SELECT v.vehicle_id, v.plate_number, co.iso_code, vt.type_name AS vehicle_type, vm.make, vm.model_name
FROM vehicle v
JOIN country co       ON co.country_id       = v.country_id
JOIN vehicle_model vm ON vm.vehicle_model_id = v.vehicle_model_id
JOIN vehicle_type vt  ON vt.vehicle_type_id  = vm.vehicle_type_id
WHERE v.vehicle_id IN (
        SELECT vehicle_id FROM vehicle
        MINUS
        SELECT vehicle_id FROM parking_session)
ORDER BY v.plate_number;

-- ===== Report 9b: Vehicles that have parked in every lot of Egypt =====
-- Loyal vehicles: those that have a parking session in EVERY lot of the country 'EG' (a 'for all' question, so relational division). Useful for a loyalty offer in Egypt.
-- SQL features: Relational division (NOT EXISTS ... NOT EXISTS), JOIN of 4 tables
WITH eg_lots AS (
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
ORDER BY v.plate_number;

-- ===== Report 10: Contact list of customers and employees =====
-- One list of everyone the company may need to contact: customers (with an e-mail address on file, phone if they have one) and employees, with name, kind, e-mail and phone.
-- SQL features: UNION, LIKE, LEFT JOIN
SELECT c.first_name || ' ' || c.last_name AS full_name, 'Customer' AS kind, c.email, cp.phone_number AS phone
FROM customer c
LEFT JOIN customer_phone cp ON cp.customer_id = c.customer_id
WHERE c.email LIKE '%_@_%._%'
UNION
SELECT e.first_name || ' ' || e.last_name, e.job_role, e.email, e.phone
FROM employee e
ORDER BY 1;

-- ===== Report 11: Reservation no-show rate =====
-- For each lot, how many reservations were made, cancelled, used and missed (no-show), and the no-show rate among reservations that were not cancelled and whose window has ended. Lots without reservations still appear.
-- SQL features: LEFT (outer) JOIN, CASE, GROUP BY, SUM, COUNT
SELECT l.lot_name,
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
ORDER BY l.lot_name;

-- ===== Report 12: Permits expiring in 30 days =====
-- Active or suspended monthly permits whose end date falls between today and 30 days from now, with the holder (customer or company), lot and plan, so the office can offer a renewal.
-- SQL features: Date conditions (BETWEEN), IN, LEFT JOINs, COALESCE
SELECT mp.monthly_permit_id,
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
ORDER BY mp.end_date;

-- ===== Report 13: Unpaid violations =====
-- Violations for which no payment has been recorded, with the vehicle, lot and how many days they have been open. The enforcement officer uses it to follow up fines.
-- SQL features: NOT EXISTS, JOIN of 5 tables
SELECT v.violation_id, vt.type_name AS violation, ve.plate_number, l.lot_name, v.issued_at, v.fine_amount,
       TRUNC(SYSDATE) - TRUNC(v.issued_at) AS days_open
FROM violation v
JOIN violation_type vt ON vt.violation_type_id = v.violation_type_id
JOIN vehicle ve        ON ve.vehicle_id        = v.vehicle_id
JOIN parking_lot l     ON l.parking_lot_id     = v.parking_lot_id
WHERE NOT EXISTS (SELECT 1 FROM payment p WHERE p.violation_id = v.violation_id)
ORDER BY v.issued_at;

-- ===== Report 14: Cashier drawer variance =====
-- For every closed cash drawer session with a difference, the money counted at closing against the expected balance (opening balance + cash payments − cash refunds, BR-18). The finance officer investigates the differences.
-- SQL features: JOINs with derived tables, SUM, outer join
SELECT d.cash_drawer_session_id, e.first_name || ' ' || e.last_name AS cashier, l.lot_name,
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
ORDER BY ABS(d.counted_balance - (d.opening_balance + NVL(pay.cash_in, 0) - NVL(ref.cash_out, 0))) DESC, d.cash_drawer_session_id;

-- ===== Report 15: Refunds by payment method and currency =====
-- For each currency and payment method (cash, card, wallet): how many payments were made, the amount paid, how many were refunded in whole or part, the amount refunded and the refund ratio. EGP and SAR are never added together.
-- SQL features: UNION ALL (CTE), JOIN, LEFT JOIN, GROUP BY, SUM, ratio
WITH lot_of_space AS (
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
ORDER BY cu.currency_code, lm.payment_method;

-- ===== Report 16: Under-used lots and suggested price cut =====
-- Lots whose average occupancy over the last 30 days is below 40%, shown with the district's demand level and, as a suggestion only, the current tariff prices lowered by 10%. No price is changed.
-- SQL features: Subquery (derived table), aggregate with arithmetic, HAVING, JOIN of 7 tables
WITH lot_of_space AS (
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
ORDER BY u.lot_name, tr.from_minute;
