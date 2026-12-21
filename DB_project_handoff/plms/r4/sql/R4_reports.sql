-- PLMS R4: 18 DQL queries in 16 numbered reports (Oracle). Run as PARKING after r3/sql/01-05. Each report is a SELECT; nothing is changed.
-- Reports 3a and 3b are the daily and monthly halves of report 3. Generated from r4/build/reports_def.py.
SET PAGESIZE 100 LINESIZE 220

-- ===== Report 1: Current occupancy per lot and zone =====
-- For each lot and zone, how many spaces are in each status right now (available, occupied, reserved, blocked, out of service). The manager
-- checks it at the start of a shift.
-- SQL features: JOIN of 4 tables, GROUP BY, COUNT
SELECT l.lot_name, z.zone_code, s.space_status, COUNT(*) AS spaces
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone  z  ON z.parking_level_id = lv.parking_level_id
JOIN parking_space s  ON s.parking_zone_id  = z.parking_zone_id
GROUP BY l.lot_name, z.zone_code, s.space_status
ORDER BY l.lot_name, z.zone_code, s.space_status;

-- ===== Report 2: Entries per hour of day per lot =====
-- For each lot, how many vehicles entered in each hour of the day (0 to 23), counting all sessions on record. The hours with the biggest
-- counts are the busy hours of that lot.
-- SQL features: JOIN of 5 tables, GROUP BY, COUNT, TO_CHAR
SELECT l.lot_name, TO_NUMBER(TO_CHAR(s.entry_time, 'HH24')) AS hour_of_day, COUNT(*) AS entries
FROM parking_session s
JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
JOIN parking_lot l    ON l.parking_lot_id    = lv.parking_lot_id
GROUP BY l.lot_name, TO_NUMBER(TO_CHAR(s.entry_time, 'HH24'))
ORDER BY l.lot_name, hour_of_day;

-- ===== Report 3a: Daily revenue per lot, last 14 days =====
-- Amount paid for parking sessions per lot per day over the last 14 days, in each lot's own currency.
-- SQL features: JOIN of 6 tables, SUM, COUNT, GROUP BY, date condition
SELECT l.lot_name, TRUNC(p.created_at) AS pay_day, COUNT(*) AS payments,
       SUM(p.base_amount - p.discount_value + p.tax_amount) AS revenue
FROM payment p
JOIN parking_session s ON s.parking_session_id = p.parking_session_id
JOIN parking_space sp  ON sp.parking_space_id  = s.parking_space_id
JOIN parking_zone z    ON z.parking_zone_id    = sp.parking_zone_id
JOIN parking_level lv  ON lv.parking_level_id  = z.parking_level_id
JOIN parking_lot l     ON l.parking_lot_id     = lv.parking_lot_id
WHERE p.created_at >= TRUNC(SYSDATE) - 13 AND p.created_at <= SYSDATE
GROUP BY l.lot_name, TRUNC(p.created_at)
ORDER BY l.lot_name, pay_day;

-- ===== Report 3b: Monthly revenue per lot (months above 1,000) =====
-- Amount paid for parking sessions per lot per month. Only the months where a lot collected more than 1,000 in its own currency are kept.
-- SQL features: JOIN of 6 tables, SUM, COUNT, GROUP BY, HAVING
SELECT l.lot_name, TO_CHAR(p.created_at, 'YYYY-MM') AS month, COUNT(*) AS payments,
       SUM(p.base_amount - p.discount_value + p.tax_amount) AS revenue
FROM payment p
JOIN parking_session s ON s.parking_session_id = p.parking_session_id
JOIN parking_space sp  ON sp.parking_space_id  = s.parking_space_id
JOIN parking_zone z    ON z.parking_zone_id    = sp.parking_zone_id
JOIN parking_level lv  ON lv.parking_level_id  = z.parking_level_id
JOIN parking_lot l     ON l.parking_lot_id     = lv.parking_lot_id
GROUP BY l.lot_name, TO_CHAR(p.created_at, 'YYYY-MM')
HAVING SUM(p.base_amount - p.discount_value + p.tax_amount) > 1000
ORDER BY l.lot_name, month;

-- ===== Report 4: Revenue per country in EGP =====
-- Total amount paid for parking sessions in each country, in its own currency and converted to Egyptian pounds with the exchange rate of the
-- month of each payment. Head office reports in one currency.
-- SQL features: JOIN of 10 tables, LEFT JOIN on exchange rates, scalar subquery, SUM, GROUP BY
SELECT co.country_name, cu.currency_code,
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
ORDER BY revenue_egp DESC;

-- ===== Report 5: Revenue by vehicle type and space type (Egypt, EGP) =====
-- How much parking sessions in Egyptian lots earn for each combination of vehicle type and space type, in EGP before tax. It helps to decide
-- the vehicle and space multipliers.
-- SQL features: JOIN of 13 tables, SUM, COUNT, GROUP BY, WHERE
SELECT vt.type_name AS vehicle_type, st.type_name AS space_type, COUNT(*) AS payments,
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
ORDER BY vt.type_name, st.type_name;

-- ===== Report 6: Busiest lot(s) =====
-- The lot, or the lots in a tie, with the most parking sessions. Relational algebra has no ORDER BY or top-N, so the highest count is found
-- with MAX.
-- SQL features: WITH step, GROUP BY, COUNT, MAX in a subquery, JOIN
WITH sessions_per_lot AS (
  SELECT lv.parking_lot_id, COUNT(*) AS sessions
  FROM parking_session s
  JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
  JOIN parking_zone  z  ON z.parking_zone_id   = sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
  GROUP BY lv.parking_lot_id)
SELECT l.lot_name, x.sessions
FROM sessions_per_lot x
JOIN parking_lot l ON l.parking_lot_id = x.parking_lot_id
WHERE x.sessions = (SELECT MAX(sessions) FROM sessions_per_lot);

-- ===== Report 7: Sessions longer than twice their lot's average =====
-- Closed sessions that lasted more than twice the average closed session of the same lot. They point to unusual stays, for example a lost
-- ticket or an overstay.
-- SQL features: WITH step, nested (correlated) subquery, AVG, JOIN
WITH ses AS (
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
ORDER BY x.minutes DESC;

-- ===== Report 8: Customers with a permit and a reservation =====
-- Customers who have ever held a monthly permit (expired or cancelled ones count too) and have ever made a reservation (cancelled ones count
-- too). They are good targets for a combined offer.
-- SQL features: INTERSECT, IN
SELECT c.customer_id, c.first_name, c.last_name, c.email
FROM customer c
WHERE c.customer_id IN (
        SELECT customer_id FROM monthly_permit WHERE customer_id IS NOT NULL
        INTERSECT
        SELECT customer_id FROM reservation)
ORDER BY c.last_name, c.first_name;

-- ===== Report 9: Vehicles registered but never parked =====
-- Vehicles in the register that never had a parking session. The owners can be contacted, or the records can be cleaned up.
-- SQL features: MINUS, IN, JOIN of 4 tables
SELECT v.vehicle_id, v.plate_number, co.iso_code,
       vt.type_name AS vehicle_type, vm.make, vm.model_name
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
-- Vehicles that parked in every lot of the country EG. A 'for all' question, which is relational division. It could be used for a loyalty
-- offer in Egypt.
-- SQL features: Relational division (NOT EXISTS ... NOT EXISTS), JOIN of 4 tables
SELECT v.vehicle_id, v.plate_number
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
ORDER BY v.plate_number;

-- ===== Report 10: Contact list of customers and employees =====
-- One list of everyone the company may need to contact: customers with a valid-looking e-mail (and a phone number if they have one) and
-- employees. Each row has a name, a kind, an e-mail and a phone.
-- SQL features: UNION, LIKE, LEFT JOIN
SELECT c.first_name || ' ' || c.last_name AS full_name, 'Customer' AS kind,
       c.email, cp.phone_number AS phone
FROM customer c
LEFT JOIN customer_phone cp ON cp.customer_id = c.customer_id
WHERE c.email LIKE '%_@_%._%'
UNION
SELECT e.first_name || ' ' || e.last_name, e.job_role, e.email, e.phone
FROM employee e
ORDER BY 1;

-- ===== Report 11: Reservation no-show rate =====
-- For each lot: how many reservations were made, cancelled, used and missed (no-show), and the no-show rate among the reservations that were
-- not cancelled and have already ended. Lots without reservations still appear.
-- SQL features: LEFT (outer) JOIN, CASE, GROUP BY, SUM, COUNT, inline view
SELECT t.lot_name, t.reservations, t.cancelled, t.used, t.no_show,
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
ORDER BY t.lot_name;

-- ===== Report 12: Permits expiring in 30 days =====
-- Active or suspended monthly permits that end within the next 30 days, with the holder (a customer or a company), the lot and the plan. The
-- office uses it to offer renewals.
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
-- Violations with no payment recorded yet, with the vehicle, the lot and the number of days since they were issued. The enforcement officer
-- uses it to follow up on fines.
-- SQL features: NOT EXISTS, JOIN of 4 tables
SELECT v.violation_id, vt.type_name AS violation, ve.plate_number, l.lot_name,
       v.issued_at, v.fine_amount,
       TRUNC(SYSDATE) - TRUNC(v.issued_at) AS days_open
FROM violation v
JOIN violation_type vt ON vt.violation_type_id = v.violation_type_id
JOIN vehicle ve        ON ve.vehicle_id        = v.vehicle_id
JOIN parking_lot l     ON l.parking_lot_id     = v.parking_lot_id
WHERE NOT EXISTS (SELECT 1 FROM payment p WHERE p.violation_id = v.violation_id)
ORDER BY v.issued_at;

-- ===== Report 14: Cashier drawer variance =====
-- For each closed cash drawer session whose count is off: the money counted at closing against the expected balance (opening balance + cash
-- payments − cash refunds, SRS business rule BR-18). The finance officer investigates the differences.
-- SQL features: JOINs, two derived tables (subqueries in FROM), inline view, SUM, outer join
SELECT x.cash_drawer_session_id, x.cashier, x.lot_name, x.counted_balance, x.expected,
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
ORDER BY ABS(x.counted_balance - x.expected) DESC, x.cash_drawer_session_id;

-- ===== Report 15: Refunds by lot and payment method =====
-- For each lot and payment method (cash, card, wallet): how many session payments, the amount paid, how many were refunded, the amount
-- refunded and the refund percentage. Each lot has one currency, so EGP and SAR are never added together.
-- SQL features: JOIN of 6 tables, LEFT JOIN to a derived table, GROUP BY, SUM, ratio
SELECT l.lot_name, p.payment_method, COUNT(*) AS payments,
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
ORDER BY l.lot_name, p.payment_method;

-- ===== Report 16: Under-used lots and suggested price cut =====
-- Lots whose average occupancy over the last 30 days (from the sessions that ended in that time) is below 40%, with their current first-hour
-- price and the same price lowered by 10% as a suggestion. No price is changed.
-- SQL features: WITH step, LEFT JOIN, COUNT(DISTINCT), aggregate with arithmetic, JOIN of 4 and 6 tables
WITH lot_use AS (                       -- how busy each lot was in the last 30 days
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
ORDER BY l.lot_name;
