"""Phase 2 gate: data-quality checks.  Each query returns the BAD rows, so 0 is a pass.  Mirrors the findings of the independent review (review/verified_phase1_2.md).
Run:  .venv/bin/python r3/build/check_data.py"""
import os, sys, datetime as dt
import oracledb

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
bad = 0


def chk(label, sql, want=0):
    global bad
    cur.execute(sql)
    n = cur.fetchone()[0]
    ok = n == want
    bad += not ok
    print(("ok   " if ok else "FAIL ") + f"{label}: {n}" + ("" if ok else f" (expected {want})"))


NOW = "SYSTIMESTAMP"
chk("P-01 vehicles with overlapping sessions", """SELECT COUNT(*) FROM parking_session a JOIN parking_session b ON b.vehicle_id=a.vehicle_id AND b.parking_session_id>a.parking_session_id
  AND b.entry_time < NVL(a.exit_time, TIMESTAMP '9999-12-31 00:00:00') AND a.entry_time < NVL(b.exit_time, TIMESTAMP '9999-12-31 00:00:00')""")
chk("P-01 spaces with overlapping sessions", """SELECT COUNT(*) FROM parking_session a JOIN parking_session b ON b.parking_space_id=a.parking_space_id AND b.parking_session_id>a.parking_session_id
  AND b.entry_time < NVL(a.exit_time, TIMESTAMP '9999-12-31 00:00:00') AND a.entry_time < NVL(b.exit_time, TIMESTAMP '9999-12-31 00:00:00')""")
chk("P-01b stays that overlap a paid booking of their space (R25, as of the data date 18 Dec 15:30; fn_now would move the date)", """SELECT COUNT(*) FROM parking_session a JOIN reservation r ON r.parking_space_id=a.parking_space_id AND r.cancelled_at IS NULL
  AND (a.reservation_id IS NULL OR a.reservation_id <> r.reservation_id) AND r.start_time < NVL(a.exit_time, TIMESTAMP '2026-12-18 15:30:00') AND a.entry_time < r.start_time + INTERVAL '30' MINUTE
  WHERE NOT EXISTS (SELECT 1 FROM parking_session u WHERE u.reservation_id=r.reservation_id)
  AND EXISTS (SELECT 1 FROM payment p JOIN payment_transaction t ON t.payment_id=p.payment_id WHERE p.reservation_id=r.reservation_id AND t.txn_status='APPROVED')""")
chk("R24 permits with two vehicles inside at once", """SELECT COUNT(*) FROM parking_session a JOIN parking_session b ON b.monthly_permit_id=a.monthly_permit_id AND b.parking_session_id>a.parking_session_id
  AND b.entry_time < NVL(a.exit_time, TIMESTAMP '9999-12-31 00:00:00') AND a.entry_time < NVL(b.exit_time, TIMESTAMP '9999-12-31 00:00:00')""")
chk("P-02 permit sessions outside the permit's status or dates", """SELECT COUNT(*) FROM parking_session s JOIN monthly_permit m ON m.monthly_permit_id=s.monthly_permit_id
  WHERE m.permit_status<>'ACTIVE' OR TRUNC(s.entry_time) NOT BETWEEN m.start_date AND m.end_date""")
chk("P-03 sessions that start while a blacklist entry was in force", """SELECT COUNT(*) FROM parking_session s JOIN blacklist b ON b.added_at <= s.entry_time AND (b.lifted_at IS NULL OR b.lifted_at > s.entry_time)
  WHERE b.vehicle_id = s.vehicle_id OR b.customer_id IN (SELECT customer_id FROM customer_vehicle cv WHERE cv.vehicle_id=s.vehicle_id AND cv.start_date<=TRUNC(s.entry_time) AND (cv.end_date IS NULL OR cv.end_date>=TRUNC(s.entry_time)))""")
chk("P-05 Egyptian national IDs with an impossible birth date", """SELECT COUNT(*) FROM (SELECT national_id FROM customer UNION ALL SELECT national_id FROM employee) WHERE LENGTH(national_id)=14 AND (
   SUBSTR(national_id,1,1) NOT IN ('2','3') OR TO_NUMBER(SUBSTR(national_id,2,2)) + CASE SUBSTR(national_id,1,1) WHEN '2' THEN 1900 ELSE 2000 END NOT BETWEEN 1950 AND 2008
   OR TO_NUMBER(SUBSTR(national_id,4,2)) NOT BETWEEN 1 AND 12 OR TO_NUMBER(SUBSTR(national_id,6,2)) NOT BETWEEN 1 AND 31)""")
chk("P-05 Saudi IDs that are not 10 digits starting 1 or 2", "SELECT COUNT(*) FROM (SELECT national_id FROM customer UNION ALL SELECT national_id FROM employee) WHERE LENGTH(national_id)=10 AND SUBSTR(national_id,1,1) NOT IN ('1','2')")
chk("P-05 IDs of any other length", "SELECT COUNT(*) FROM (SELECT national_id FROM customer UNION ALL SELECT national_id FROM employee) WHERE LENGTH(national_id) NOT IN (10,14)")
chk("P-06 sessions of a Saudi vehicle in the Egyptian lots (cross-border share must stay under 12%)", """SELECT CASE WHEN COUNT(*)=0 THEN 0 WHEN SUM(CASE WHEN v.country_id <> lc.country_id THEN 1 ELSE 0 END) / COUNT(*) < 0.12 THEN 0 ELSE 1 END
  FROM parking_session s JOIN vehicle v ON v.vehicle_id=s.vehicle_id JOIN parking_space sp ON sp.parking_space_id=s.parking_space_id JOIN parking_zone z ON z.parking_zone_id=sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id=z.parking_level_id JOIN parking_lot l ON l.parking_lot_id=lv.parking_lot_id JOIN district d ON d.district_id=l.district_id JOIN city ci ON ci.city_id=d.city_id
  JOIN (SELECT country_id FROM country) lc ON lc.country_id = ci.country_id""")
chk("P-06 Saudi plates with letters that Saudi plates do not use (C F I M O P Q W Y)", "SELECT COUNT(*) FROM vehicle v JOIN country c ON c.country_id=v.country_id WHERE c.iso_code='SA' AND REGEXP_LIKE(SUBSTR(v.plate_number,1,3), '[CFIMOPQWY]')")
chk("P-07 rows in the future of the database clock (sessions, log, plates, blacklist)", f"""SELECT (SELECT COUNT(*) FROM parking_session WHERE entry_time > {NOW}) + (SELECT COUNT(*) FROM space_occupancy_log WHERE changed_at > {NOW})
  + (SELECT COUNT(*) FROM plate_recognition_event WHERE event_time > {NOW}) + (SELECT COUNT(*) FROM blacklist WHERE added_at > {NOW}) FROM dual""")
chk("P-10 vehicles on more than one current permit", "SELECT COUNT(*) FROM (SELECT vehicle_id FROM permit_vehicle WHERE removed_date IS NULL GROUP BY vehicle_id HAVING COUNT(*) > 1)")
chk("P-11 payments with a zero total", "SELECT COUNT(*) FROM payment WHERE base_amount - discount_value + tax_amount <= 0")
chk("P-11 payments whose total differs from the approved transaction", """SELECT COUNT(*) FROM payment p JOIN payment_transaction t ON t.payment_id=p.payment_id AND t.txn_status='APPROVED' WHERE t.amount <> p.base_amount - p.discount_value + p.tax_amount""")
chk("P-11 cash-drawer payments that are not cash", "SELECT COUNT(*) FROM payment WHERE cash_drawer_session_id IS NOT NULL AND payment_method <> 'CASH'")
chk("P-17 parents without children (R23 view)", "SELECT COUNT(*) FROM v_missing_children")
chk("P-18 waiting-list rows for a plan that is not full", """SELECT COUNT(*) FROM waitlist w JOIN subscription_plan p ON p.subscription_plan_id=w.subscription_plan_id WHERE w.waitlist_status='WAITING'
   AND (SELECT COUNT(*) FROM monthly_permit m WHERE m.subscription_plan_id=p.subscription_plan_id AND m.permit_status='ACTIVE' AND m.end_date >= TRUNC(SYSDATE)) < p.max_permits""")
chk("P-20 sessions that start outside the lot's operating hours", """SELECT COUNT(*) FROM parking_session s JOIN parking_space sp ON sp.parking_space_id=s.parking_space_id JOIN parking_zone z ON z.parking_zone_id=sp.parking_zone_id
  JOIN parking_level lv ON lv.parking_level_id=z.parking_level_id JOIN operating_hours h ON h.parking_lot_id=lv.parking_lot_id
   AND h.weekday = MOD(TRUNC(s.entry_time) - TRUNC(s.entry_time, 'IW'), 7) + 1
  WHERE EXTRACT(HOUR FROM s.entry_time)*60 + EXTRACT(MINUTE FROM s.entry_time) NOT BETWEEN h.open_minute AND h.close_minute""")
chk("tickets, sessions: every session has one ticket", "SELECT COUNT(*) FROM parking_session s WHERE NOT EXISTS (SELECT 1 FROM ticket t WHERE t.parking_session_id=s.parking_session_id)")
chk("every session payment is made before the exit and after the entry (pay first, then drive out)", """SELECT COUNT(*) FROM payment p JOIN parking_session s ON s.parking_session_id=p.parking_session_id WHERE s.exit_time IS NOT NULL AND (p.created_at > s.exit_time OR p.created_at < s.entry_time)""")
chk("every payment's tax_amount equals ROUND((base - discount) x its TAX rate / 100, 2) (the deliberate cache can not drift)", """SELECT COUNT(*) FROM payment p JOIN tax t ON t.tax_id=p.tax_id WHERE p.tax_amount <> ROUND((p.base_amount - p.discount_value) * t.tax_rate / 100, 2)""")
chk("every transaction attempt amount equals the total of its payment", """SELECT COUNT(*) FROM payment_transaction x JOIN payment p ON p.payment_id=x.payment_id WHERE x.amount <> p.base_amount - p.discount_value + p.tax_amount""")
chk("every reservation payment precedes its session", """SELECT COUNT(*) FROM parking_session s JOIN payment p ON p.reservation_id=s.reservation_id WHERE p.created_at > s.entry_time""")

# report 16 must split the lots (some above, some below 40%)
cur.execute("""WITH cap AS (SELECT lv.parking_lot_id, COUNT(*) spaces FROM parking_level lv JOIN parking_zone z ON z.parking_level_id=lv.parking_level_id JOIN parking_space sp ON sp.parking_zone_id=z.parking_zone_id GROUP BY lv.parking_lot_id),
 occ AS (SELECT lv.parking_lot_id, SUM(GREATEST(0,(LEAST(CAST(NVL(s.exit_time,SYSTIMESTAMP) AS DATE),SYSDATE)-GREATEST(CAST(s.entry_time AS DATE),SYSDATE-30))*1440)) m
   FROM parking_session s JOIN parking_space sp ON sp.parking_space_id=s.parking_space_id JOIN parking_zone z ON z.parking_zone_id=sp.parking_zone_id JOIN parking_level lv ON lv.parking_level_id=z.parking_level_id
   WHERE NVL(s.exit_time,SYSTIMESTAMP) >= SYSDATE-30 GROUP BY lv.parking_lot_id)
 SELECT c.parking_lot_id, ROUND(100*NVL(o.m,0)/(c.spaces*30*1440),1) FROM cap c LEFT JOIN occ o ON o.parking_lot_id=c.parking_lot_id ORDER BY 1""")
occ = cur.fetchall()
above = sum(1 for _, p in occ if p >= 40)
ok = 0 < above < len(occ)
bad += not ok
print(("ok   " if ok else "FAIL ") + f"report 16 splits the lots: occupancy {[(a, float(b)) for a, b in occ]}")
print("RESULT:", "all data checks passed" if not bad else f"{bad} check(s) FAILED")
sys.exit(1 if bad else 0)
