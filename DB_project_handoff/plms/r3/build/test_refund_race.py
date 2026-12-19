"""Gate: two sessions refunding the same payment at once (rule R04).  The second insert must wait for the first and then be refused (ORA-20004).
Adds one refund row in each session (never committed by the first until the check) and removes everything it added.  Run: .venv/bin/python r3/build/test_refund_race.py"""
import datetime as dt, os, sys, threading, time
import oracledb
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
def con(): return oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
A, B = con(), con()
ca = A.cursor()
base = ca.execute("SELECT NVL(MAX(audit_log_id),0) FROM audit_log").fetchone()[0]
pid, total = ca.execute("SELECT payment_id, base_amount - discount_value + tax_amount FROM payment WHERE payment_id NOT IN (SELECT payment_id FROM refund) AND ROWNUM = 1").fetchone()
emp = ca.execute("SELECT employee_id FROM employee WHERE ROWNUM = 1").fetchone()[0]
now = dt.datetime.now().replace(microsecond=0)
part = round(float(total) * 0.6, 2)                         # two refunds of 60% each: together more than the payment
sql = "INSERT INTO refund (payment_id, employee_id, refund_amount, reason, refunded_at) VALUES (:p, :e, :a, 'race test', :t)"
res = {}
try:
    ca.execute(sql, p=pid, e=emp, a=part, t=now)            # first session, not committed yet
    def second():
        try:
            B.cursor().execute(sql, p=pid, e=emp, a=part, t=now); B.commit(); res["b"] = "inserted"
        except oracledb.DatabaseError as x:
            res["b"] = str(x).split("\n")[0]
    t = threading.Thread(target=second); t.start(); time.sleep(3)
    waited = t.is_alive()
    A.commit(); t.join(30)
finally:
    for c in (A, B):
        c.rollback(); c.cursor().execute("DELETE FROM refund WHERE reason = 'race test'"); c.commit()
    ca.execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=base); A.commit()
ok = waited and "ORA-20004" in res.get("b", "")
print(f"{'PASS' if ok else 'FAIL'}  the second refund waited for the first: {waited}; then: {res.get('b')}")
sys.exit(0 if ok else 1)
