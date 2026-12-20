-- PLMS 11_exit_fee.sql (bonus, FR-70): the exit fee computed by a PL/SQL function that applies BR-01, BR-13, BR-14 and BR-15.  Run as PARKING after 05_sample_data.sql.
-- FN_EXIT_FEE(session, exit time) returns the amount BEFORE discount and tax: parking fee + charging + valet + lost-ticket penalty (BR-02), rounded half up to 2 decimals.
--   Parking fee: the special event's flat rate once for the whole stay if the stay overlaps an event of the lot (BR-14), otherwise 24-hour blocks counted from entry (BR-13):
--   band price (from_minute < duration <= to_minute) x vehicle-type rate x space-type multiplier, x holiday factor of the block's start date, + peak surcharges
--   (price x pct/100 x minutes inside the peak / block minutes), capped at the tariff's daily maximum, blocks added.
--   A session with a permit owes no parking fee; a session with a reservation owes only the minutes outside the booked window (BR-15): ONE stay whose band follows the total outside minutes,
--   while holiday, peak and event conditions follow the real time of each outside part (early arrival and overstay), see FN_OUTSIDE_FEE.
-- p_band: when given, the band price is taken for that many minutes (the total of a stay made of two parts) and this block carries its share p_dur / p_band of price and daily maximum
CREATE OR REPLACE FUNCTION fn_block_price (p_tariff NUMBER, p_vtype NUMBER, p_stype NUMBER, p_country NUMBER, p_start DATE, p_end DATE, p_band NUMBER DEFAULT NULL) RETURN NUMBER IS
  v_dur NUMBER := ROUND((p_end - p_start) * 1440, 6);        -- DATE arithmetic gives 60.0000000000000000001 for an hour: round to the millionth of a minute
  v_bd NUMBER := NVL(p_band, ROUND((p_end - p_start) * 1440, 6)); v_share NUMBER;
  v_price NUMBER := 0; v_vm NUMBER := 1; v_sm NUMBER := 1; v_hf NUMBER := 1; v_sur NUMBER := 0; v_max NUMBER; v_day DATE; v_ov NUMBER; v_wd NUMBER;
BEGIN
  BEGIN
    SELECT price INTO v_price FROM tariff_rule WHERE tariff_id = p_tariff AND from_minute < v_bd AND v_bd <= to_minute;
  EXCEPTION WHEN NO_DATA_FOUND THEN v_price := 0;
  END;
  -- Fold tariff, vehicle_type_rate, space_type, and holiday lookups into ONE SQL round-trip (minimizes PL/SQL-to-SQL context switches)
  SELECT t.daily_max, NVL(vtr.multiplier, 1), st.price_multiplier, NVL(h.price_factor, 1)
    INTO v_max, v_vm, v_sm, v_hf
    FROM tariff t
    JOIN space_type st ON st.space_type_id = p_stype
    LEFT JOIN vehicle_type_rate vtr ON vtr.tariff_id = t.tariff_id AND vtr.vehicle_type_id = p_vtype
    LEFT JOIN holiday h ON h.country_id = p_country AND h.holiday_date = TRUNC(p_start)
   WHERE t.tariff_id = p_tariff;
  v_share := v_dur / v_bd;
  v_price := v_price * v_vm * v_sm * v_hf * v_share;
  v_max := v_max * v_share;
  v_day := TRUNC(p_start);
  WHILE v_day < p_end LOOP
    v_wd := MOD(v_day - TRUNC(v_day, 'IW'), 7) + 1;
    FOR pk IN (SELECT start_minute, end_minute, surcharge_pct FROM peak_period WHERE tariff_id = p_tariff AND weekday = v_wd) LOOP
      v_ov := ROUND(GREATEST(0, (LEAST(v_day + pk.end_minute / 1440, p_end) - GREATEST(v_day + pk.start_minute / 1440, p_start)) * 1440), 6);
      IF v_ov > 0 THEN v_sur := v_sur + v_price * pk.surcharge_pct / 100 * v_ov / v_dur; END IF;
    END LOOP;
    v_day := v_day + 1;
  END LOOP;
  RETURN LEAST(v_price + v_sur, v_max);
END;
/

CREATE OR REPLACE FUNCTION fn_stay_fee (p_session NUMBER, p_from TIMESTAMP, p_to TIMESTAMP) RETURN NUMBER IS
  v_tariff NUMBER; v_space NUMBER; v_vtype NUMBER; v_stype NUMBER; v_lot NUMBER; v_country NUMBER; v_entry DATE := CAST(p_from AS DATE); v_exit DATE := CAST(p_to AS DATE);
  v_total NUMBER := 0; v_bs DATE; v_be DATE; v_flat NUMBER;
BEGIN
  IF p_to <= p_from THEN RETURN 0; END IF;
  SELECT s.tariff_id, s.parking_space_id, vm.vehicle_type_id, sp.space_type_id, lv.parking_lot_id, ci.country_id
    INTO v_tariff, v_space, v_vtype, v_stype, v_lot, v_country
    FROM parking_session s
    JOIN vehicle v        ON v.vehicle_id        = s.vehicle_id
    JOIN vehicle_model vm ON vm.vehicle_model_id = v.vehicle_model_id
    JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
    JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
    JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
    JOIN parking_lot l    ON l.parking_lot_id    = lv.parking_lot_id
    JOIN district d       ON d.district_id       = l.district_id
    JOIN city ci          ON ci.city_id          = d.city_id
   WHERE s.parking_session_id = p_session;
  -- BR-14: the first event that overlaps the stay charges its flat rate once for the whole stay
  BEGIN
    SELECT flat_rate INTO v_flat FROM (
      SELECT ea.flat_rate FROM event_allocation ea JOIN special_event e ON e.special_event_id = ea.special_event_id
       WHERE ea.parking_lot_id = v_lot AND e.start_time < p_to AND e.end_time > p_from ORDER BY e.start_time)
     WHERE ROWNUM = 1;
    RETURN v_flat;
  EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
  END;
  v_bs := v_entry;
  WHILE v_bs < v_exit LOOP
    v_be := LEAST(v_bs + 1, v_exit);
    v_total := v_total + fn_block_price(v_tariff, v_vtype, v_stype, v_country, v_bs, v_be);
    v_bs := v_be;
  END LOOP;
  RETURN v_total;
END;
/

-- BR-15: the minutes of a reserved stay outside the booked window (early arrival [entry, start) and overstay [end, exit)) are ONE stay: the band follows the total of those minutes,
-- but holiday, peak and the special event are judged at the real time of each part.  More than 1440 outside minutes (a day) falls back to one virtual stay from the entry.
CREATE OR REPLACE FUNCTION fn_outside_fee (p_session NUMBER, p_entry TIMESTAMP, p_rs TIMESTAMP, p_re TIMESTAMP, p_exit TIMESTAMP) RETURN NUMBER IS
  v_tariff NUMBER; v_vtype NUMBER; v_stype NUMBER; v_lot NUMBER; v_country NUMBER; v_flat NUMBER;
  e_s TIMESTAMP := p_entry; e_e TIMESTAMP := LEAST(p_rs, p_exit);                  -- early arrival
  l_s TIMESTAMP := GREATEST(p_re, p_entry); l_e TIMESTAMP := p_exit;               -- overstay
  v_early NUMBER := 0; v_late NUMBER := 0; v_d NUMBER; v_total NUMBER := 0;
BEGIN
  IF e_e > e_s THEN v_early := ROUND((CAST(e_e AS DATE) - CAST(e_s AS DATE)) * 1440, 6); END IF;
  IF l_e > l_s THEN v_late := ROUND((CAST(l_e AS DATE) - CAST(l_s AS DATE)) * 1440, 6); END IF;
  v_d := v_early + v_late;
  IF v_d <= 0 THEN RETURN 0; END IF;
  SELECT s.tariff_id, vm.vehicle_type_id, sp.space_type_id, lv.parking_lot_id, ci.country_id
    INTO v_tariff, v_vtype, v_stype, v_lot, v_country
    FROM parking_session s
    JOIN vehicle v        ON v.vehicle_id        = s.vehicle_id
    JOIN vehicle_model vm ON vm.vehicle_model_id = v.vehicle_model_id
    JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
    JOIN parking_zone z   ON z.parking_zone_id   = sp.parking_zone_id
    JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id
    JOIN parking_lot l    ON l.parking_lot_id    = lv.parking_lot_id
    JOIN district d       ON d.district_id       = l.district_id
    JOIN city ci          ON ci.city_id          = d.city_id
   WHERE s.parking_session_id = p_session;
  BEGIN                                                                              -- BR-14: an event that overlaps either part charges its flat rate once
    SELECT flat_rate INTO v_flat FROM (
      SELECT ea.flat_rate FROM event_allocation ea JOIN special_event e ON e.special_event_id = ea.special_event_id
       WHERE ea.parking_lot_id = v_lot AND ((v_early > 0 AND e.start_time < e_e AND e.end_time > e_s) OR (v_late > 0 AND e.start_time < l_e AND e.end_time > l_s))
       ORDER BY e.start_time) WHERE ROWNUM = 1;
    RETURN v_flat;
  EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
  END;
  IF v_d > 1440 THEN RETURN fn_stay_fee(p_session, p_entry, p_entry + NUMTODSINTERVAL(v_d, 'MINUTE')); END IF;
  IF v_early > 0 THEN v_total := v_total + fn_block_price(v_tariff, v_vtype, v_stype, v_country, CAST(e_s AS DATE), CAST(e_e AS DATE), v_d); END IF;
  IF v_late > 0 THEN v_total := v_total + fn_block_price(v_tariff, v_vtype, v_stype, v_country, CAST(l_s AS DATE), CAST(l_e AS DATE), v_d); END IF;
  RETURN v_total;
END;
/

CREATE OR REPLACE FUNCTION fn_exit_fee (p_session NUMBER, p_exit TIMESTAMP DEFAULT NULL) RETURN NUMBER IS
  s parking_session%ROWTYPE; v_exit TIMESTAMP; v_fee NUMBER := 0; v_rs TIMESTAMP; v_re TIMESTAMP; v_outside NUMBER; v_extra NUMBER := 0;
BEGIN
  SELECT * INTO s FROM parking_session WHERE parking_session_id = p_session;
  v_exit := NVL(p_exit, NVL(s.exit_time, fn_session_now(p_session)));
  IF s.monthly_permit_id IS NOT NULL THEN
    v_fee := 0;                                                           -- BR-15: a covered stay owes no parking fee
  ELSIF s.reservation_id IS NOT NULL THEN
    SELECT start_time, end_time INTO v_rs, v_re FROM reservation WHERE reservation_id = s.reservation_id;
    v_fee := fn_outside_fee(p_session, s.entry_time, v_rs, v_re, v_exit);   -- early arrival plus overstay: one stay, judged at the real times (BR-15)
  ELSE
    v_fee := fn_stay_fee(p_session, s.entry_time, v_exit);
  END IF;
  SELECT NVL((SELECT SUM(charging_cost) FROM charging_session WHERE parking_session_id = p_session), 0)
       + NVL((SELECT SUM(valet_fee) FROM valet_request WHERE parking_session_id = p_session), 0)
       + NVL((SELECT SUM(penalty_amount) FROM lost_ticket_report r JOIN ticket t ON t.ticket_id = r.ticket_id WHERE t.parking_session_id = p_session), 0)
    INTO v_extra FROM dual;
  RETURN ROUND(v_fee + v_extra, 2);
END;
/
