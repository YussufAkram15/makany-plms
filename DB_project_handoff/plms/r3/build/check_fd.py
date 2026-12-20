# -*- coding: utf-8 -*-
"""Normalization helper (R3 section 6): lists FUNCTIONAL DEPENDENCY CANDIDATES found in the live data, table by table.
A dependency seen in a sample is only a candidate (Lecture 6 p17-p22: an FD comes from the meaning of the columns); this script finds the places where a person
must ask "does it hold by meaning?".  It reports, for each table:
  - partial candidates: a non-key column determined by a proper part of a composite primary key;
  - transitive candidates: a non-key column A (repeated values) that determines another non-key column B in every row.
Run:  .venv/bin/python r3/build/check_fd.py [outfile]      (read only: SELECT)"""
import json, os, sys, itertools
from collections import defaultdict
import oracledb
oracledb.defaults.fetch_decimals = True
HERE = os.path.dirname(os.path.abspath(__file__)); PLMS = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(os.path.dirname(PLMS))
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
cur = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"]).cursor()
M = {e["name"]: e for e in json.load(open(os.path.join(PLMS, "r2", "model.json")))["entities"]}
out = open(sys.argv[1], "w", encoding="utf-8") if len(sys.argv) > 1 else sys.stdout
def P(*a): print(*a, file=out)
cur.execute("SELECT uc.table_name, uc.constraint_name, LISTAGG(ucc.column_name, ',') WITHIN GROUP (ORDER BY ucc.position) FROM user_constraints uc JOIN user_cons_columns ucc ON ucc.constraint_name = uc.constraint_name WHERE uc.constraint_type = 'U' GROUP BY uc.table_name, uc.constraint_name")
uniq = defaultdict(list)
for t, _, cols in cur.fetchall(): uniq[t].append(set(cols.split(",")))
total_partial = total_trans = 0
for name in sorted(M):
    attrs = [a["name"] for a in M[name]["attributes"]]; pk = [a["name"] for a in M[name]["attributes"] if a["pk"]]
    cur.execute(f"SELECT {', '.join(attrs)} FROM {name}"); rows = cur.fetchall()
    if len(rows) < 8: P(f"## {name}: {len(rows)} rows (too few to test)"); continue
    idx = {a: i for i, a in enumerate(attrs)}
    keys = [set(pk)] + uniq.get(name, [])
    keycols = set().union(*keys)
    nonkey = [a for a in attrs if a not in keycols]
    findings = []
    # partial: composite PK, proper subset -> non-key column
    if len(pk) > 1:
        for r_ in range(1, len(pk)):
            for sub in itertools.combinations(pk, r_):
                grp = defaultdict(set)
                for row in rows: grp[tuple(row[idx[c]] for c in sub)].add(tuple(row[idx[b]] for b in nonkey))
                # per non-key column
                for b in nonkey:
                    g2 = defaultdict(set); sizes = defaultdict(int)
                    for row in rows:
                        k = tuple(row[idx[c]] for c in sub); g2[k].add(row[idx[b]]); sizes[k] += 1
                    rep = [k for k, n in sizes.items() if n > 1]
                    if len(rep) >= 3 and all(len(v) == 1 for v in g2.values()) and len({row[idx[b]] for row in rows}) > 1:
                        findings.append(f"  PARTIAL?   {','.join(sub)} -> {b}   ({len(rep)} repeated groups)"); total_partial += 1
    # transitive: non-key A -> non-key B
    for a in nonkey:
        g = defaultdict(list)
        for row in rows:
            if row[idx[a]] is not None: g[row[idx[a]]].append(row)
        rep = {k: v for k, v in g.items() if len(v) > 1}
        if len(rep) < 3 or sum(len(v) for v in rep.values()) < 0.2 * len(rows): continue
        for b in nonkey:
            if b == a: continue
            if len({row[idx[b]] for row in rows}) < 2: continue
            if all(len({row[idx[b]] for row in v}) == 1 for v in rep.values()):
                findings.append(f"  TRANSITIVE? {a} -> {b}   ({len(rep)} repeated values of {a}, {sum(len(v) for v in rep.values())} rows)"); total_trans += 1
    P(f"## {name}: {len(rows)} rows, key {','.join(pk)}" + (f", unique {[sorted(u) for u in uniq.get(name, [])]}" if uniq.get(name) else ""))
    for f in findings: P(f)
P(f"\nTOTAL candidates: partial {total_partial}, transitive {total_trans}")
