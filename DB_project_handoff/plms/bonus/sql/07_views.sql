-- PLMS 07_views.sql (bonus, FR-65): views for the derived attributes (BR-05), the R23 check, common reports, and secured views.
-- Run as PARKING after 06_audit.sql.

-- ===== R23: parent rows that must have children (should return no rows) =====
CREATE OR REPLACE VIEW v_missing_children AS
SELECT 'PARKING_LOT' AS parent_table, l.parking_lot_id AS parent_id, 'PARKING_LEVEL' AS missing_child FROM parking_lot l WHERE NOT EXISTS (SELECT 1 FROM parking_level x WHERE x.parking_lot_id = l.parking_lot_id)
UNION ALL SELECT 'PARKING_LOT', l.parking_lot_id, 'GATE' FROM parking_lot l WHERE NOT EXISTS (SELECT 1 FROM gate x WHERE x.parking_lot_id = l.parking_lot_id)
UNION ALL SELECT 'PARKING_LOT', l.parking_lot_id, 'OPERATING_HOURS' FROM parking_lot l WHERE NOT EXISTS (SELECT 1 FROM operating_hours x WHERE x.parking_lot_id = l.parking_lot_id)
UNION ALL SELECT 'PARKING_LEVEL', v.parking_level_id, 'PARKING_ZONE' FROM parking_level v WHERE NOT EXISTS (SELECT 1 FROM parking_zone x WHERE x.parking_level_id = v.parking_level_id)
UNION ALL SELECT 'PARKING_ZONE', z.parking_zone_id, 'PARKING_SPACE' FROM parking_zone z WHERE NOT EXISTS (SELECT 1 FROM parking_space x WHERE x.parking_zone_id = z.parking_zone_id)
UNION ALL SELECT 'TARIFF', t.tariff_id, 'TARIFF_RULE' FROM tariff t WHERE NOT EXISTS (SELECT 1 FROM tariff_rule x WHERE x.tariff_id = t.tariff_id)
UNION ALL SELECT 'PAYMENT', p.payment_id, 'PAYMENT_TRANSACTION' FROM payment p WHERE NOT EXISTS (SELECT 1 FROM payment_transaction x WHERE x.payment_id = p.payment_id)
UNION ALL SELECT 'INVOICE', i.invoice_id, 'INVOICE_LINE' FROM invoice i WHERE NOT EXISTS (SELECT 1 FROM invoice_line x WHERE x.invoice_id = i.invoice_id)
UNION ALL SELECT 'MONTHLY_PERMIT', m.monthly_permit_id, 'PERMIT_VEHICLE' FROM monthly_permit m WHERE NOT EXISTS (SELECT 1 FROM permit_vehicle x WHERE x.monthly_permit_id = m.monthly_permit_id)
UNION ALL SELECT 'CUSTOMER', c.customer_id, 'CUSTOMER_PHONE' FROM customer c WHERE NOT EXISTS (SELECT 1 FROM customer_phone x WHERE x.customer_id = c.customer_id);

-- ===== derived attributes (BR-05): computed here, never stored =====
CREATE OR REPLACE VIEW v_session_state AS     -- duration_min, session_state
SELECT s.parking_session_id, s.vehicle_id, s.parking_space_id, s.entry_time, s.exit_time,
       ROUND((CAST(NVL(s.exit_time, fn_now) AS DATE) - CAST(s.entry_time AS DATE)) * 1440) AS duration_min,
       CASE WHEN s.exit_time IS NULL THEN 'OPEN' ELSE 'CLOSED' END AS session_state
FROM parking_session s;

CREATE OR REPLACE VIEW v_reservation_state AS     -- reservation_state (Semantic Query Optimization: UK_PARKING_SESSI_RESERVATION_I guarantees at most 1 session per reservation)
SELECT r.reservation_id, r.customer_id, r.parking_space_id, r.start_time, r.end_time, r.cancelled_at,
       CASE WHEN r.cancelled_at IS NOT NULL THEN 'CANCELLED'
            WHEN s.parking_session_id IS NOT NULL THEN 'USED'
            WHEN r.end_time < fn_now THEN 'NO_SHOW'
            ELSE 'BOOKED' END AS reservation_state
FROM reservation r
LEFT JOIN parking_session s ON s.reservation_id = r.reservation_id;

CREATE OR REPLACE VIEW v_permit_status AS     -- is_expired
SELECT m.monthly_permit_id, m.subscription_plan_id, m.customer_id, m.corporate_account_id, m.start_date, m.end_date, m.permit_status,
       CASE WHEN m.end_date < TRUNC(CAST(fn_now AS DATE)) THEN 'Y' ELSE 'N' END AS is_expired
FROM monthly_permit m;

CREATE OR REPLACE VIEW v_payment_total AS     -- total_amount
SELECT p.payment_id, p.payment_method, p.base_amount, p.discount_value, p.tax_amount,
       p.base_amount - p.discount_value + p.tax_amount AS total_amount, p.created_at
FROM payment p;

CREATE OR REPLACE VIEW v_coupon_uses AS     -- uses_count
SELECT c.coupon_id, c.coupon_code, c.max_uses, c.expiry_date, COUNT(p.payment_id) AS uses_count
FROM coupon c LEFT JOIN payment p ON p.coupon_id = c.coupon_id
GROUP BY c.coupon_id, c.coupon_code, c.max_uses, c.expiry_date;

CREATE OR REPLACE VIEW v_allocation_quota AS     -- quota_used (unnested via LEFT JOIN pre-aggregation)
SELECT a.corporate_allocation_id, a.corporate_account_id, a.parking_lot_id, a.space_quota,
       NVL(q.quota_used, 0) AS quota_used
FROM corporate_allocation a
LEFT JOIN (
  SELECT m.corporate_account_id, pl.parking_lot_id, COUNT(*) AS quota_used
  FROM monthly_permit m
  JOIN subscription_plan pl ON pl.subscription_plan_id = m.subscription_plan_id
  WHERE m.corporate_account_id IS NOT NULL
    AND m.permit_status = 'ACTIVE'
    AND m.end_date >= TRUNC(CAST(fn_now AS DATE))
  GROUP BY m.corporate_account_id, pl.parking_lot_id
) q ON q.corporate_account_id = a.corporate_account_id AND q.parking_lot_id = a.parking_lot_id;

CREATE OR REPLACE VIEW v_waitlist_position AS     -- waitlist_position
SELECT w.waitlist_id, w.subscription_plan_id, w.customer_id, w.requested_at,
       ROW_NUMBER() OVER (PARTITION BY w.subscription_plan_id ORDER BY w.requested_at) AS waitlist_position
FROM waitlist w WHERE w.waitlist_status = 'WAITING';

CREATE OR REPLACE VIEW v_ticket_lost AS     -- is_lost (Semantic Query Optimization: UK_LOST_TICKET_REPOR_TICKET_ID guarantees at most 1 report per ticket)
SELECT t.ticket_id, t.parking_session_id, t.ticket_number, t.ticket_status,
       CASE WHEN r.ticket_id IS NOT NULL THEN 'Y' ELSE 'N' END AS is_lost
FROM ticket t
LEFT JOIN lost_ticket_report r ON r.ticket_id = t.ticket_id;

CREATE OR REPLACE VIEW v_invoice_total AS     -- invoice_total
SELECT i.invoice_id, i.invoice_number, i.customer_id, i.corporate_account_id, i.issue_date, i.due_date,
       NVL(SUM(l.line_amount), 0) AS invoice_total
FROM invoice i LEFT JOIN invoice_line l ON l.invoice_id = i.invoice_id
GROUP BY i.invoice_id, i.invoice_number, i.customer_id, i.corporate_account_id, i.issue_date, i.due_date;

CREATE OR REPLACE VIEW v_capacity AS     -- capacity of zone, level and lot
SELECT l.parking_lot_id, l.lot_name, lv.parking_level_id, lv.level_number, z.parking_zone_id, z.zone_code,
       COUNT(s.parking_space_id) AS zone_capacity,
       SUM(COUNT(s.parking_space_id)) OVER (PARTITION BY lv.parking_level_id) AS level_capacity,
       SUM(COUNT(s.parking_space_id)) OVER (PARTITION BY l.parking_lot_id) AS lot_capacity
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone z   ON z.parking_level_id = lv.parking_level_id
LEFT JOIN parking_space s ON s.parking_zone_id = z.parking_zone_id
GROUP BY l.parking_lot_id, l.lot_name, lv.parking_level_id, lv.level_number, z.parking_zone_id, z.zone_code;

CREATE OR REPLACE VIEW v_device_service AS     -- last_service_date (unnested via LEFT JOIN pre-aggregation)
SELECT d.device_id, d.device_kind, d.serial_number, d.device_status, d.parking_lot_id,
       svc.last_service_date
FROM device d
LEFT JOIN (
  SELECT mt.device_id, MAX(ml.visit_time) AS last_service_date
  FROM maintenance_log ml
  JOIN maintenance_task mt ON mt.maintenance_task_id = ml.maintenance_task_id
  WHERE mt.device_id IS NOT NULL
  GROUP BY mt.device_id
) svc ON svc.device_id = d.device_id;

CREATE OR REPLACE VIEW v_violation_status AS     -- payment_status (Semantic Query Optimization: UK_PAYMENT_VIOLATION_ID guarantees at most 1 payment per violation)
SELECT v.violation_id, v.violation_type_id, v.vehicle_id, v.parking_lot_id, v.issued_at, v.fine_amount,
       CASE WHEN p.violation_id IS NOT NULL THEN 'PAID' ELSE 'UNPAID' END AS payment_status
FROM violation v
LEFT JOIN payment p ON p.violation_id = v.violation_id;

CREATE OR REPLACE VIEW v_drawer_expected AS     -- expected_balance (BR-18; unnested via LEFT JOIN pre-aggregation)
SELECT d.cash_drawer_session_id, d.gate_id, d.cashier_id, d.opened_at, d.closed_at, d.opening_balance, d.counted_balance,
       d.opening_balance + NVL(pay.cash_in, 0) - NVL(ref.cash_out, 0) AS expected_balance
FROM cash_drawer_session d
LEFT JOIN (
  SELECT cash_drawer_session_id, SUM(base_amount - discount_value + tax_amount) AS cash_in
  FROM payment
  WHERE cash_drawer_session_id IS NOT NULL
  GROUP BY cash_drawer_session_id
) pay ON pay.cash_drawer_session_id = d.cash_drawer_session_id
LEFT JOIN (
  SELECT p.cash_drawer_session_id, SUM(r.refund_amount) AS cash_out
  FROM refund r
  JOIN payment p ON p.payment_id = r.payment_id
  WHERE p.cash_drawer_session_id IS NOT NULL
  GROUP BY p.cash_drawer_session_id
) ref ON ref.cash_drawer_session_id = d.cash_drawer_session_id;

CREATE OR REPLACE VIEW v_space_log_previous AS     -- previous status, with LAG
SELECT l.space_occupancy_log_id, l.parking_space_id, l.changed_at, l.new_status,
       LAG(l.new_status) OVER (PARTITION BY l.parking_space_id ORDER BY l.changed_at, l.space_occupancy_log_id) AS previous_status
FROM space_occupancy_log l;

-- ===== report views (FR-65) =====
CREATE OR REPLACE VIEW v_report_occupancy_now AS
SELECT l.lot_name, z.zone_code, s.space_status, COUNT(*) AS spaces
FROM parking_lot l JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone z ON z.parking_level_id = lv.parking_level_id JOIN parking_space s ON s.parking_zone_id = z.parking_zone_id
GROUP BY l.lot_name, z.zone_code, s.space_status;

CREATE OR REPLACE VIEW v_report_revenue_monthly AS     -- session, reservation, permit and fine payments in one pass (exclusive arc: a payment belongs to exactly one of them)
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
  GROUP BY COALESCE(los.parking_lot_id, pl.parking_lot_id, v.parking_lot_id), TO_CHAR(p.created_at, 'YYYY-MM'))
SELECT l.lot_name, cu.currency_code, ml.month, ml.payments, ml.revenue
FROM monthly_lot ml
JOIN parking_lot l ON l.parking_lot_id = ml.parking_lot_id
JOIN district d    ON d.district_id    = l.district_id
JOIN city ci       ON ci.city_id       = d.city_id
JOIN country co    ON co.country_id    = ci.country_id
JOIN currency cu   ON cu.currency_id   = co.currency_id;

CREATE OR REPLACE VIEW v_report_refunds AS
SELECT p.payment_method, COUNT(*) AS payments, SUM(p.base_amount - p.discount_value + p.tax_amount) AS paid,
       NVL(SUM(rf.refunded), 0) AS refunded
FROM payment p LEFT JOIN (SELECT payment_id, SUM(refund_amount) AS refunded FROM refund GROUP BY payment_id) rf ON rf.payment_id = p.payment_id
GROUP BY p.payment_method;

CREATE OR REPLACE VIEW v_report_unpaid_violations AS
SELECT v.violation_id, vt.type_name AS violation, ve.plate_number, l.lot_name, v.issued_at, v.fine_amount
FROM violation v JOIN violation_type vt ON vt.violation_type_id = v.violation_type_id JOIN vehicle ve ON ve.vehicle_id = v.vehicle_id
JOIN parking_lot l ON l.parking_lot_id = v.parking_lot_id
WHERE NOT EXISTS (SELECT 1 FROM payment p WHERE p.violation_id = v.violation_id);

-- ===== directory views without the national ID =====
CREATE OR REPLACE VIEW v_employee_directory AS
SELECT e.employee_id, e.first_name, e.last_name, e.job_role, e.phone, e.email, l.lot_name
FROM employee e LEFT JOIN parking_lot l ON l.parking_lot_id = e.parking_lot_id;

CREATE OR REPLACE VIEW v_customer_contact AS
SELECT c.customer_id, c.first_name, c.last_name, c.email FROM customer c;

-- ===== secured views: a lot manager sees only the own lot; a customer sees only own rows =====
-- The person is identified by EXEC pkg_plms.login('<username>', '<password>') (06_audit.sql): only that package can set the secure context PLMS_CTX, so the identity cannot be forged.
CREATE OR REPLACE VIEW v_mgr_sessions AS
SELECT l.parking_lot_id, l.lot_name, ps.parking_session_id, ps.vehicle_id, ps.parking_space_id, ps.entry_time, ps.exit_time
FROM parking_session ps JOIN parking_space s ON s.parking_space_id = ps.parking_space_id JOIN parking_zone z ON z.parking_zone_id = s.parking_zone_id
JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id JOIN parking_lot l ON l.parking_lot_id = lv.parking_lot_id
WHERE EXISTS (SELECT 1 FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
               WHERE ua.user_account_id = pkg_plms.account_id AND e.job_role = 'MANAGER'
                 AND (e.parking_lot_id IS NULL OR e.parking_lot_id = l.parking_lot_id));

-- capacity and occupancy for managers: the own lot only (all lots for a head-office manager)
CREATE OR REPLACE VIEW v_mgr_capacity AS
SELECT c.* FROM v_capacity c
WHERE EXISTS (SELECT 1 FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
               WHERE ua.user_account_id = pkg_plms.account_id AND e.job_role = 'MANAGER'
                 AND (e.parking_lot_id IS NULL OR e.parking_lot_id = c.parking_lot_id));

CREATE OR REPLACE VIEW v_mgr_occupancy AS
SELECT l.parking_lot_id, l.lot_name, z.zone_code, s.space_status, COUNT(*) AS spaces
FROM parking_lot l JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone z ON z.parking_level_id = lv.parking_level_id JOIN parking_space s ON s.parking_zone_id = z.parking_zone_id
WHERE EXISTS (SELECT 1 FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
               WHERE ua.user_account_id = pkg_plms.account_id AND e.job_role = 'MANAGER'
                 AND (e.parking_lot_id IS NULL OR e.parking_lot_id = l.parking_lot_id))
GROUP BY l.parking_lot_id, l.lot_name, z.zone_code, s.space_status;

CREATE OR REPLACE VIEW v_my_reservations AS
SELECT r.reservation_id, r.parking_space_id, r.start_time, r.end_time, r.quoted_price, r.cancelled_at
FROM reservation r JOIN user_account ua ON ua.customer_id = r.customer_id
WHERE ua.user_account_id = pkg_plms.account_id;

CREATE OR REPLACE VIEW v_my_permits AS
SELECT m.monthly_permit_id, m.subscription_plan_id, m.start_date, m.end_date, m.permit_status
FROM monthly_permit m JOIN user_account ua ON ua.customer_id = m.customer_id
WHERE ua.user_account_id = pkg_plms.account_id;

CREATE OR REPLACE VIEW v_my_sessions AS
SELECT s.parking_session_id, s.vehicle_id, s.parking_space_id, s.entry_time, s.exit_time
FROM parking_session s
WHERE EXISTS (SELECT 1 FROM customer_vehicle cv JOIN user_account ua ON ua.customer_id = cv.customer_id
               WHERE cv.vehicle_id = s.vehicle_id AND ua.user_account_id = pkg_plms.account_id
                 AND CAST(s.entry_time AS DATE) >= cv.start_date AND (cv.end_date IS NULL OR s.entry_time < cv.end_date + 1));   -- only while the customer owned the vehicle

-- ===== the signed-in person's own account: what the GUI reads after pkg_plms.login (no password hash is ever exposed) =====
CREATE OR REPLACE VIEW v_my_account AS
SELECT ua.user_account_id, ua.username, ua.employee_id, ua.customer_id, e.job_role
FROM user_account ua LEFT JOIN employee e ON e.employee_id = ua.employee_id
WHERE ua.user_account_id = pkg_plms.account_id;
