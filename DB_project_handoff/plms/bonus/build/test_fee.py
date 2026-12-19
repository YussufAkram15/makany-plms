"""Bonus gate: FN_EXIT_FEE (FR-70) reproduces every stored session payment.  Run:  .venv/bin/python bonus/build/test_fee.py"""
import os, sys, oracledb
env = dict(l.rstrip("\n").split("=", 1) for l in open(__import__("pathlib").Path(__file__).resolve().parents[4] / ".env") if "=" in l)
cur = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"]).cursor()
cur.execute("""select count(*), sum(case when abs(fn_exit_fee(s.parking_session_id) - p.base_amount) <= 0.011 then 1 else 0 end)
   from payment p join parking_session s on s.parking_session_id = p.parking_session_id where s.exit_time is not null""")
n, ok = cur.fetchone()
print(f"fn_exit_fee equals the stored base_amount for {ok} of {n} session payments")
cur.execute("select fn_exit_fee(s.parking_session_id) from parking_session s where s.monthly_permit_id is not null and s.exit_time is not null fetch first 1 rows only")
perm = cur.fetchone()[0]
print("a permit stay owes nothing:", perm == 0)
# BR-15 (round 3): a reservation stay's outside minutes are ONE stay (the band follows their total), judged at the real time of each part
sid = cur.execute("select s.parking_session_id from parking_session s where s.monthly_permit_id is null and s.reservation_id is null and s.exit_time is not null order by 1 fetch first 1 rows only").fetchone()[0]
T = lambda x: f"TIMESTAMP '{x}'"
def one(sql):
    cur.execute(sql); return float(cur.fetchone()[0])
# Sunday 2026-12-13: the peak 16:00-19:00 (+20%).  Booked 12:00-15:30, left at 16:30: the overstay 15:30-16:30 half inside the peak.
real = one(f"select fn_outside_fee({sid}, {T('2026-12-13 12:00:00')}, {T('2026-12-13 12:00:00')}, {T('2026-12-13 15:30:00')}, {T('2026-12-13 16:30:00')}) from dual")
at_overstay = one(f"select fn_stay_fee({sid}, {T('2026-12-13 15:30:00')}, {T('2026-12-13 16:30:00')}) from dual")
at_entry = one(f"select fn_stay_fee({sid}, {T('2026-12-13 12:00:00')}, {T('2026-12-13 13:00:00')}) from dual")
t1 = abs(real - at_overstay) < 0.001 and real > at_entry + 0.001
print(f"overstay is priced at its real time (peak): {real:.2f} = {at_overstay:.2f}, not the entry-clock {at_entry:.2f}: {t1}")
# early 11:00-11:30 plus overstay 13:00-13:45, all off-peak: one stay of 75 minutes
two = one(f"select fn_outside_fee({sid}, {T('2026-12-13 11:00:00')}, {T('2026-12-13 11:30:00')}, {T('2026-12-13 13:00:00')}, {T('2026-12-13 13:45:00')}) from dual")
one75 = one(f"select fn_stay_fee({sid}, {T('2026-12-13 11:00:00')}, {T('2026-12-13 12:15:00')}) from dual")
t2 = abs(two - one75) < 0.001 and two > 0
print(f"early arrival plus overstay is one stay of the total length: {two:.2f} = {one75:.2f}: {t2}")
none = one(f"select fn_outside_fee({sid}, {T('2026-12-13 12:00:00')}, {T('2026-12-13 12:00:00')}, {T('2026-12-13 15:30:00')}, {T('2026-12-13 14:00:00')}) from dual")
print("a stay inside its booked window owes nothing:", none == 0)
sys.exit(0 if ok == n and perm == 0 and t1 and t2 and none == 0 else 1)
