-- PLMS 13_lot_map.sql (bonus enhancement): the live lot map.  One row per parking space with its status NOW.
-- Run as PARKING after 08_roles.sql (08 drops and re-creates the roles, so the grants below must come after it) and before 09.
-- No table, column or rule changes: the views only read existing tables, and the status comes from fn_space_status (04_triggers.sql),
-- the same function the triggers use, so the map can never disagree with the database rules.
-- Minutes parked are measured with the time of the lot (fn_lot_now), as the kiosk does: stored times are the wall-clock time of the lot.
-- The clock is read only for a space that has a car, and through a scalar subquery so Oracle caches it per lot (not once per row).

-- ===== staff map (admin, cashier, floor): every lot, with the plate of the car in the space =====
CREATE OR REPLACE VIEW v_lot_map AS
SELECT l.parking_lot_id, l.lot_name, lv.level_number,
       NVL(lv.level_name, 'Level ' || lv.level_number) AS level_name,
       z.zone_code, s.parking_space_id, s.space_number,
       fn_space_status(s.parking_space_id) AS live_status,
       ps.parking_session_id, v.plate_number, ps.entry_time,
       CASE WHEN ps.entry_time IS NOT NULL THEN ROUND((CAST((SELECT fn_lot_now(l.parking_lot_id) FROM dual) AS DATE) - CAST(ps.entry_time AS DATE)) * 1440) END AS minutes_parked
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone z ON z.parking_level_id = lv.parking_level_id
JOIN parking_space s ON s.parking_zone_id = z.parking_zone_id
LEFT JOIN parking_session ps ON ps.parking_space_id = s.parking_space_id AND ps.exit_time IS NULL
LEFT JOIN vehicle v ON v.vehicle_id = ps.vehicle_id
WITH READ ONLY;

-- ===== manager map: own lot only (all lots for a head-office manager), and no plate (managers do not read VEHICLE, see 08_roles.sql) =====
CREATE OR REPLACE VIEW v_mgr_lot_map AS
SELECT l.parking_lot_id, l.lot_name, lv.level_number,
       NVL(lv.level_name, 'Level ' || lv.level_number) AS level_name,
       z.zone_code, s.parking_space_id, s.space_number,
       fn_space_status(s.parking_space_id) AS live_status,
       ps.parking_session_id, ps.vehicle_id, ps.entry_time,
       CASE WHEN ps.entry_time IS NOT NULL THEN ROUND((CAST((SELECT fn_lot_now(l.parking_lot_id) FROM dual) AS DATE) - CAST(ps.entry_time AS DATE)) * 1440) END AS minutes_parked
FROM parking_lot l
JOIN parking_level lv ON lv.parking_lot_id = l.parking_lot_id
JOIN parking_zone z ON z.parking_level_id = lv.parking_level_id
JOIN parking_space s ON s.parking_zone_id = z.parking_zone_id
LEFT JOIN parking_session ps ON ps.parking_space_id = s.parking_space_id AND ps.exit_time IS NULL
WHERE EXISTS (SELECT 1 FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
               WHERE ua.user_account_id = pkg_plms.account_id AND e.job_role = 'MANAGER'
                 AND (e.parking_lot_id IS NULL OR e.parking_lot_id = l.parking_lot_id))
WITH READ ONLY;

COMMENT ON TABLE v_lot_map IS 'Live lot map: one row per space with its status now (fn_space_status) and the open session, if any.';
COMMENT ON TABLE v_mgr_lot_map IS 'Live lot map for managers: own lot only, vehicle id instead of plate.';

-- read only for everybody: the map shows, it never changes anything
GRANT SELECT ON v_lot_map TO role_admin;
GRANT SELECT ON v_lot_map TO role_cashier;
GRANT SELECT ON v_lot_map TO role_floor;
GRANT SELECT ON v_mgr_lot_map TO role_manager;
