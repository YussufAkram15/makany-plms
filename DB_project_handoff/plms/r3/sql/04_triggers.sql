-- PLMS 04_triggers.sql: the cross-row business rules R01-R27 (SRS section 6, R3 report section 5.2). Hand-written PL/SQL.
-- Run as PARKING after 01-03.  Each error is raised with the code -20000 minus the rule number, e.g. R01 = ORA-20001, R25 = ORA-20025.
-- Rules that read the table they protect use COMPOUND triggers: a row trigger may not query its own table (ORA-04091),
-- so the row is noted in AFTER EACH ROW and checked in AFTER STATEMENT.
-- Rules that span more than one table have one main trigger named in model.json (TRG_xxx) and, where several tables are
-- involved, extra triggers with the same name plus a suffix (TRG_DEVICE_LOT_SENSOR, ...).

-- ===== helper functions =====
CREATE OR REPLACE FUNCTION fn_lot_of_space (p_space NUMBER) RETURN NUMBER IS
  v NUMBER;
BEGIN
  SELECT l.parking_lot_id INTO v
    FROM parking_space s
    JOIN parking_zone z  ON z.parking_zone_id  = s.parking_zone_id
    JOIN parking_level l ON l.parking_level_id = z.parking_level_id
   WHERE s.parking_space_id = p_space;
  RETURN v;
EXCEPTION WHEN NO_DATA_FOUND THEN RETURN NULL;
END;
/

CREATE OR REPLACE FUNCTION fn_country_of_lot (p_lot NUMBER) RETURN NUMBER IS
  v NUMBER;
BEGIN
  SELECT c.country_id INTO v
    FROM parking_lot l
    JOIN district d ON d.district_id = l.district_id
    JOIN city c     ON c.city_id     = d.city_id
   WHERE l.parking_lot_id = p_lot;
  RETURN v;
EXCEPTION WHEN NO_DATA_FOUND THEN RETURN NULL;
END;
/

-- ===== the clock (review D-01, F-02, G-01): ONE rule for "now" =====
-- All stored times are the local wall-clock time of the lot (the sample data and the GUI use Cairo time).  The server and every session may run in another time zone
-- (the scheduler job at +00:00, a client at +02:00), so "now" is never LOCALTIMESTAMP or a session value: it is the server's absolute time converted to the lot's city time zone.
CREATE OR REPLACE FUNCTION fn_now RETURN TIMESTAMP IS
BEGIN RETURN CAST(SYSTIMESTAMP AT TIME ZONE 'Africa/Cairo' AS TIMESTAMP); END;
/
CREATE OR REPLACE FUNCTION fn_lot_now (p_lot NUMBER) RETURN TIMESTAMP IS
  v_tz VARCHAR2(64);
BEGIN
  SELECT ci.timezone_name INTO v_tz FROM parking_lot l JOIN district d ON d.district_id = l.district_id JOIN city ci ON ci.city_id = d.city_id WHERE l.parking_lot_id = p_lot;
  RETURN CAST(SYSTIMESTAMP AT TIME ZONE v_tz AS TIMESTAMP);
EXCEPTION WHEN OTHERS THEN RETURN fn_now;
END;
/
CREATE OR REPLACE FUNCTION fn_session_now (p_session NUMBER) RETURN TIMESTAMP IS
  v_lot NUMBER;
BEGIN
  SELECT fn_lot_of_space(parking_space_id) INTO v_lot FROM parking_session WHERE parking_session_id = p_session;
  RETURN fn_lot_now(v_lot);
EXCEPTION WHEN OTHERS THEN RETURN fn_now;
END;
/

-- Status of a space now (BR-05, section 5.2): OUT_OF_SERVICE or OCCUPIED from the latest occupancy row, or OCCUPIED while a session is open,
-- then an open maintenance task (out of service), then an active block, then a reservation inside its 30-minute grace window that no session has used.
CREATE OR REPLACE FUNCTION fn_space_status (p_space NUMBER) RETURN VARCHAR2 IS
  v_last VARCHAR2(20) := 'AVAILABLE';
  v_now  TIMESTAMP := fn_now;
  n NUMBER;
BEGIN
  BEGIN
    SELECT new_status INTO v_last FROM (
      SELECT new_status FROM space_occupancy_log
       WHERE parking_space_id = p_space ORDER BY changed_at DESC, space_occupancy_log_id DESC)
     WHERE ROWNUM = 1;
  EXCEPTION WHEN NO_DATA_FOUND THEN v_last := 'AVAILABLE';
  END;
  IF v_last = 'OUT_OF_SERVICE' THEN RETURN v_last; END IF;
  SELECT COUNT(*) INTO n FROM parking_session
   WHERE CASE WHEN exit_time IS NULL THEN parking_space_id END = p_space AND ROWNUM = 1;
  IF n > 0 OR v_last = 'OCCUPIED' THEN RETURN 'OCCUPIED'; END IF;
  SELECT COUNT(*) INTO n FROM maintenance_task
   WHERE parking_space_id = p_space AND task_status IN ('OPEN', 'IN_PROGRESS') AND ROWNUM = 1;
  IF n > 0 THEN RETURN 'OUT_OF_SERVICE'; END IF;
  SELECT COUNT(*) INTO n FROM space_block
   WHERE parking_space_id = p_space AND v_now >= start_time AND v_now < end_time AND ROWNUM = 1;
  IF n > 0 THEN RETURN 'BLOCKED'; END IF;
  SELECT COUNT(*) INTO n FROM reservation r
   WHERE r.parking_space_id = p_space AND r.cancelled_at IS NULL
     AND v_now >= r.start_time AND v_now < r.start_time + INTERVAL '30' MINUTE
     AND NOT EXISTS (SELECT 1 FROM parking_session s WHERE s.reservation_id = r.reservation_id)
     AND ROWNUM = 1;
  IF n > 0 THEN RETURN 'RESERVED'; END IF;
  RETURN 'AVAILABLE';
END;
/

CREATE OR REPLACE PROCEDURE proc_refresh_space_status (p_space NUMBER DEFAULT NULL) IS
  v_new VARCHAR2(20);
BEGIN
  FOR r IN (SELECT parking_space_id, space_status FROM parking_space
             WHERE p_space IS NULL OR parking_space_id = p_space) LOOP
    v_new := fn_space_status(r.parking_space_id);
    IF r.space_status <> v_new THEN
      UPDATE parking_space SET space_status = v_new WHERE parking_space_id = r.parking_space_id;
    END IF;
  END LOOP;
END;
/

-- ===== R01 two reservations for one space may not overlap (BR-06, FR-47) =====
CREATE OR REPLACE TRIGGER trg_reservation_overlap
FOR INSERT OR UPDATE OF parking_space_id, start_time, end_time, cancelled_at ON reservation
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    IF :NEW.cancelled_at IS NULL THEN g(g.COUNT + 1) := :NEW.reservation_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; v_sp NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      -- serialize: lock the space row, so a concurrent booking of the same space waits until this one is committed and then sees it (review D-02)
      SELECT parking_space_id INTO v_sp FROM reservation WHERE reservation_id = g(i);
      SELECT parking_space_id INTO v_sp FROM parking_space WHERE parking_space_id = v_sp FOR UPDATE;
      SELECT COUNT(*) INTO n FROM reservation a JOIN reservation b
        ON b.parking_space_id = a.parking_space_id AND b.reservation_id <> a.reservation_id
       AND b.cancelled_at IS NULL AND b.start_time < a.end_time AND b.end_time > a.start_time
       WHERE a.reservation_id = g(i);
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20001, 'R01: another reservation overlaps this space and time.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R02 one tariff per zone at a time (BR-08) =====
CREATE OR REPLACE TRIGGER trg_tariff_overlap
FOR INSERT OR UPDATE OF parking_zone_id, valid_from, valid_to ON tariff
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := :NEW.tariff_id; END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT COUNT(*) INTO n FROM tariff a JOIN tariff b
        ON b.parking_zone_id = a.parking_zone_id AND b.tariff_id <> a.tariff_id
       AND b.valid_from < NVL(a.valid_to, DATE '9999-12-31') AND a.valid_from < NVL(b.valid_to, DATE '9999-12-31')
       WHERE a.tariff_id = g(i);
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20002, 'R02: this zone already has a tariff valid in that period.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R03 a merchant voucher is redeemed only by a session in the merchant's lot (BR-07) =====
CREATE OR REPLACE TRIGGER trg_voucher_lot
BEFORE INSERT OR UPDATE OF merchant_id, parking_session_id ON validation_voucher
FOR EACH ROW
DECLARE v_m NUMBER; v_s NUMBER;
BEGIN
  IF :NEW.parking_session_id IS NOT NULL THEN
    SELECT parking_lot_id INTO v_m FROM merchant WHERE merchant_id = :NEW.merchant_id;
    SELECT fn_lot_of_space(parking_space_id) INTO v_s FROM parking_session WHERE parking_session_id = :NEW.parking_session_id;
    IF v_m <> v_s THEN RAISE_APPLICATION_ERROR(-20003, 'R03: the voucher''s merchant is in a different lot from the session.'); END IF;
  END IF;
END;
/

-- ===== R04 total refunds of a payment may not exceed the amount paid =====
CREATE OR REPLACE TRIGGER trg_refund_total
FOR INSERT OR UPDATE OF payment_id, refund_amount ON refund
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := :NEW.payment_id; END AFTER EACH ROW;
  AFTER STATEMENT IS v_paid NUMBER; v_ref NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      -- the payment row is locked first: two refunds of the same payment queue up, and the second one then sees the first one's committed refund
      SELECT base_amount - discount_value + tax_amount INTO v_paid FROM payment WHERE payment_id = g(i) FOR UPDATE WAIT 10;
      SELECT NVL(SUM(refund_amount), 0) INTO v_ref FROM refund WHERE payment_id = g(i);
      IF v_ref > v_paid THEN RAISE_APPLICATION_ERROR(-20004, 'R04: refunds of this payment would exceed the amount paid.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R05 a replacement credential belongs to the same permit as the one it replaces =====
CREATE OR REPLACE TRIGGER trg_credential_same_permit
FOR INSERT OR UPDATE OF replaces_credential_id, monthly_permit_id ON access_credential
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    IF :NEW.replaces_credential_id IS NOT NULL THEN g(g.COUNT + 1) := :NEW.access_credential_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT COUNT(*) INTO n FROM access_credential c JOIN access_credential r
        ON r.access_credential_id = c.replaces_credential_id
       WHERE c.access_credential_id = g(i) AND r.monthly_permit_id <> c.monthly_permit_id;
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20005, 'R05: the replaced credential belongs to a different permit.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R06 a session under a permit: ACTIVE permit inside its dates, vehicle on it, space in the plan's lot =====
CREATE OR REPLACE TRIGGER trg_session_permit
BEFORE INSERT OR UPDATE OF vehicle_id, monthly_permit_id, parking_space_id, entry_time ON parking_session
FOR EACH ROW
DECLARE n NUMBER; v_plan_lot NUMBER; v_status VARCHAR2(12); v_start DATE; v_end DATE;
BEGIN
  IF :NEW.monthly_permit_id IS NOT NULL THEN
    SELECT sp.parking_lot_id, mp.permit_status, mp.start_date, mp.end_date INTO v_plan_lot, v_status, v_start, v_end
      FROM monthly_permit mp JOIN subscription_plan sp ON sp.subscription_plan_id = mp.subscription_plan_id
     WHERE mp.monthly_permit_id = :NEW.monthly_permit_id;
    IF v_status <> 'ACTIVE' OR TRUNC(:NEW.entry_time) NOT BETWEEN v_start AND v_end THEN
      RAISE_APPLICATION_ERROR(-20006, 'R06: the permit is not ACTIVE or the entry is outside its start and end dates.');
    END IF;
    SELECT COUNT(*) INTO n FROM permit_vehicle pv
     WHERE pv.monthly_permit_id = :NEW.monthly_permit_id AND pv.vehicle_id = :NEW.vehicle_id
       AND pv.added_date <= TRUNC(:NEW.entry_time) AND (pv.removed_date IS NULL OR pv.removed_date >= TRUNC(:NEW.entry_time));
    IF n = 0 THEN RAISE_APPLICATION_ERROR(-20006, 'R06: the vehicle is not on this permit at entry time.'); END IF;
    IF v_plan_lot <> fn_lot_of_space(:NEW.parking_space_id) THEN
      RAISE_APPLICATION_ERROR(-20006, 'R06: the permit''s plan is for a different lot.');
    END IF;
  END IF;
END;
/

-- ===== R07 a session for a reservation: same space and vehicle, entry from 2 h before to 30 min after the start (BR-16 grace), not cancelled, booking paid =====
CREATE OR REPLACE TRIGGER trg_session_reservation
BEFORE INSERT OR UPDATE OF vehicle_id, reservation_id, parking_space_id, entry_time ON parking_session
FOR EACH ROW
DECLARE v_space NUMBER; v_veh NUMBER; v_start TIMESTAMP; v_end TIMESTAMP; v_cancel TIMESTAMP; n NUMBER;
BEGIN
  IF :NEW.reservation_id IS NOT NULL THEN
    SELECT parking_space_id, vehicle_id, start_time, end_time, cancelled_at INTO v_space, v_veh, v_start, v_end, v_cancel
      FROM reservation WHERE reservation_id = :NEW.reservation_id;
    IF v_space <> :NEW.parking_space_id OR v_veh <> :NEW.vehicle_id THEN
      RAISE_APPLICATION_ERROR(-20007, 'R07: the session''s space or vehicle differs from the reservation.');
    END IF;
    IF v_cancel IS NOT NULL THEN RAISE_APPLICATION_ERROR(-20007, 'R07: the reservation was cancelled.'); END IF;
    IF :NEW.entry_time < v_start - INTERVAL '2' HOUR OR :NEW.entry_time > v_start + INTERVAL '30' MINUTE THEN
      RAISE_APPLICATION_ERROR(-20007, 'R07: the entry is outside the booked window (from 2 hours before the start to 30 minutes after it, BR-16).');
    END IF;
    SELECT COUNT(*) INTO n FROM payment p JOIN payment_transaction t ON t.payment_id = p.payment_id
     WHERE p.reservation_id = :NEW.reservation_id AND t.txn_status = 'APPROVED';
    IF n = 0 THEN RAISE_APPLICATION_ERROR(-20007, 'R07: the reservation has no approved booking payment.'); END IF;
  END IF;
END;
/
-- parent side: a reservation's space, vehicle, time, cancellation and customer cannot change once a session used it
CREATE OR REPLACE TRIGGER trg_reservation_parent
BEFORE UPDATE OF parking_space_id, vehicle_id, start_time, end_time, cancelled_at, customer_id ON reservation FOR EACH ROW
DECLARE n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM parking_session WHERE reservation_id = :OLD.reservation_id;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20007, 'R07: a session already used this reservation; it cannot be changed.'); END IF;
END;
/

-- ===== R08 the session's tariff belongs to its space's zone and is valid at entry time =====
CREATE OR REPLACE TRIGGER trg_session_tariff
BEFORE INSERT OR UPDATE OF tariff_id, parking_space_id, entry_time ON parking_session
FOR EACH ROW
DECLARE v_zone NUMBER; t_zone NUMBER; t_from DATE; t_to DATE; d DATE := CAST(:NEW.entry_time AS DATE);
BEGIN
  SELECT parking_zone_id INTO v_zone FROM parking_space WHERE parking_space_id = :NEW.parking_space_id;
  SELECT parking_zone_id, valid_from, valid_to INTO t_zone, t_from, t_to FROM tariff WHERE tariff_id = :NEW.tariff_id;
  IF t_zone <> v_zone THEN RAISE_APPLICATION_ERROR(-20008, 'R08: the tariff belongs to a different zone from the space.'); END IF;
  IF t_from > d OR (t_to IS NOT NULL AND t_to <= d) THEN
    RAISE_APPLICATION_ERROR(-20008, 'R08: the tariff is not valid at the session''s entry time.');
  END IF;
END;
/
-- parent side: a tariff's zone or validity cannot change so that an existing session would no longer fit
CREATE OR REPLACE TRIGGER trg_tariff_parent
BEFORE UPDATE OF parking_zone_id, valid_from, valid_to ON tariff FOR EACH ROW
DECLARE n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM parking_session s JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
   WHERE s.tariff_id = :OLD.tariff_id
     AND (sp.parking_zone_id <> :NEW.parking_zone_id OR CAST(s.entry_time AS DATE) < :NEW.valid_from
          OR (:NEW.valid_to IS NOT NULL AND CAST(s.entry_time AS DATE) >= :NEW.valid_to));
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20008, 'R08: existing sessions use this tariff outside the new zone or validity.'); END IF;
END;
/

-- ===== R09 a blacklisted vehicle or customer cannot open a session while the entry is in force (FR-44) =====
CREATE OR REPLACE TRIGGER trg_session_blacklist
BEFORE INSERT OR UPDATE OF vehicle_id, entry_time ON parking_session
FOR EACH ROW
DECLARE n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM blacklist b
   WHERE b.added_at <= :NEW.entry_time AND (b.lifted_at IS NULL OR b.lifted_at > :NEW.entry_time)
     AND (b.vehicle_id = :NEW.vehicle_id
          OR b.customer_id IN (SELECT cv.customer_id FROM customer_vehicle cv
                                WHERE cv.vehicle_id = :NEW.vehicle_id AND cv.start_date <= TRUNC(:NEW.entry_time)
                                  AND (cv.end_date IS NULL OR cv.end_date >= TRUNC(:NEW.entry_time))));
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20009, 'R09: this vehicle or its customer is blacklisted.'); END IF;
END;
/

-- ===== R10 active corporate permits in a lot may not exceed the allocation's quota (BR-12) =====
CREATE OR REPLACE TRIGGER trg_allocation_quota
FOR INSERT OR UPDATE OF corporate_account_id, subscription_plan_id, permit_status, end_date ON monthly_permit
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    IF :NEW.corporate_account_id IS NOT NULL AND :NEW.permit_status = 'ACTIVE' AND :NEW.end_date >= TRUNC(CAST(fn_now AS DATE)) THEN
      g(g.COUNT + 1) := :NEW.monthly_permit_id;
    END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS v_acc NUMBER; v_lot NUMBER; v_start DATE; v_quota NUMBER; v_over CHAR(1); v_n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT mp.corporate_account_id, sp.parking_lot_id, mp.start_date INTO v_acc, v_lot, v_start
        FROM monthly_permit mp JOIN subscription_plan sp ON sp.subscription_plan_id = mp.subscription_plan_id
       WHERE mp.monthly_permit_id = g(i);
      BEGIN
        SELECT space_quota, overflow_allowed INTO v_quota, v_over FROM (
          SELECT space_quota, overflow_allowed FROM corporate_allocation
           WHERE corporate_account_id = v_acc AND parking_lot_id = v_lot AND start_date <= v_start
             AND (end_date IS NULL OR end_date >= v_start) ORDER BY start_date DESC)
         WHERE ROWNUM = 1;
      EXCEPTION WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(-20010, 'R10: the company has no allocation in this lot for the permit''s start date.');
      END;
      SELECT COUNT(*) INTO v_n FROM monthly_permit mp JOIN subscription_plan sp ON sp.subscription_plan_id = mp.subscription_plan_id
       WHERE mp.corporate_account_id = v_acc AND sp.parking_lot_id = v_lot
         AND mp.permit_status = 'ACTIVE' AND mp.end_date >= TRUNC(CAST(fn_now AS DATE));
      IF v_n > v_quota AND v_over = 'N' THEN
        RAISE_APPLICATION_ERROR(-20010, 'R10: the company''s space quota in this lot is used up.');
      END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R11 allocations of one account in one lot may not overlap =====
CREATE OR REPLACE TRIGGER trg_allocation_overlap
FOR INSERT OR UPDATE OF corporate_account_id, parking_lot_id, start_date, end_date ON corporate_allocation
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := :NEW.corporate_allocation_id; END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT COUNT(*) INTO n FROM corporate_allocation a JOIN corporate_allocation b
        ON b.corporate_account_id = a.corporate_account_id AND b.parking_lot_id = a.parking_lot_id
       AND b.corporate_allocation_id <> a.corporate_allocation_id
       AND b.start_date < NVL(a.end_date, DATE '9999-12-31') AND a.start_date < NVL(b.end_date, DATE '9999-12-31')
       WHERE a.corporate_allocation_id = g(i);
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20011, 'R11: this company already has an allocation in this lot for that period.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R12 active permits of a plan may not exceed max_permits (then the customer joins the waitlist) =====
CREATE OR REPLACE TRIGGER trg_plan_capacity
FOR INSERT OR UPDATE OF subscription_plan_id, permit_status, end_date ON monthly_permit
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    IF :NEW.permit_status = 'ACTIVE' AND :NEW.end_date >= TRUNC(CAST(fn_now AS DATE)) THEN g(g.COUNT + 1) := :NEW.subscription_plan_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS v_max NUMBER; v_n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT max_permits INTO v_max FROM subscription_plan WHERE subscription_plan_id = g(i);
      SELECT COUNT(*) INTO v_n FROM monthly_permit
       WHERE subscription_plan_id = g(i) AND permit_status = 'ACTIVE' AND end_date >= TRUNC(CAST(fn_now AS DATE));
      IF v_n > v_max THEN RAISE_APPLICATION_ERROR(-20012, 'R12: the plan is full; add the customer to the waitlist.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R13 a permit covers at most max_vehicles (at most 3) current vehicles; a vehicle is on one current permit =====
-- (the minimum of one vehicle is the total participation of R23, checked by V_MISSING_CHILDREN; swapping a vehicle = set removed_date on the old row, then add the new one)
CREATE OR REPLACE TRIGGER trg_permit_vehicle_max
FOR INSERT OR UPDATE OF monthly_permit_id, vehicle_id, removed_date ON permit_vehicle
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g_p t_n; g_v t_n;
  AFTER EACH ROW IS BEGIN
    IF :NEW.removed_date IS NULL THEN g_p(g_p.COUNT + 1) := :NEW.monthly_permit_id; g_v(g_v.COUNT + 1) := :NEW.vehicle_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS v_max NUMBER; v_n NUMBER; BEGIN
    FOR i IN 1 .. g_p.COUNT LOOP
      SELECT LEAST(sp.max_vehicles, 3) INTO v_max
        FROM monthly_permit mp JOIN subscription_plan sp ON sp.subscription_plan_id = mp.subscription_plan_id
       WHERE mp.monthly_permit_id = g_p(i);
      SELECT COUNT(*) INTO v_n FROM permit_vehicle WHERE monthly_permit_id = g_p(i) AND removed_date IS NULL;
      IF v_n > v_max THEN RAISE_APPLICATION_ERROR(-20013, 'R13: the permit would cover more vehicles than its plan allows.'); END IF;
      SELECT COUNT(*) INTO v_n FROM permit_vehicle pv JOIN monthly_permit mp ON mp.monthly_permit_id = pv.monthly_permit_id
       WHERE pv.vehicle_id = g_v(i) AND pv.removed_date IS NULL AND mp.permit_status = 'ACTIVE'
         AND EXISTS (SELECT 1 FROM monthly_permit me WHERE me.monthly_permit_id = g_p(i)      -- only permits whose period overlaps this one (a renewal may follow the old permit)
                       AND mp.start_date <= NVL(me.end_date, DATE '9999-12-31') AND NVL(mp.end_date, DATE '9999-12-31') >= me.start_date);
      IF v_n > 1 THEN RAISE_APPLICATION_ERROR(-20013, 'R13: the vehicle is already on another current permit.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R14 a coupon is used at most max_uses times, not after expiry_date, and its discount is valid on the payment date =====
CREATE OR REPLACE TRIGGER trg_coupon_uses
FOR INSERT OR UPDATE OF coupon_id, discount_id ON payment
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    IF :NEW.coupon_id IS NOT NULL OR :NEW.discount_id IS NOT NULL THEN g(g.COUNT + 1) := :NEW.payment_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS v_c NUMBER; v_d NUMBER; v_max NUMBER; v_exp DATE; v_at TIMESTAMP; v_n NUMBER; v_from DATE; v_to DATE; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT coupon_id, discount_id, created_at INTO v_c, v_d, v_at FROM payment WHERE payment_id = g(i);
      IF v_c IS NOT NULL THEN
        SELECT max_uses, expiry_date, discount_id INTO v_max, v_exp, v_d FROM coupon WHERE coupon_id = v_c FOR UPDATE;
        SELECT COUNT(*) INTO v_n FROM payment p WHERE p.coupon_id = v_c
           AND (NOT EXISTS (SELECT 1 FROM payment_transaction t WHERE t.payment_id = p.payment_id)
                OR EXISTS (SELECT 1 FROM payment_transaction t WHERE t.payment_id = p.payment_id AND t.txn_status = 'APPROVED'));
        IF v_n > v_max THEN RAISE_APPLICATION_ERROR(-20014, 'R14: the coupon has been used the maximum number of times.'); END IF;
        IF TRUNC(CAST(v_at AS DATE)) > v_exp THEN RAISE_APPLICATION_ERROR(-20014, 'R14: the coupon has expired.'); END IF;
      END IF;
      SELECT valid_from, valid_to INTO v_from, v_to FROM discount WHERE discount_id = v_d;
      IF TRUNC(CAST(v_at AS DATE)) < v_from OR (v_to IS NOT NULL AND TRUNC(CAST(v_at AS DATE)) >= v_to) THEN
        RAISE_APPLICATION_ERROR(-20014, 'R14: the discount is not valid on the payment date.');
      END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R15 device lot: a sensor's or EV charger's space, or a camera's gate, is in DEVICE.parking_lot_id =====
CREATE OR REPLACE TRIGGER trg_device_lot_sensor
BEFORE INSERT OR UPDATE OF device_id, parking_space_id ON sensor FOR EACH ROW
DECLARE v NUMBER;
BEGIN
  SELECT parking_lot_id INTO v FROM device WHERE device_id = :NEW.device_id;
  IF v <> fn_lot_of_space(:NEW.parking_space_id) THEN RAISE_APPLICATION_ERROR(-20015, 'R15: the sensor''s space is in a different lot from the device.'); END IF;
END;
/
CREATE OR REPLACE TRIGGER trg_device_lot_charger
BEFORE INSERT OR UPDATE OF device_id, parking_space_id ON ev_charger FOR EACH ROW
DECLARE v NUMBER;
BEGIN
  SELECT parking_lot_id INTO v FROM device WHERE device_id = :NEW.device_id;
  IF v <> fn_lot_of_space(:NEW.parking_space_id) THEN RAISE_APPLICATION_ERROR(-20015, 'R15: the charger''s space is in a different lot from the device.'); END IF;
END;
/
CREATE OR REPLACE TRIGGER trg_device_lot_camera
BEFORE INSERT OR UPDATE OF device_id, gate_id ON camera FOR EACH ROW
DECLARE v NUMBER; g NUMBER;
BEGIN
  IF :NEW.gate_id IS NOT NULL THEN
    SELECT parking_lot_id INTO v FROM device WHERE device_id = :NEW.device_id;
    SELECT parking_lot_id INTO g FROM gate WHERE gate_id = :NEW.gate_id;
    IF v <> g THEN RAISE_APPLICATION_ERROR(-20015, 'R15: the camera''s gate is in a different lot from the device.'); END IF;
  END IF;
END;
/
CREATE OR REPLACE TRIGGER trg_device_lot
BEFORE UPDATE OF parking_lot_id ON device FOR EACH ROW
DECLARE n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM (
    SELECT 1 FROM sensor s WHERE s.device_id = :NEW.device_id AND fn_lot_of_space(s.parking_space_id) <> :NEW.parking_lot_id
    UNION ALL SELECT 1 FROM ev_charger e WHERE e.device_id = :NEW.device_id AND fn_lot_of_space(e.parking_space_id) <> :NEW.parking_lot_id
    UNION ALL SELECT 1 FROM camera c JOIN gate g ON g.gate_id = c.gate_id WHERE c.device_id = :NEW.device_id AND g.parking_lot_id <> :NEW.parking_lot_id);
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20015, 'R15: the device''s space or gate is in a different lot.'); END IF;
END;
/

-- ===== R16 disjoint specialization: a subclass row matches DEVICE.device_kind =====
CREATE OR REPLACE TRIGGER trg_device_subtype_camera
BEFORE INSERT OR UPDATE OF device_id ON camera FOR EACH ROW
DECLARE v VARCHAR2(12);
BEGIN SELECT device_kind INTO v FROM device WHERE device_id = :NEW.device_id;
  IF v <> 'CAMERA' THEN RAISE_APPLICATION_ERROR(-20016, 'R16: this device is not a CAMERA.'); END IF; END;
/
CREATE OR REPLACE TRIGGER trg_device_subtype_kiosk
BEFORE INSERT OR UPDATE OF device_id ON payment_kiosk FOR EACH ROW
DECLARE v VARCHAR2(12);
BEGIN SELECT device_kind INTO v FROM device WHERE device_id = :NEW.device_id;
  IF v <> 'KIOSK' THEN RAISE_APPLICATION_ERROR(-20016, 'R16: this device is not a KIOSK.'); END IF; END;
/
CREATE OR REPLACE TRIGGER trg_device_subtype_charger
BEFORE INSERT OR UPDATE OF device_id ON ev_charger FOR EACH ROW
DECLARE v VARCHAR2(12);
BEGIN SELECT device_kind INTO v FROM device WHERE device_id = :NEW.device_id;
  IF v <> 'EV_CHARGER' THEN RAISE_APPLICATION_ERROR(-20016, 'R16: this device is not an EV_CHARGER.'); END IF; END;
/
CREATE OR REPLACE TRIGGER trg_device_subtype_sensor
BEFORE INSERT OR UPDATE OF device_id ON sensor FOR EACH ROW
DECLARE v VARCHAR2(12);
BEGIN SELECT device_kind INTO v FROM device WHERE device_id = :NEW.device_id;
  IF v <> 'SENSOR' THEN RAISE_APPLICATION_ERROR(-20016, 'R16: this device is not a SENSOR.'); END IF; END;
/
CREATE OR REPLACE TRIGGER trg_device_subtype
BEFORE UPDATE OF device_kind ON device FOR EACH ROW
DECLARE n NUMBER;
BEGIN
  SELECT (SELECT COUNT(*) FROM camera WHERE device_id = :NEW.device_id AND :NEW.device_kind <> 'CAMERA')
       + (SELECT COUNT(*) FROM payment_kiosk WHERE device_id = :NEW.device_id AND :NEW.device_kind <> 'KIOSK')
       + (SELECT COUNT(*) FROM ev_charger WHERE device_id = :NEW.device_id AND :NEW.device_kind <> 'EV_CHARGER')
       + (SELECT COUNT(*) FROM sensor WHERE device_id = :NEW.device_id AND :NEW.device_kind <> 'SENSOR')
    INTO n FROM dual;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20016, 'R16: the device already has a subclass row of another kind.'); END IF;
END;
/

-- ===== R17 an occupancy row written by a sensor records that sensor's current space =====
CREATE OR REPLACE TRIGGER trg_occupancy_sensor
BEFORE INSERT OR UPDATE OF device_id, parking_space_id ON space_occupancy_log FOR EACH ROW
DECLARE v NUMBER;
BEGIN
  IF :NEW.device_id IS NOT NULL THEN
    BEGIN
      SELECT parking_space_id INTO v FROM sensor WHERE device_id = :NEW.device_id;
    EXCEPTION WHEN NO_DATA_FOUND THEN RAISE_APPLICATION_ERROR(-20017, 'R17: the device is not a sensor.');
    END;
    IF v <> :NEW.parking_space_id THEN RAISE_APPLICATION_ERROR(-20017, 'R17: the row''s space is not the sensor''s space.'); END IF;
  END IF;
END;
/

-- ===== R18 a charging session uses the charger of the parking session's space =====
CREATE OR REPLACE TRIGGER trg_charging_space
BEFORE INSERT OR UPDATE OF parking_session_id, device_id ON charging_session FOR EACH ROW
DECLARE v_s NUMBER; v_c NUMBER;
BEGIN
  SELECT parking_space_id INTO v_s FROM parking_session WHERE parking_session_id = :NEW.parking_session_id;
  SELECT parking_space_id INTO v_c FROM ev_charger WHERE device_id = :NEW.device_id;
  IF v_s <> v_c THEN RAISE_APPLICATION_ERROR(-20018, 'R18: the charger is not in the parking session''s space.'); END IF;
END;
/

-- ===== R19 cached PARKING_SPACE.space_status follows occupancy rows, blocks and reservations =====
CREATE OR REPLACE TRIGGER trg_space_status
FOR INSERT OR UPDATE OR DELETE ON space_occupancy_log
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := NVL(:NEW.parking_space_id, :OLD.parking_space_id); END AFTER EACH ROW;
  AFTER STATEMENT IS BEGIN FOR i IN 1 .. g.COUNT LOOP proc_refresh_space_status(g(i)); END LOOP; END AFTER STATEMENT;
END;
/
CREATE OR REPLACE TRIGGER trg_space_status_block
FOR INSERT OR UPDATE OR DELETE ON space_block
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := NVL(:NEW.parking_space_id, :OLD.parking_space_id); END AFTER EACH ROW;
  AFTER STATEMENT IS BEGIN FOR i IN 1 .. g.COUNT LOOP proc_refresh_space_status(g(i)); END LOOP; END AFTER STATEMENT;
END;
/
CREATE OR REPLACE TRIGGER trg_space_status_res
FOR INSERT OR UPDATE OR DELETE ON reservation
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    g(g.COUNT + 1) := NVL(:NEW.parking_space_id, :OLD.parking_space_id);
    IF UPDATING AND :OLD.parking_space_id <> :NEW.parking_space_id THEN g(g.COUNT + 1) := :OLD.parking_space_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS BEGIN FOR i IN 1 .. g.COUNT LOOP proc_refresh_space_status(g(i)); END LOOP; END AFTER STATEMENT;
END;
/
-- time passes without any row changing (a block ends, the 30-minute grace period runs out): a job refreshes every minute
BEGIN
  BEGIN DBMS_SCHEDULER.DROP_JOB('JOB_REFRESH_SPACE_STATUS', TRUE); EXCEPTION WHEN OTHERS THEN NULL; END;
  DBMS_SCHEDULER.CREATE_JOB(job_name => 'JOB_REFRESH_SPACE_STATUS', job_type => 'STORED_PROCEDURE',
    job_action => 'PROC_REFRESH_SPACE_STATUS', repeat_interval => 'FREQ=MINUTELY;INTERVAL=1', enabled => TRUE);
END;
/

CREATE OR REPLACE TRIGGER trg_space_status_ses
FOR INSERT OR UPDATE OF parking_space_id, exit_time OR DELETE ON parking_session
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n; closed t_n;
  AFTER EACH ROW IS BEGIN
    g(g.COUNT + 1) := NVL(:NEW.parking_space_id, :OLD.parking_space_id);
    IF UPDATING AND :OLD.parking_space_id <> :NEW.parking_space_id THEN g(g.COUNT + 1) := :OLD.parking_space_id; END IF;
    IF UPDATING AND :OLD.exit_time IS NULL AND :NEW.exit_time IS NOT NULL THEN closed(closed.COUNT + 1) := :NEW.parking_space_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; v_last VARCHAR2(20); BEGIN
    -- a session that has just ended frees its space: if no other session is open there and the log still says OCCUPIED, the log gets an AVAILABLE row (the sensor would report it)
    FOR i IN 1 .. closed.COUNT LOOP
      SELECT COUNT(*) INTO n FROM parking_session WHERE parking_space_id = closed(i) AND exit_time IS NULL;
      BEGIN
        SELECT new_status INTO v_last FROM (SELECT new_status FROM space_occupancy_log WHERE parking_space_id = closed(i)
                                             ORDER BY changed_at DESC, space_occupancy_log_id DESC) WHERE ROWNUM = 1;
      EXCEPTION WHEN NO_DATA_FOUND THEN v_last := 'AVAILABLE';
      END;
      IF n = 0 AND v_last = 'OCCUPIED' THEN
        INSERT INTO space_occupancy_log (parking_space_id, changed_at, new_status) VALUES (closed(i), fn_now, 'AVAILABLE');
      END IF;
    END LOOP;
    FOR i IN 1 .. g.COUNT LOOP proc_refresh_space_status(g(i)); END LOOP;
  END AFTER STATEMENT;
END;
/

CREATE OR REPLACE TRIGGER trg_space_status_maint
FOR INSERT OR UPDATE OR DELETE ON maintenance_task
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    IF NVL(:NEW.parking_space_id, :OLD.parking_space_id) IS NOT NULL THEN g(g.COUNT + 1) := NVL(:NEW.parking_space_id, :OLD.parking_space_id); END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS BEGIN FOR i IN 1 .. g.COUNT LOOP proc_refresh_space_status(g(i)); END LOOP; END AFTER STATEMENT;
END;
/
-- a block may not cover a space while a (not cancelled) reservation holds it
CREATE OR REPLACE TRIGGER trg_space_block_res
FOR INSERT OR UPDATE OF parking_space_id, start_time, end_time ON space_block
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := :NEW.space_block_id; END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT COUNT(*) INTO n FROM space_block b JOIN reservation r ON r.parking_space_id = b.parking_space_id
       WHERE b.space_block_id = g(i) AND r.cancelled_at IS NULL AND r.start_time < b.end_time AND r.end_time > b.start_time;
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20019, 'R19: a reservation holds this space during the block.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R20 a TAX row cannot be changed once a payment refers to it (its validity end may still be set) =====
CREATE OR REPLACE TRIGGER trg_tax_freeze
BEFORE UPDATE OF country_id, tax_name, tax_rate, valid_from ON tax FOR EACH ROW
DECLARE n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM payment WHERE tax_id = :OLD.tax_id;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20020, 'R20: a payment already uses this tax row; add a new tax row instead.'); END IF;
END;
/

-- ===== R21 a payment's tax, kiosk and cash drawer belong to the country and lot of the item it pays =====
CREATE OR REPLACE TRIGGER trg_payment_place
BEFORE INSERT OR UPDATE OF parking_session_id, reservation_id, monthly_permit_id, violation_id, tax_id, device_id, cash_drawer_session_id, payment_method, created_at ON payment
FOR EACH ROW
DECLARE v_lot NUMBER; v NUMBER; v_tf DATE; v_tt DATE;
BEGIN
  IF :NEW.cash_drawer_session_id IS NOT NULL AND :NEW.payment_method <> 'CASH' THEN
    RAISE_APPLICATION_ERROR(-20021, 'R21: a payment taken at a cash drawer must be in cash.');
  END IF;
  IF :NEW.parking_session_id IS NOT NULL THEN
    SELECT fn_lot_of_space(parking_space_id) INTO v_lot FROM parking_session WHERE parking_session_id = :NEW.parking_session_id;
  ELSIF :NEW.reservation_id IS NOT NULL THEN
    SELECT fn_lot_of_space(parking_space_id) INTO v_lot FROM reservation WHERE reservation_id = :NEW.reservation_id;
  ELSIF :NEW.monthly_permit_id IS NOT NULL THEN
    SELECT sp.parking_lot_id INTO v_lot FROM monthly_permit mp JOIN subscription_plan sp ON sp.subscription_plan_id = mp.subscription_plan_id
     WHERE mp.monthly_permit_id = :NEW.monthly_permit_id;
  ELSIF :NEW.violation_id IS NOT NULL THEN
    SELECT parking_lot_id INTO v_lot FROM violation WHERE violation_id = :NEW.violation_id;
  ELSE
    RETURN;                                      -- paying nothing: the exclusive-arc CHECK refuses the row
  END IF;
  IF :NEW.tax_id IS NOT NULL THEN
    SELECT country_id, valid_from, valid_to INTO v, v_tf, v_tt FROM tax WHERE tax_id = :NEW.tax_id;
    IF v <> fn_country_of_lot(v_lot) THEN RAISE_APPLICATION_ERROR(-20021, 'R21: the tax belongs to a different country from the item''s lot.'); END IF;
    IF TRUNC(CAST(:NEW.created_at AS DATE)) < v_tf OR (v_tt IS NOT NULL AND TRUNC(CAST(:NEW.created_at AS DATE)) >= v_tt) THEN
      RAISE_APPLICATION_ERROR(-20021, 'R21: the tax row is not valid on the payment date.');
    END IF;
  END IF;
  IF :NEW.device_id IS NOT NULL THEN
    SELECT parking_lot_id INTO v FROM device WHERE device_id = :NEW.device_id;
    IF v <> v_lot THEN RAISE_APPLICATION_ERROR(-20021, 'R21: the kiosk is in a different lot from the item.'); END IF;
  END IF;
  IF :NEW.cash_drawer_session_id IS NOT NULL THEN
    SELECT g.parking_lot_id INTO v FROM cash_drawer_session c JOIN gate g ON g.gate_id = c.gate_id
     WHERE c.cash_drawer_session_id = :NEW.cash_drawer_session_id;
    IF v <> v_lot THEN RAISE_APPLICATION_ERROR(-20021, 'R21: the cash drawer is in a different lot from the item.'); END IF;
  END IF;
END;
/

-- ===== R22 a gate override, plate read or invoice line refers to a session or item of the same lot or holder =====
CREATE OR REPLACE TRIGGER trg_same_place_checks_gate
BEFORE INSERT OR UPDATE OF gate_id, parking_session_id ON gate_override FOR EACH ROW
DECLARE v_g NUMBER; v_s NUMBER;
BEGIN
  IF :NEW.parking_session_id IS NOT NULL THEN
    SELECT parking_lot_id INTO v_g FROM gate WHERE gate_id = :NEW.gate_id;
    SELECT fn_lot_of_space(parking_space_id) INTO v_s FROM parking_session WHERE parking_session_id = :NEW.parking_session_id;
    IF v_g <> v_s THEN RAISE_APPLICATION_ERROR(-20022, 'R22: the gate and the session are in different lots.'); END IF;
  END IF;
END;
/
CREATE OR REPLACE TRIGGER trg_same_place_checks_plate
BEFORE INSERT OR UPDATE OF device_id, parking_session_id ON plate_recognition_event FOR EACH ROW
DECLARE v_d NUMBER; v_s NUMBER;
BEGIN
  IF :NEW.parking_session_id IS NOT NULL THEN
    SELECT parking_lot_id INTO v_d FROM device WHERE device_id = :NEW.device_id;
    SELECT fn_lot_of_space(parking_space_id) INTO v_s FROM parking_session WHERE parking_session_id = :NEW.parking_session_id;
    IF v_d <> v_s THEN RAISE_APPLICATION_ERROR(-20022, 'R22: the camera and the session are in different lots.'); END IF;
  END IF;
END;
/
CREATE OR REPLACE TRIGGER trg_same_place_checks
BEFORE INSERT OR UPDATE OF invoice_id, parking_session_id, reservation_id, monthly_permit_id, corporate_allocation_id ON invoice_line
FOR EACH ROW
DECLARE v_c NUMBER; v_a NUMBER; v_h_c NUMBER; v_h_a NUMBER; n NUMBER;
BEGIN
  SELECT customer_id, corporate_account_id INTO v_c, v_a FROM invoice WHERE invoice_id = :NEW.invoice_id;
  IF :NEW.reservation_id IS NOT NULL THEN
    SELECT customer_id INTO v_h_c FROM reservation WHERE reservation_id = :NEW.reservation_id;
    IF v_c IS NULL OR v_c <> v_h_c THEN RAISE_APPLICATION_ERROR(-20022, 'R22: the reservation belongs to a different customer from the invoice.'); END IF;
  ELSIF :NEW.monthly_permit_id IS NOT NULL THEN
    SELECT customer_id, corporate_account_id INTO v_h_c, v_h_a FROM monthly_permit WHERE monthly_permit_id = :NEW.monthly_permit_id;
    IF NOT ((v_c IS NOT NULL AND v_c = v_h_c) OR (v_a IS NOT NULL AND v_a = v_h_a)) THEN
      RAISE_APPLICATION_ERROR(-20022, 'R22: the permit belongs to a different holder from the invoice.');
    END IF;
  ELSIF :NEW.corporate_allocation_id IS NOT NULL THEN
    SELECT corporate_account_id INTO v_h_a FROM corporate_allocation WHERE corporate_allocation_id = :NEW.corporate_allocation_id;
    IF v_a IS NULL OR v_a <> v_h_a THEN RAISE_APPLICATION_ERROR(-20022, 'R22: the allocation belongs to a different company from the invoice.'); END IF;
  ELSE
    SELECT COUNT(*) INTO n FROM parking_session s
     WHERE s.parking_session_id = :NEW.parking_session_id
       AND ( (v_c IS NOT NULL AND EXISTS (SELECT 1 FROM customer_vehicle cv WHERE cv.customer_id = v_c AND cv.vehicle_id = s.vehicle_id
                                           AND cv.start_date <= CAST(s.entry_time AS DATE) AND (cv.end_date IS NULL OR cv.end_date >= CAST(s.entry_time AS DATE))))
          OR (v_a IS NOT NULL AND EXISTS (SELECT 1 FROM monthly_permit mp WHERE mp.monthly_permit_id = s.monthly_permit_id AND mp.corporate_account_id = v_a)));
    IF n = 0 THEN RAISE_APPLICATION_ERROR(-20022, 'R22: the session''s vehicle or permit does not belong to the invoice holder.'); END IF;
  END IF;
END;
/

-- ===== R24 only one of a permit's vehicles may be inside the lot at a time (no overlapping sessions on the same permit) =====
CREATE OR REPLACE TRIGGER trg_permit_one_inside
FOR INSERT OR UPDATE OF monthly_permit_id, entry_time, exit_time ON parking_session
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN
    IF :NEW.monthly_permit_id IS NOT NULL THEN g(g.COUNT + 1) := :NEW.parking_session_id; END IF;
  END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT COUNT(*) INTO n FROM parking_session a JOIN parking_session b
        ON b.monthly_permit_id = a.monthly_permit_id AND b.parking_session_id <> a.parking_session_id
       AND b.entry_time < NVL(a.exit_time, TIMESTAMP '9999-12-31 00:00:00') AND a.entry_time < NVL(b.exit_time, TIMESTAMP '9999-12-31 00:00:00')
       WHERE a.parking_session_id = g(i);
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20024, 'R24: another vehicle on this permit is inside at that time.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R25 a vehicle is in one place at a time, a space holds one vehicle at a time, and a paid reservation holds its space =====
CREATE OR REPLACE TRIGGER trg_session_overlap
FOR INSERT OR UPDATE OF vehicle_id, parking_space_id, entry_time, exit_time ON parking_session
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := :NEW.parking_session_id; END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; v_sp NUMBER; v_veh NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      -- serialize (review D-02): lock the space row, then the vehicle row (always in this order), so concurrent sessions for the same space or vehicle wait for each other
      SELECT parking_space_id, vehicle_id INTO v_sp, v_veh FROM parking_session WHERE parking_session_id = g(i);
      SELECT parking_space_id INTO v_sp FROM parking_space WHERE parking_space_id = v_sp FOR UPDATE;
      SELECT vehicle_id INTO v_veh FROM vehicle WHERE vehicle_id = v_veh FOR UPDATE;
      SELECT COUNT(*) INTO n FROM parking_session a JOIN parking_session b
        ON b.parking_session_id <> a.parking_session_id AND (b.vehicle_id = a.vehicle_id OR b.parking_space_id = a.parking_space_id)
       AND b.entry_time < NVL(a.exit_time, TIMESTAMP '9999-12-31 00:00:00') AND a.entry_time < NVL(b.exit_time, TIMESTAMP '9999-12-31 00:00:00')
       WHERE a.parking_session_id = g(i);
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20025, 'R25: this vehicle or this space already has a session at that time.'); END IF;
      SELECT COUNT(*) INTO n FROM parking_session a JOIN reservation r ON r.parking_space_id = a.parking_space_id AND r.cancelled_at IS NULL
         AND (a.reservation_id IS NULL OR a.reservation_id <> r.reservation_id)
         AND r.start_time < NVL(a.exit_time, fn_now) AND a.entry_time < r.start_time + INTERVAL '30' MINUTE   -- an open session holds the space until now; an unused booking holds it only until 30 minutes after its start (BR-16)
       WHERE a.parking_session_id = g(i)
         AND NOT EXISTS (SELECT 1 FROM parking_session u WHERE u.reservation_id = r.reservation_id)       -- a used booking is covered by the session check above
         AND EXISTS (SELECT 1 FROM payment p JOIN payment_transaction t ON t.payment_id = p.payment_id WHERE p.reservation_id = r.reservation_id AND t.txn_status = 'APPROVED');
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20025, 'R25: a paid reservation holds this space during that time.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== once a session has vouchers, charging, payments, overrides or plate reads, its space cannot change (parent side of R03, R18, R21, R22) =====
CREATE OR REPLACE TRIGGER trg_session_space_frozen
BEFORE UPDATE OF parking_space_id ON parking_session FOR EACH ROW
DECLARE n NUMBER;
BEGIN
  SELECT (SELECT COUNT(*) FROM validation_voucher WHERE parking_session_id = :OLD.parking_session_id)
       + (SELECT COUNT(*) FROM charging_session WHERE parking_session_id = :OLD.parking_session_id)
       + (SELECT COUNT(*) FROM payment WHERE parking_session_id = :OLD.parking_session_id)
       + (SELECT COUNT(*) FROM gate_override WHERE parking_session_id = :OLD.parking_session_id)
       + (SELECT COUNT(*) FROM plate_recognition_event WHERE parking_session_id = :OLD.parking_session_id)
    INTO n FROM dual;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20003, 'R03: the session already has vouchers, charging, payments, overrides or plate reads; its space cannot change.'); END IF;
END;
/

-- ===== R14 companion: a coupon cannot exceed max_uses when a payment's transaction is APPROVED (review D-03) =====
-- A payment can be inserted first and approved later (after a DECLINED attempt); the count of approved uses must be checked then, too.
CREATE OR REPLACE TRIGGER trg_coupon_approval
FOR INSERT OR UPDATE OF txn_status, payment_id ON payment_transaction
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN IF :NEW.txn_status = 'APPROVED' THEN g(g.COUNT + 1) := :NEW.payment_id; END IF; END AFTER EACH ROW;
  AFTER STATEMENT IS v_c NUMBER; v_max NUMBER; v_n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT coupon_id INTO v_c FROM payment WHERE payment_id = g(i);
      IF v_c IS NOT NULL THEN
        SELECT max_uses INTO v_max FROM coupon WHERE coupon_id = v_c FOR UPDATE;
        SELECT COUNT(*) INTO v_n FROM payment p WHERE p.coupon_id = v_c
           AND (NOT EXISTS (SELECT 1 FROM payment_transaction t WHERE t.payment_id = p.payment_id)
                OR EXISTS (SELECT 1 FROM payment_transaction t WHERE t.payment_id = p.payment_id AND t.txn_status = 'APPROVED'));
        IF v_n > v_max THEN RAISE_APPLICATION_ERROR(-20014, 'R14: the coupon has been used the maximum number of times.'); END IF;
      END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R26 the price bands of one tariff may not overlap (BR-01) =====
CREATE OR REPLACE TRIGGER trg_tariff_rule_overlap
FOR INSERT OR UPDATE OF tariff_id, from_minute, to_minute ON tariff_rule
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g_t t_n; g_f t_n; g_e t_n;
  AFTER EACH ROW IS BEGIN g_t(g_t.COUNT + 1) := :NEW.tariff_id; g_f(g_f.COUNT + 1) := :NEW.from_minute; g_e(g_e.COUNT + 1) := :NEW.to_minute; END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; BEGIN
    FOR i IN 1 .. g_t.COUNT LOOP
      SELECT COUNT(*) INTO n FROM tariff_rule WHERE tariff_id = g_t(i) AND from_minute <> g_f(i) AND from_minute < g_e(i) AND to_minute > g_f(i);
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20026, 'R26: this price band overlaps another band of the same tariff.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- ===== R27 peak periods of one tariff on one weekday may not overlap (BR-01, BR-13) =====
CREATE OR REPLACE TRIGGER trg_peak_overlap
FOR INSERT OR UPDATE OF tariff_id, weekday, start_minute, end_minute ON peak_period
COMPOUND TRIGGER
  TYPE t_n IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g t_n;
  AFTER EACH ROW IS BEGIN g(g.COUNT + 1) := :NEW.peak_period_id; END AFTER EACH ROW;
  AFTER STATEMENT IS n NUMBER; BEGIN
    FOR i IN 1 .. g.COUNT LOOP
      SELECT COUNT(*) INTO n FROM peak_period a JOIN peak_period b
        ON b.tariff_id = a.tariff_id AND b.weekday = a.weekday AND b.peak_period_id <> a.peak_period_id
       AND b.start_minute < a.end_minute AND b.end_minute > a.start_minute
       WHERE a.peak_period_id = g(i);
      IF n > 0 THEN RAISE_APPLICATION_ERROR(-20027, 'R27: this peak period overlaps another peak period of the same tariff on that weekday.'); END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/

-- R23 (parents that must have children) cannot be a trigger: a parent is inserted before its first child.
-- It is checked by the view V_MISSING_CHILDREN in 07_views.sql and by the application saving parent and first child in one transaction.
