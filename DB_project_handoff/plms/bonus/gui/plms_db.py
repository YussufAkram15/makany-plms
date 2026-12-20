"""PLMS GUI data layer (python-oracledb).  All DML of the GUI goes through here, so it can be tested without a window.
Privileges are decided by Oracle roles, not by this code: a user without a privilege gets Oracle's own error (ORA-01031, ORA-00942, ORA-41900), which the GUI shows.
Who is signed in is decided by the database too: pkg_plms.login checks the password inside Oracle and sets the secure context that the secured views and the audit trail read."""
import datetime as dt
import json
import os
import re
from decimal import Decimal, InvalidOperation

import oracledb

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "..", "..", "r2", "model.json")
SCHEMA = "PARKING"
CORE = ["PARKING_LOT", "PARKING_SPACE", "VEHICLE", "CUSTOMER", "PARKING_SESSION", "RESERVATION", "MONTHLY_PERMIT", "PAYMENT"]
# NOT NULL timestamp columns that mean "when this happened": left empty in the form, they are filled with the current time
AUTO_NOW = {"created_at", "booked_at", "issued_at", "requested_at", "sent_at", "added_at", "reported_at", "refunded_at", "override_time", "event_time", "changed_at",
            "occurred_at", "collected_at", "opened_at", "attempt_time", "entry_time", "visit_time"}

# Which Oracle user a job role connects as, and which screens it gets: (table, relation the screen reads and writes).
# A lot manager works on scoped views (MGR_*), never on the base tables of a lot.
ROLE_USER = {"ADMIN": "DEMO_ADMIN", "MANAGER": "DEMO_MANAGER", "ANALYST": "DEMO_ANALYST", "CASHIER": "DEMO_CASHIER", "ATTENDANT": "DEMO_FLOOR", "VALET": "DEMO_FLOOR",
             "ENFORCEMENT": "DEMO_ENFORCE", "TECHNICIAN": "DEMO_MAINT", "FINANCE": "DEMO_FINANCE"}
SCREENS = {
    "DEMO_ADMIN": [(t, t) for t in CORE],
    "DEMO_MANAGER": [("PARKING_LOT", "MGR_PARKING_LOT"), ("PARKING_SPACE", "MGR_PARKING_SPACE"), ("EMPLOYEE", "MGR_EMPLOYEE"), ("TARIFF", "MGR_TARIFF"), ("TARIFF_RULE", "MGR_TARIFF_RULE")],
    "DEMO_CASHIER": [("PARKING_SESSION", "PARKING_SESSION"), ("PAYMENT", "PAYMENT"), ("CASH_DRAWER_SESSION", "CASH_DRAWER_SESSION")],
    "DEMO_ENFORCE": [("VIOLATION", "VIOLATION"), ("BLACKLIST", "BLACKLIST"), ("INCIDENT", "INCIDENT")],
    "DEMO_MAINT": [("MAINTENANCE_TASK", "MAINTENANCE_TASK"), ("MAINTENANCE_LOG", "MAINTENANCE_LOG")],
    "DEMO_FINANCE": [("PAYMENT", "PAYMENT"), ("REFUND", "REFUND"), ("INVOICE", "INVOICE"), ("EXCHANGE_RATE", "EXCHANGE_RATE")],
    "DEMO_FLOOR": [("TICKET", "TICKET"), ("VALET_REQUEST", "VALET_REQUEST"), ("GATE_OVERRIDE", "GATE_OVERRIDE"), ("LOST_TICKET_REPORT", "LOST_TICKET_REPORT")],
    "DEMO_ANALYST": [],
}
# Live lot map (bonus/sql/13_lot_map.sql): which view each Oracle user's map reads. The manager's view is lot-scoped and has no plates.
MAP_VIEWS = {"DEMO_ADMIN": "v_lot_map", "DEMO_CASHIER": "v_lot_map", "DEMO_FLOOR": "v_lot_map", "DEMO_MANAGER": "v_mgr_lot_map"}
READ_ONLY_VIEWS = {"DEMO_FLOOR": ["v_session_state"],
                   "DEMO_ANALYST": ["v_report_occupancy_now", "v_report_revenue_monthly", "v_report_refunds", "v_report_unpaid_violations", "v_capacity"],
                   "DEMO_CUSTOMER": ["v_my_reservations", "v_my_permits", "v_my_sessions"]}


def load_model():
    m = json.load(open(MODEL))
    return {e["name"]: e for e in m["entities"]}


class InputProblem(ValueError):
    """A value typed in the form that cannot be used; the message is meant for the person at the screen."""


class Db:
    def __init__(self, user, password, dsn="localhost:1521/FREEPDB1"):
        # the role users have no password: they are reached through proxy authentication from DEMO_LOGIN (the only demo user with a password)
        login_user = user if user.upper() == "DEMO_LOGIN" else f"DEMO_LOGIN[{user}]"
        self.con = oracledb.connect(user=login_user, password=password, dsn=dsn)
        self.user = user.upper()
        self.model = load_model()
        self.source = {}
        self.cache = {}
        self.priv_cache = {}

    def close(self):
        try:
            self.con.close()
        except Exception:
            pass

    def sign_in(self, username, password):
        """Sign the person in inside Oracle (pkg_plms.login checks the password and sets the secure context). Raises DatabaseError (ORA-20100) when wrong."""
        self.con.cursor().callproc(f"{SCHEMA}.PKG_PLMS.LOGIN", [username, password])

    def my_account(self):
        cur = self.con.cursor()
        cur.execute(f"SELECT user_account_id, employee_id, customer_id, job_role FROM {SCHEMA}.v_my_account")
        return cur.fetchone()

    def use_source(self, table, relation):
        self.source[table] = relation

    def rel(self, table):
        return f"{SCHEMA}.{self.source.get(table, table)}"

    # ----------------------------------------------------------------- table description
    def columns(self, table):
        rel = self.source.get(table, table)
        if (table, rel) not in self.cache:                # one dictionary query per screen, not one per call
            self.cache[(table, rel)] = self._columns(table)
        return self.cache[(table, rel)]

    def _columns(self, table):
        e = self.model[table]
        pks = [a["name"] for a in e["attributes"] if a["pk"]]
        out = []
        have = self.relation_columns(self.source.get(table, table))     # a scoped view may hold fewer columns than the table (MGR_EMPLOYEE has no national_id)
        for a in e["attributes"]:
            if have and a["name"].upper() not in have:
                continue
            identity = len(pks) == 1 and a["pk"] and not a["fk"] and a["type"].startswith("NUMBER")
            out.append(dict(name=a["name"], type=a["type"], pk=a["pk"], fk=a["fk"], not_null=a["not_null"] or a["pk"], default=a["default"], identity=identity))
        return out

    def relation_columns(self, relation):
        cur = self.con.cursor()
        cur.execute("SELECT column_name FROM all_tab_columns WHERE owner = :o AND table_name = :t", o=SCHEMA, t=relation.upper())
        return {r[0] for r in cur}

    def privileges(self, table):
        """What Oracle lets this user do on the screen's relation (INSERT / UPDATE / DELETE): the GUI greys out the buttons Oracle would refuse."""
        r = self.source.get(table, table).upper()
        if r not in self.priv_cache:                      # one data-dictionary lookup per screen (Elmasri §19.7.3)
            cur = self.con.cursor()
            cur.execute("""SELECT privilege FROM all_tab_privs WHERE table_schema = :o AND table_name = :t
                           UNION SELECT privilege FROM role_tab_privs WHERE owner = :o AND table_name = :t
                           UNION SELECT privilege FROM all_col_privs WHERE table_schema = :o AND table_name = :t""", o=SCHEMA, t=r)
            self.priv_cache[r] = {x[0] for x in cur}
        return self.priv_cache[r]

    def pk_columns(self, table):
        return [c["name"] for c in self.columns(table) if c["pk"]]

    # ----------------------------------------------------------------- conversion
    @staticmethod
    def to_python(text, typ):
        """Text typed in a form -> a Python value for the bind variable.  Empty text is NULL.  Raises InputProblem with a plain message."""
        if text is None:
            return None
        text = str(text).strip()
        if text == "":
            return None
        base = typ.split("(")[0]
        if base == "NUMBER":
            t = text.replace(" ", "")
            if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", t):           # 1,000 and 1,250,000.50: commas are thousands separators
                t = t.replace(",", "")
            elif re.fullmatch(r"[+-]?\d+,\d{1,2}", t):                       # 2,5: a decimal comma
                t = t.replace(",", ".")
            elif "," in t:
                raise InputProblem(f"'{text}' is not a number (write 1000.50: a point for decimals)")
            try:
                d = Decimal(t)
            except InvalidOperation:
                raise InputProblem(f"'{text}' is not a number")
            return int(d) if d == d.to_integral_value() and "." not in t else d
        if base == "DATE":
            try:
                return dt.datetime.strptime(text[:10], "%Y-%m-%d")
            except ValueError:
                raise InputProblem(f"'{text}' is not a date (use YYYY-MM-DD)")
        if base == "TIMESTAMP":
            for f in ("%Y-%m-%d %I:%M:%S %p", "%Y-%m-%d %I:%M %p", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):      # 12-hour (11:00 PM) first, 24-hour still accepted
                try:
                    return dt.datetime.strptime(text, f)
                except ValueError:
                    pass
            raise InputProblem(f"'{text}' is not a date and time (use YYYY-MM-DD h:mm AM/PM, e.g. 2026-12-19 2:30 PM)")
        return text

    @staticmethod
    def to_text(v):
        if v is None:
            return ""
        if isinstance(v, dt.datetime):
            if v.second or v.microsecond:
                return v.strftime("%Y-%m-%d %I:%M:%S %p")    # keep the seconds when there are some, so an update never cuts them
            return v.strftime("%Y-%m-%d %I:%M %p") if (v.hour or v.minute) else v.strftime("%Y-%m-%d")
        return str(v)

    # ----------------------------------------------------------------- DML
    def list_rows(self, table, limit=300):
        cols = self.columns(table)
        pk = self.pk_columns(table)
        cur = self.con.cursor()
        cur.arraysize = max(100, int(limit))
        cur.execute(f"SELECT {', '.join(c['name'] for c in cols)} FROM {self.rel(table)} ORDER BY {', '.join(pk)} DESC FETCH FIRST :lim ROWS ONLY", lim=int(limit))
        return [c["name"] for c in cols], cur.fetchall()

    def insert(self, table, values):
        """values: {column: text}.  Identity keys and empty columns with a DEFAULT are left out, so Oracle uses the DEFAULT."""
        cols = {c["name"]: c for c in self.columns(table)}
        use = {}
        for name, text in values.items():
            c = cols[name]
            if c["identity"] and not str(text or "").strip():
                continue
            v = self.to_python(text, c["type"])
            if v is None and c["default"] is not None:
                continue
            if v is None and name in AUTO_NOW and c["not_null"]:
                v = dt.datetime.now().replace(microsecond=0)
            use[name] = v
        sql = f"INSERT INTO {self.rel(table)} ({', '.join(use)}) VALUES ({', '.join(':' + n for n in use)})"
        cur = self.con.cursor()
        cur.execute(sql, use)
        self.con.commit()
        return cur.rowcount

    def update(self, table, key, values, original=None):
        """key: {pk column: text}; values: {column: text}.  Only the columns whose text differs from `original` (the row as it was shown) are sent,
        so a harmless edit does not re-run the rules on columns nobody touched."""
        cols = {c["name"]: c for c in self.columns(table)}
        changed = {n: t for n, t in values.items() if not cols[n]["pk"] and (original is None or str(t or "").strip() != str(original.get(n, "") or "").strip())}
        if not changed:
            return 0
        sets = {n: self.to_python(t, cols[n]["type"]) for n, t in changed.items()}
        where = {n: self.to_python(t, cols[n]["type"]) for n, t in key.items()}
        sql = (f"UPDATE {self.rel(table)} SET {', '.join(f'{n} = :s_{n}' for n in sets)} "
               f"WHERE {' AND '.join(f'{n} = :k_{n}' for n in where)}")
        binds = {**{f"s_{n}": v for n, v in sets.items()}, **{f"k_{n}": v for n, v in where.items()}}
        cur = self.con.cursor()
        cur.execute(sql, binds)
        self.con.commit()
        return cur.rowcount

    def delete(self, table, key):
        cols = {c["name"]: c for c in self.columns(table)}
        where = {n: self.to_python(t, cols[n]["type"]) for n, t in key.items()}
        sql = f"DELETE FROM {self.rel(table)} WHERE {' AND '.join(f'{n} = :k_{n}' for n in where)}"
        cur = self.con.cursor()
        cur.execute(sql, {f"k_{n}": v for n, v in where.items()})
        self.con.commit()
        return cur.rowcount

    def rollback(self):
        self.con.rollback()

    # ----------------------------------------------------------------- read-only screens (customer's own rows, analyst's report views)
    def view_rows(self, view):
        cur = self.con.cursor()
        cur.arraysize = 200
        cur.execute(f"SELECT * FROM {SCHEMA}.{view}")
        return [d[0].lower() for d in cur.description], cur.fetchall()

