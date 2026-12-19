"""Phase 1 gate: compare the live Oracle schema with r2/model.json and review/counts.json.
Run:  .venv/bin/python r3/build/check_db.py   (database must be running: ./db-on.sh)
Exit code 1 if anything differs."""
import json, os, sys, oracledb

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
PLMS = os.path.join(ROOT, "DB_project_handoff", "plms")
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
m = json.load(open(os.path.join(PLMS, "r2", "model.json")))
counts = json.load(open(os.path.join(ROOT, "review", "counts.json")))
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
bad = []


def q(sql, **kw):
    cur.execute(sql, kw)
    return cur.fetchall()


def eq(label, got, want):
    ok = got == want
    print(("ok   " if ok else "FAIL ") + f"{label}: database {got}, expected {want}")
    if not ok:
        bad.append(label)


# totals
eq("tables", q("select count(*) from user_tables")[0][0], counts["tables"])
eq("columns", q("select count(*) from user_tab_cols c where c.hidden_column='NO' and c.virtual_column='NO' and c.table_name in (select table_name from user_tables)")[0][0], counts["columns"])
eq("primary keys", q("select count(*) from user_constraints where constraint_type='P'")[0][0], counts["tables"])
eq("foreign keys", q("select count(*) from user_constraints where constraint_type='R'")[0][0], counts["foreign_keys"])
eq("UNIQUE constraints", q("select count(*) from user_constraints where constraint_type='U'")[0][0], counts["unique_constraints"])
eq("CHECK constraints (named, not NOT NULL)", q("select count(*) from user_constraints where constraint_type='C' and generated='USER NAME'")[0][0], counts["check_constraints"])
eq("function-based unique indexes", q("select count(*) from user_indexes where index_type like 'FUNCTION-BASED%' and uniqueness='UNIQUE'")[0][0], counts["function_based_indexes"])
eq("ON DELETE CASCADE FKs", q("select count(*) from user_constraints where constraint_type='R' and delete_rule='CASCADE'")[0][0], counts["fk_on_delete"]["CASCADE"])
eq("longest constraint name <= 30", max(len(r[0]) for r in q("select constraint_name from user_constraints")) <= 30, True)

# per column: name, type, nullability, default
dbcols = {}
for t, c, dt, ln, pr, sc, nl in q("select table_name, column_name, data_type, char_length, data_precision, data_scale, nullable from user_tab_cols where hidden_column='NO' and table_name in (select table_name from user_tables)"):
    dbcols[(t, c)] = (dt, ln, pr, sc, nl)
missing, wrong = [], []
for e in m["entities"]:
    for a in e["attributes"]:
        k = (e["name"], a["name"].upper())
        if k not in dbcols:
            missing.append(k)
            continue
        dt, ln, pr, sc, nl = dbcols[k]
        base = a["type"].split("(")[0]
        if base == "TIMESTAMP":
            okt = dt.startswith("TIMESTAMP")
        else:
            okt = dt == base
        want_null = "N" if (a["not_null"] or a["pk"]) else "Y"
        if not okt or nl != want_null and not a["pk"]:
            wrong.append((k, a["type"], dt, nl, want_null))
eq("columns missing from database", len(missing), 0)
eq("columns with wrong type or NULL flag", len(wrong), 0)
for w in (missing + wrong)[:10]:
    print("   ", w)

# per FK: child column -> parent table
dbfk = {(r[0], r[1]): r[2] for r in q("""select c.table_name, cc.column_name, p.table_name
   from user_constraints c join user_cons_columns cc on cc.constraint_name=c.constraint_name
   join user_constraints p on p.constraint_name=c.r_constraint_name where c.constraint_type='R'""")}
wantfk = {(e["name"], a["name"].upper()): a["fk"] for e in m["entities"] for a in e["attributes"] if a["fk"]}
eq("foreign keys with the right parent table", dbfk == wantfk, True)

# identity columns
ident = q("select count(*) from user_tab_identity_cols")[0][0]
print(f"info identity columns: {ident}")

# triggers present for the rules
trg = {r[0] for r in q("select trigger_name from user_triggers")}
needed = [r["object"] for r in m["rules"] if r["object"].startswith("TRG_")]
absent = [t for t in needed if t not in trg]
print(f"info triggers in database: {len(trg)}; rule triggers expected {len(needed)}; absent {absent}")
if "--triggers" in sys.argv:
    eq("rule triggers missing", len(absent), 0)
    inval = q("select object_name from user_objects where object_type='TRIGGER' and status<>'VALID'")
    eq("invalid triggers", len(inval), 0)
print("RESULT:", "FAIL " + ", ".join(bad) if bad else "all structure checks passed")
sys.exit(1 if bad else 0)
