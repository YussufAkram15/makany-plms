-- PLMS 12_kiosk.sql (bonus): the pay-on-foot kiosk.  Run as PARKING after 11_exit_fee.sql and 08_roles.sql (rebuild.sh does it before 09).
-- A driver at the kiosk types the plate and pays; nobody signs in.  The kiosk connects as DEMO_KIOSK, an Oracle user with NO table privilege at all:
-- it may only call PKG_KIOSK (which runs with the rights of its owner) and read V_KIOSKS (which kiosks exist).
-- PKG_KIOSK does two jobs for a driver: pay for a stay (QUOTE, PAY, by plate) and the QR pass flow (REGISTER_DRIVER, QR_ENTER, QR_QUOTE: register, enter and see the fee by QR code).
-- Every stay, also one that entered by QR, is priced by FN_EXIT_FEE; REGISTER_DRIVER never takes over a plate that is already in VEHICLE.
-- Times are the local time of the lot of the car (FN_SESSION_NOW: the time zone of the lot's city), never the time zone of the caller's session.
-- QUOTE shows the stay and the fee.  PAY recomputes the fee at that moment, refuses if it went up since the quote, records the payment and the approved
-- transaction against the kiosk, and sets the exit time.  A stay that owes nothing (a permit, a reservation used inside its window) just leaves.

CREATE OR REPLACE VIEW v_kiosks AS
SELECT d.device_id AS kiosk_id, l.lot_name, k.accepts_cash, k.accepts_card
FROM device d JOIN payment_kiosk k ON k.device_id = d.device_id JOIN parking_lot l ON l.parking_lot_id = d.parking_lot_id
WHERE d.device_status = 'ACTIVE';

CREATE OR REPLACE PACKAGE pkg_kiosk AS
  PROCEDURE quote (p_plate VARCHAR2, p_lot OUT VARCHAR2, p_entry OUT TIMESTAMP, p_minutes OUT NUMBER, p_currency OUT VARCHAR2,
                   p_fee OUT NUMBER, p_tax_name OUT VARCHAR2, p_tax_rate OUT NUMBER, p_tax OUT NUMBER, p_total OUT NUMBER);
  PROCEDURE pay (p_plate VARCHAR2, p_kiosk NUMBER, p_method VARCHAR2, p_expected_total NUMBER, p_payment OUT NUMBER, p_total OUT NUMBER);
  PROCEDURE register_driver (p_first_name VARCHAR2, p_last_name VARCHAR2, p_email VARCHAR2, p_national_id VARCHAR2, p_phone VARCHAR2,
                             p_plate VARCHAR2, p_color VARCHAR2, p_kiosk NUMBER,
                             p_customer_id OUT NUMBER, p_vehicle_id OUT NUMBER, p_plate_norm OUT VARCHAR2, p_qr_code OUT VARCHAR2);
  PROCEDURE qr_enter (p_qr_code VARCHAR2, p_kiosk NUMBER, p_session_id OUT NUMBER, p_driver_name OUT VARCHAR2,
                      p_plate OUT VARCHAR2, p_lot OUT VARCHAR2, p_zone OUT VARCHAR2, p_space_no OUT VARCHAR2,
                      p_entry OUT TIMESTAMP, p_ticket_no OUT VARCHAR2);
  PROCEDURE qr_quote (p_qr_code VARCHAR2, p_kiosk NUMBER, p_driver_name OUT VARCHAR2, p_plate OUT VARCHAR2,
                      p_lot OUT VARCHAR2, p_space_no OUT VARCHAR2, p_entry OUT TIMESTAMP, p_minutes OUT NUMBER,
                      p_currency OUT VARCHAR2, p_fee OUT NUMBER, p_tax_name OUT VARCHAR2, p_tax_rate OUT NUMBER,
                      p_tax OUT NUMBER, p_total OUT NUMBER);
END pkg_kiosk;
/

CREATE OR REPLACE PACKAGE BODY pkg_kiosk AS
  e_busy EXCEPTION; PRAGMA EXCEPTION_INIT(e_busy, -30006);
  e_blacklisted EXCEPTION; PRAGMA EXCEPTION_INIT(e_blacklisted, -20009);

  -- resolve a Makany QR code ('MAKANY-QR|<customer_id>|<plate>') to the registered customer and vehicle
  PROCEDURE resolve_qr (p_qr_code VARCHAR2, p_customer_id OUT NUMBER, p_vehicle_id OUT NUMBER,
                        p_driver_name OUT VARCHAR2, p_plate OUT VARCHAR2) IS
    v_raw VARCHAR2(400) := TRIM(p_qr_code);
    v_p1  PLS_INTEGER;
    v_p2  PLS_INTEGER;
    v_cid NUMBER;
    v_plt VARCHAR2(40);
  BEGIN
    IF v_raw IS NULL OR UPPER(SUBSTR(v_raw, 1, 10)) <> 'MAKANY-QR|' THEN
      RAISE_APPLICATION_ERROR(-20135, 'Unrecognized QR code. Please scan your Makany parking pass.');
    END IF;
    v_p1 := INSTR(v_raw, '|', 1, 1);
    v_p2 := INSTR(v_raw, '|', 1, 2);
    IF v_p2 = 0 THEN
      RAISE_APPLICATION_ERROR(-20135, 'Invalid Makany QR code format. Gate remains closed.');
    END IF;
    BEGIN
      v_cid := TO_NUMBER(TRIM(SUBSTR(v_raw, v_p1 + 1, v_p2 - v_p1 - 1)));
    EXCEPTION WHEN VALUE_ERROR THEN
      RAISE_APPLICATION_ERROR(-20135, 'Invalid Makany QR code. Gate remains closed.');
    END;
    v_plt := REPLACE(UPPER(TRIM(SUBSTR(v_raw, v_p2 + 1))), ' ', '');
    IF v_plt IS NULL OR LENGTH(v_plt) < 3 OR LENGTH(v_plt) > 15 THEN
      RAISE_APPLICATION_ERROR(-20135, 'Invalid vehicle plate in QR code. Gate remains closed.');
    END IF;
    BEGIN
      SELECT c.customer_id, v.vehicle_id, c.first_name || ' ' || c.last_name, v.plate_number
        INTO p_customer_id, p_vehicle_id, p_driver_name, p_plate
        FROM customer c
        JOIN customer_vehicle cv ON cv.customer_id = c.customer_id AND cv.end_date IS NULL
        JOIN vehicle v ON v.vehicle_id = cv.vehicle_id
       WHERE c.customer_id = v_cid
         AND REPLACE(UPPER(v.plate_number), ' ', '') = v_plt
       FETCH FIRST 1 ROWS ONLY;
    EXCEPTION WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20135, 'This QR pass is not registered or no longer active. Gate remains closed.');
    END;
  END;

  -- the open session of a plate (spaces and case ignored); single-pass lookup using IX_VEHICLE_PLATE_NORM + IX_SESSION_OPEN_VEH
  FUNCTION open_session (p_plate VARCHAR2, p_lock BOOLEAN DEFAULT FALSE) RETURN NUMBER IS
    n NUMBER; v_id NUMBER; v_key VARCHAR2(4000) := REPLACE(UPPER(TRIM(p_plate)), ' ', ''); v_last NUMBER; v_last_exit TIMESTAMP;
  BEGIN
    IF v_key IS NULL OR LENGTH(v_key) < 3 THEN RAISE_APPLICATION_ERROR(-20130, 'Please enter the plate number.'); END IF;
    IF LENGTH(v_key) > 15 THEN RAISE_APPLICATION_ERROR(-20130, 'This plate number is too long. Please check it.'); END IF;
    BEGIN
      IF p_lock THEN
        SELECT s.parking_session_id INTO v_id
          FROM parking_session s
          JOIN vehicle v ON v.vehicle_id = CASE WHEN s.exit_time IS NULL THEN s.vehicle_id END
         WHERE REPLACE(UPPER(v.plate_number), ' ', '') = v_key
           FOR UPDATE OF s.exit_time WAIT 5;
      ELSE
        SELECT s.parking_session_id INTO v_id
          FROM parking_session s
          JOIN vehicle v ON v.vehicle_id = CASE WHEN s.exit_time IS NULL THEN s.vehicle_id END
         WHERE REPLACE(UPPER(v.plate_number), ' ', '') = v_key;
      END IF;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        -- a car of this plate that left a moment ago (paid at another machine, or this driver pressed twice): say so, in the time of its lot
        BEGIN                                    -- the latest stay of this plate that ended; its lot clock is read once, not once per row
          SELECT s.parking_session_id, s.exit_time INTO v_last, v_last_exit FROM vehicle v JOIN parking_session s ON s.vehicle_id = v.vehicle_id
           WHERE REPLACE(UPPER(v.plate_number), ' ', '') = v_key AND s.exit_time IS NOT NULL ORDER BY s.exit_time DESC FETCH FIRST 1 ROWS ONLY;
          IF v_last_exit >= fn_session_now(v_last) - INTERVAL '10' MINUTE THEN RAISE_APPLICATION_ERROR(-20130, 'This car has just been paid or has left. Please check the plate.'); END IF;
        EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
        END;
        RAISE_APPLICATION_ERROR(-20130, 'No car with this plate is parked here. Check the plate, or ask the cashier.');
      WHEN TOO_MANY_ROWS THEN RAISE_APPLICATION_ERROR(-20130, 'More than one car matches this plate. Please ask the cashier.');
      WHEN e_busy THEN RAISE_APPLICATION_ERROR(-20130, 'This car is being handled at the cashier right now. Please try again in a moment.');
    END;
    SELECT COUNT(*) INTO n FROM payment WHERE parking_session_id = v_id AND ROWNUM = 1;
    IF n > 0 THEN RAISE_APPLICATION_ERROR(-20133, 'This stay has already been paid at the cashier. Please ask the cashier to open the barrier.'); END IF;
    RETURN v_id;
  END;

  PROCEDURE price (p_session NUMBER, p_now TIMESTAMP, p_lot OUT VARCHAR2, p_entry OUT TIMESTAMP, p_currency OUT VARCHAR2, p_fee OUT NUMBER,
                   p_tax_id OUT NUMBER, p_tax_name OUT VARCHAR2, p_tax_rate OUT NUMBER, p_tax OUT NUMBER, p_total OUT NUMBER) IS
    v_country NUMBER;
  BEGIN
    SELECT l.lot_name, s.entry_time, cu.currency_code, co.country_id
      INTO p_lot, p_entry, p_currency, v_country
      FROM parking_session s
      JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
      JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
      JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
      JOIN parking_lot l    ON l.parking_lot_id    = lv.parking_lot_id
      JOIN district d       ON d.district_id       = l.district_id
      JOIN city ci          ON ci.city_id          = d.city_id
      JOIN country co       ON co.country_id       = ci.country_id
      JOIN currency cu      ON cu.currency_id      = co.currency_id
     WHERE s.parking_session_id = p_session;
    -- every stay, also one that entered by QR, is priced by the same function (tariff of the zone, vehicle and space rates, holidays, peak, permit and booking rules)
    p_fee := fn_exit_fee(p_session, p_now);
    BEGIN
      SELECT tax_id, tax_name, tax_rate INTO p_tax_id, p_tax_name, p_tax_rate FROM tax
       WHERE country_id = v_country AND valid_from <= TRUNC(CAST(p_now AS DATE)) AND (valid_to IS NULL OR valid_to >= TRUNC(CAST(p_now AS DATE)))
       ORDER BY valid_from DESC FETCH FIRST 1 ROWS ONLY;
    EXCEPTION WHEN NO_DATA_FOUND THEN p_tax_id := NULL; p_tax_name := 'Tax'; p_tax_rate := 0;
    END;
    p_tax := ROUND(p_fee * p_tax_rate / 100, 2);
    p_total := p_fee + p_tax;
  END;

  PROCEDURE quote (p_plate VARCHAR2, p_lot OUT VARCHAR2, p_entry OUT TIMESTAMP, p_minutes OUT NUMBER, p_currency OUT VARCHAR2,
                   p_fee OUT NUMBER, p_tax_name OUT VARCHAR2, p_tax_rate OUT NUMBER, p_tax OUT NUMBER, p_total OUT NUMBER) IS
    v_now TIMESTAMP; v_tax_id NUMBER; v_session NUMBER;
  BEGIN
    v_session := open_session(p_plate);
    v_now := fn_session_now(v_session);
    price(v_session, v_now, p_lot, p_entry, p_currency, p_fee, v_tax_id, p_tax_name, p_tax_rate, p_tax, p_total);
    p_minutes := ROUND((CAST(v_now AS DATE) - CAST(p_entry AS DATE)) * 1440);
  END;

  PROCEDURE pay (p_plate VARCHAR2, p_kiosk NUMBER, p_method VARCHAR2, p_expected_total NUMBER, p_payment OUT NUMBER, p_total OUT NUMBER) IS
    v_session NUMBER; v_now TIMESTAMP; v_lot VARCHAR2(80); v_entry TIMESTAMP; v_cur VARCHAR2(3); v_fee NUMBER; v_tax_id NUMBER;
    v_tax_name VARCHAR2(40); v_tax_rate NUMBER; v_tax NUMBER; k NUMBER; v_cash VARCHAR2(1); v_card VARCHAR2(1); v_klot NUMBER;
  BEGIN
    p_payment := NULL; p_total := NULL;
    -- the kiosk must exist, be active, and stand in the lot where the car is (checked for every stay, also one that owes nothing)
    BEGIN
      SELECT k2.accepts_cash, k2.accepts_card, d.parking_lot_id INTO v_cash, v_card, v_klot
        FROM payment_kiosk k2 JOIN device d ON d.device_id = k2.device_id WHERE d.device_id = p_kiosk AND d.device_status = 'ACTIVE';
    EXCEPTION WHEN NO_DATA_FOUND THEN RAISE_APPLICATION_ERROR(-20132, 'This kiosk is not in service. Please ask the cashier.');
    END;
    v_session := open_session(p_plate, TRUE);
    v_now := fn_session_now(v_session);
    SELECT COUNT(*) INTO k
      FROM parking_session s
      JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
      JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
      JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
     WHERE s.parking_session_id = v_session AND lv.parking_lot_id = v_klot;
    IF k = 0 THEN RAISE_APPLICATION_ERROR(-20132, 'This kiosk belongs to another lot. Please use the kiosk of the lot where you parked.'); END IF;
    price(v_session, v_now, v_lot, v_entry, v_cur, v_fee, v_tax_id, v_tax_name, v_tax_rate, v_tax, p_total);
    IF v_fee > 0 THEN
      IF p_method IS NULL OR UPPER(p_method) NOT IN ('CASH', 'CARD', 'WALLET') THEN RAISE_APPLICATION_ERROR(-20132, 'Choose cash, card or wallet.'); END IF;
      IF (UPPER(p_method) = 'CASH' AND v_cash <> 'Y') OR (UPPER(p_method) <> 'CASH' AND v_card <> 'Y') THEN
        RAISE_APPLICATION_ERROR(-20132, 'This kiosk does not take that payment method.');
      END IF;
      IF p_total > NVL(p_expected_total, 0) + 0.005 THEN
        RAISE_APPLICATION_ERROR(-20131, 'The fee went up while you waited (now ' || TO_CHAR(p_total, 'FM999990.00') || ' ' || v_cur || '). Please check it and pay again.');
      END IF;
      INSERT INTO payment (parking_session_id, tax_id, device_id, payment_method, base_amount, discount_value, tax_amount, created_at)
      VALUES (v_session, v_tax_id, p_kiosk, UPPER(p_method), v_fee, 0, v_tax, v_now) RETURNING payment_id INTO p_payment;
      INSERT INTO payment_transaction (payment_id, attempt_time, txn_status, amount, gateway_ref)
      VALUES (p_payment, v_now, 'APPROVED', p_total, 'KIOSK-' || p_kiosk || '-' || p_payment);
    END IF;
    UPDATE parking_session SET exit_time = v_now WHERE parking_session_id = v_session;
    COMMIT;
  EXCEPTION WHEN OTHERS THEN
    ROLLBACK;
    p_payment := NULL;
    RAISE;
  END;

  PROCEDURE register_driver (p_first_name VARCHAR2, p_last_name VARCHAR2, p_email VARCHAR2, p_national_id VARCHAR2, p_phone VARCHAR2,
                             p_plate VARCHAR2, p_color VARCHAR2, p_kiosk NUMBER,
                             p_customer_id OUT NUMBER, p_vehicle_id OUT NUMBER, p_plate_norm OUT VARCHAR2, p_qr_code OUT VARCHAR2) IS
    v_fn VARCHAR2(40) := TRIM(p_first_name);
    v_ln VARCHAR2(40) := TRIM(p_last_name);
    v_em VARCHAR2(100) := LOWER(TRIM(p_email));
    v_nid VARCHAR2(14) := NULLIF(TRIM(p_national_id), '');
    v_ph  VARCHAR2(20) := TRIM(p_phone);
    v_col VARCHAR2(20) := NVL(NULLIF(TRIM(p_color), ''), 'White');
    v_klot NUMBER; v_country NUMBER; v_now TIMESTAMP; v_model NUMBER; n NUMBER;
  BEGIN
    IF v_fn IS NULL OR v_ln IS NULL THEN
      RAISE_APPLICATION_ERROR(-20134, 'Please enter both first name and last name.');
    END IF;
    IF v_em IS NULL OR INSTR(v_em, '@') < 2 OR INSTR(v_em, '.', INSTR(v_em, '@')) = 0 THEN
      RAISE_APPLICATION_ERROR(-20134, 'Please enter a valid email address to receive your QR pass.');
    END IF;
    -- a customer must have a phone number (rule R23: the parent needs a child row), so the registration asks for one
    IF v_ph IS NULL OR LENGTH(v_ph) < 8 OR NOT REGEXP_LIKE(v_ph, '^[0-9+][0-9 -]{6,18}[0-9]$') THEN
      RAISE_APPLICATION_ERROR(-20134, 'Please enter a valid mobile phone number (digits, spaces and a leading + only).');
    END IF;
    p_plate_norm := UPPER(TRIM(p_plate));
    IF p_plate_norm IS NULL OR LENGTH(REPLACE(p_plate_norm, ' ', '')) < 3 OR LENGTH(p_plate_norm) > 15 THEN
      RAISE_APPLICATION_ERROR(-20134, 'Please enter a valid vehicle plate number (3 to 15 characters).');
    END IF;
    BEGIN
      SELECT d.parking_lot_id INTO v_klot
        FROM payment_kiosk k2 JOIN device d ON d.device_id = k2.device_id
       WHERE d.device_id = p_kiosk AND d.device_status = 'ACTIVE';
    EXCEPTION WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20132, 'This kiosk is not in service. Please ask the cashier.');
    END;
    v_country := fn_country_of_lot(v_klot);
    v_now := fn_lot_now(v_klot);

    SELECT COUNT(*) INTO n FROM customer WHERE LOWER(email) = v_em;
    IF n > 0 THEN
      RAISE_APPLICATION_ERROR(-20134, 'This email is already registered. Please use your existing QR pass.');
    END IF;
    IF v_nid IS NOT NULL THEN
      SELECT COUNT(*) INTO n FROM customer WHERE national_id = v_nid;
      IF n > 0 THEN
        RAISE_APPLICATION_ERROR(-20134, 'This national ID is already registered.');
      END IF;
    END IF;

    -- a plate that is already in VEHICLE is never handed to a new customer (it may belong to a car that parks here, with or without a registered owner)
    SELECT COUNT(*) INTO n FROM vehicle WHERE REPLACE(UPPER(plate_number), ' ', '') = REPLACE(p_plate_norm, ' ', '') AND ROWNUM = 1;
    IF n > 0 THEN
      RAISE_APPLICATION_ERROR(-20134, 'This plate is already in the system. Please ask the cashier to link it to your account.');
    END IF;
    SELECT vehicle_model_id INTO v_model FROM vehicle_model ORDER BY vehicle_model_id FETCH FIRST 1 ROWS ONLY;
    INSERT INTO vehicle (vehicle_model_id, country_id, plate_number, color)
    VALUES (v_model, v_country, p_plate_norm, v_col)
    RETURNING vehicle_id INTO p_vehicle_id;

    INSERT INTO customer (first_name, last_name, national_id, email, registered_at)
    VALUES (v_fn, v_ln, v_nid, v_em, TRUNC(CAST(v_now AS DATE)))
    RETURNING customer_id INTO p_customer_id;

    INSERT INTO customer_phone (customer_id, phone_number) VALUES (p_customer_id, v_ph);

    INSERT INTO customer_vehicle (customer_id, vehicle_id, start_date)
    VALUES (p_customer_id, p_vehicle_id, TRUNC(CAST(v_now AS DATE)));

    p_qr_code := 'MAKANY-QR|' || p_customer_id || '|' || p_plate_norm;
    COMMIT;
  EXCEPTION WHEN OTHERS THEN
    ROLLBACK;
    p_customer_id := NULL; p_vehicle_id := NULL; p_qr_code := NULL;
    RAISE;
  END;

  PROCEDURE qr_enter (p_qr_code VARCHAR2, p_kiosk NUMBER, p_session_id OUT NUMBER, p_driver_name OUT VARCHAR2,
                      p_plate OUT VARCHAR2, p_lot OUT VARCHAR2, p_zone OUT VARCHAR2, p_space_no OUT VARCHAR2,
                      p_entry OUT TIMESTAMP, p_ticket_no OUT VARCHAR2) IS
    v_cid NUMBER; v_vid NUMBER; v_klot NUMBER; v_now TIMESTAMP; v_space NUMBER; v_zone_id NUMBER;
    v_tariff NUMBER; v_res_id NUMBER := NULL; v_perm_id NUMBER := NULL; n NUMBER;
  BEGIN
    BEGIN
      SELECT d.parking_lot_id, l.lot_name INTO v_klot, p_lot
        FROM payment_kiosk k2 JOIN device d ON d.device_id = k2.device_id
        JOIN parking_lot l ON l.parking_lot_id = d.parking_lot_id
       WHERE d.device_id = p_kiosk AND d.device_status = 'ACTIVE';
    EXCEPTION WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20132, 'This kiosk is not in service. Gate remains closed.');
    END;

    resolve_qr(p_qr_code, v_cid, v_vid, p_driver_name, p_plate);
    v_now := fn_lot_now(v_klot);

    SELECT COUNT(*) INTO n FROM parking_session WHERE vehicle_id = v_vid AND exit_time IS NULL;
    IF n > 0 THEN
      RAISE_APPLICATION_ERROR(-20136, 'This vehicle already has an active stay inside a lot. Use Exit & Pay to leave.');
    END IF;

    -- 1. Check if the vehicle has a paid reservation ready for check-in in this lot
    BEGIN
      SELECT r.reservation_id, r.parking_space_id, sp.parking_zone_id, z.zone_name, sp.space_number
        INTO v_res_id, v_space, v_zone_id, p_zone, p_space_no
        FROM reservation r
        JOIN parking_space sp ON sp.parking_space_id = r.parking_space_id
        JOIN parking_zone z ON z.parking_zone_id = sp.parking_zone_id
        JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
       WHERE r.vehicle_id = v_vid
         AND lv.parking_lot_id = v_klot
         AND r.cancelled_at IS NULL
         AND v_now >= r.start_time - INTERVAL '2' HOUR
         AND v_now <= r.start_time + INTERVAL '30' MINUTE
         AND EXISTS (SELECT 1 FROM payment p WHERE p.reservation_id = r.reservation_id)
         AND NOT EXISTS (SELECT 1 FROM parking_session s WHERE s.reservation_id = r.reservation_id)
       ORDER BY r.start_time FETCH FIRST 1 ROWS ONLY;
    EXCEPTION WHEN NO_DATA_FOUND THEN
      v_res_id := NULL; v_space := NULL;
    END;

    -- 2. Otherwise check for an active monthly permit for this vehicle in this lot
    IF v_res_id IS NULL THEN
      BEGIN
        SELECT mp.monthly_permit_id INTO v_perm_id
          FROM monthly_permit mp
          JOIN subscription_plan pl ON pl.subscription_plan_id = mp.subscription_plan_id
          JOIN permit_vehicle pv ON pv.monthly_permit_id = mp.monthly_permit_id AND pv.removed_date IS NULL
         WHERE pv.vehicle_id = v_vid
           AND pl.parking_lot_id = v_klot
           AND mp.permit_status = 'ACTIVE'
           AND TRUNC(CAST(v_now AS DATE)) BETWEEN mp.start_date AND mp.end_date
         FETCH FIRST 1 ROWS ONLY;
      EXCEPTION WHEN NO_DATA_FOUND THEN
        v_perm_id := NULL;
      END;

      -- Pick and lock the first AVAILABLE standard space of this lot that has a valid tariff and is not held by a booking that is still to come
      -- (a walk-in is not parked in an accessible, premium or charging space: that would break the space type and its price multiplier)
      FOR rec IN (
        SELECT sp.parking_space_id, sp.parking_zone_id, z.zone_name, sp.space_number
          FROM parking_space sp
          JOIN parking_zone z ON z.parking_zone_id = sp.parking_zone_id
          JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
          JOIN space_type st ON st.space_type_id = sp.space_type_id
         WHERE lv.parking_lot_id = v_klot
           AND sp.space_status = 'AVAILABLE'
           AND st.type_name = 'STANDARD'
           AND NOT EXISTS (SELECT 1 FROM reservation r WHERE r.parking_space_id = sp.parking_space_id AND r.cancelled_at IS NULL AND r.end_time > v_now
                              AND NOT EXISTS (SELECT 1 FROM parking_session u WHERE u.reservation_id = r.reservation_id))
           AND EXISTS (SELECT 1 FROM tariff t
                        WHERE t.parking_zone_id = sp.parking_zone_id
                          AND t.valid_from <= TRUNC(CAST(v_now AS DATE))
                          AND (t.valid_to IS NULL OR t.valid_to > CAST(v_now AS DATE)))     -- the same test as R08 (valid_to is the first day it no longer applies)
         ORDER BY lv.level_number, z.zone_code, sp.space_number
      ) LOOP
        BEGIN
          SELECT parking_space_id INTO v_space FROM parking_space
           WHERE parking_space_id = rec.parking_space_id AND space_status = 'AVAILABLE'
             FOR UPDATE SKIP LOCKED;
          IF fn_space_status(v_space) = 'AVAILABLE' THEN
            v_zone_id := rec.parking_zone_id;
            p_zone := rec.zone_name;
            p_space_no := rec.space_number;
            EXIT;
          ELSE
            v_space := NULL;
          END IF;
        EXCEPTION WHEN NO_DATA_FOUND THEN
          v_space := NULL;
        END;
      END LOOP;
    END IF;

    IF v_space IS NULL THEN
      RAISE_APPLICATION_ERROR(-20137, 'Sorry, this parking lot is currently full. Gate remains closed.');
    END IF;

    BEGIN
      SELECT tariff_id INTO v_tariff FROM tariff
       WHERE parking_zone_id = v_zone_id
         AND valid_from <= TRUNC(CAST(v_now AS DATE))
         AND (valid_to IS NULL OR valid_to > CAST(v_now AS DATE))
       ORDER BY valid_from DESC FETCH FIRST 1 ROWS ONLY;
    EXCEPTION WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20137, 'No active tariff is configured for this zone. Please ask the cashier.');
    END;

    INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, reservation_id, monthly_permit_id, entry_time)
    VALUES (v_vid, v_space, v_tariff, v_res_id, v_perm_id, v_now)
    RETURNING parking_session_id INTO p_session_id;

    p_ticket_no := 'QR-' || LPAD(p_session_id, 8, '0');
    INSERT INTO ticket (parking_session_id, ticket_number, ticket_status)
    VALUES (p_session_id, p_ticket_no, 'ACTIVE');

    p_entry := v_now;
    COMMIT;
  EXCEPTION
    WHEN e_blacklisted THEN
      ROLLBACK;
      RAISE_APPLICATION_ERROR(-20138, 'Access denied: this vehicle or driver is blacklisted. Gate remains closed.');
    WHEN OTHERS THEN
      ROLLBACK;
      p_session_id := NULL;
      RAISE;
  END;

  PROCEDURE qr_quote (p_qr_code VARCHAR2, p_kiosk NUMBER, p_driver_name OUT VARCHAR2, p_plate OUT VARCHAR2,
                      p_lot OUT VARCHAR2, p_space_no OUT VARCHAR2, p_entry OUT TIMESTAMP, p_minutes OUT NUMBER,
                      p_currency OUT VARCHAR2, p_fee OUT NUMBER, p_tax_name OUT VARCHAR2, p_tax_rate OUT NUMBER,
                      p_tax OUT NUMBER, p_total OUT NUMBER) IS
    v_cid NUMBER; v_vid NUMBER; v_klot NUMBER; v_session NUMBER; v_now TIMESTAMP; v_tax_id NUMBER; k NUMBER;
  BEGIN
    BEGIN
      SELECT d.parking_lot_id INTO v_klot
        FROM payment_kiosk k2 JOIN device d ON d.device_id = k2.device_id
       WHERE d.device_id = p_kiosk AND d.device_status = 'ACTIVE';
    EXCEPTION WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20132, 'This kiosk is not in service. Please ask the cashier.');
    END;

    resolve_qr(p_qr_code, v_cid, v_vid, p_driver_name, p_plate);
    v_session := open_session(p_plate);

    SELECT COUNT(*) INTO k
      FROM parking_session s
      JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
      JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
      JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
     WHERE s.parking_session_id = v_session AND lv.parking_lot_id = v_klot;
    IF k = 0 THEN
      RAISE_APPLICATION_ERROR(-20132, 'This vehicle is parked in another lot. Please use the kiosk of that lot.');
    END IF;

    SELECT sp.space_number INTO p_space_no
      FROM parking_session s JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
     WHERE s.parking_session_id = v_session;

    v_now := fn_session_now(v_session);
    price(v_session, v_now, p_lot, p_entry, p_currency, p_fee, v_tax_id, p_tax_name, p_tax_rate, p_tax, p_total);
    p_minutes := GREATEST(1, CEIL((CAST(v_now AS DATE) - CAST(p_entry AS DATE)) * 1440));
  END;
END pkg_kiosk;
/
