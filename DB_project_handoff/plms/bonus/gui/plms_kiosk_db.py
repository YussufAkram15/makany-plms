"""Data layer of the kiosk: a connection as the restricted Oracle user DEMO_KIOSK through its own gateway KIOSK_GATE, and the three calls the kiosk may make."""
import oracledb

SCHEMA = "PARKING"


class KioskDb:
    def __init__(self, password, dsn="localhost:1521/FREEPDB1"):
        # DEMO_KIOSK has no password: it is reached through its own gateway user KIOSK_GATE (not through the staff gateway DEMO_LOGIN)
        self.con = oracledb.connect(user="KIOSK_GATE[DEMO_KIOSK]", password=password, dsn=dsn)

    def close(self):
        try:
            self.con.close()
        except Exception:
            pass

    def rollback(self):
        self.con.rollback()

    def kiosks(self):
        cur = self.con.cursor()
        cur.execute(f"SELECT kiosk_id, lot_name, accepts_cash, accepts_card FROM {SCHEMA}.v_kiosks ORDER BY lot_name, kiosk_id")
        return cur.fetchall()

    def kiosk_quote(self, plate):
        """The stay of the car with this plate and what it owes now. Raises DatabaseError (ORA-20130) with a plain message when no car matches."""
        cur = self.con.cursor()
        out = [cur.var(str), cur.var(oracledb.DB_TYPE_TIMESTAMP), cur.var(oracledb.NUMBER), cur.var(str),
               cur.var(oracledb.NUMBER), cur.var(str), cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER)]
        cur.callproc(f"{SCHEMA}.PKG_KIOSK.QUOTE", [plate] + out)
        keys = ["lot", "entry", "minutes", "currency", "fee", "tax_name", "tax_rate", "tax", "total"]
        return dict(zip(keys, (o.getvalue() for o in out)))

    def kiosk_pay(self, plate, kiosk_id, method, expected_total):
        cur = self.con.cursor()
        pid, tot = cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER)
        cur.callproc(f"{SCHEMA}.PKG_KIOSK.PAY", [plate, kiosk_id, method, expected_total, pid, tot])
        return pid.getvalue(), tot.getvalue()
