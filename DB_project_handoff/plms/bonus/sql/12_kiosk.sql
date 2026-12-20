-- PLMS 12_kiosk.sql (bonus): the pay-on-foot kiosk.  Run as PARKING after 11_exit_fee.sql and 08_roles.sql (rebuild.sh does it before 09).
-- A driver at the kiosk types the plate and pays; nobody signs in.  The kiosk connects as DEMO_KIOSK, an Oracle user with NO table privilege at all:
-- it may only call PKG_KIOSK (which runs with the rights of its owner and does exactly one job) and read V_KIOSKS (which kiosks exist).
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
END pkg_kiosk;
/

CREATE OR REPLACE PACKAGE BODY pkg_kiosk AS
  e_busy EXCEPTION; PRAGMA EXCEPTION_INIT(e_busy, -30006);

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
    SELECT l.lot_name, s.entry_time, cu.currency_code, co.country_id INTO p_lot, p_entry, p_currency, v_country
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
END pkg_kiosk;
/
