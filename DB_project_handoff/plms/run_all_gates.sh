#!/bin/bash
# Run every check of the project, in order, and print one line each.  The database must be running (./db-on.sh).  The tests restore what they change and remove the audit rows they cause; sign-ins update last_login_at (cosmetic).
cd "$(dirname "$0")/../.."
# the last result is kept in review/gates_last.txt (first line: when it ran), which the Claude status pane reads
exec > >(tee review/gates_last.txt) 2>&1
date '+# gates run %a %d %b %H:%M'
PY="${PY:-.venv/bin/python}"; P=DB_project_handoff/plms
run() { out=$($PY "$@" 2>&1); code=$?; echo "$([ $code -eq 0 ] && echo PASS || echo FAIL)  $(echo "$out" | tail -1 | cut -c1-120)   <- $1"; return $code; }
bad=0
run $P/r3/build/check_db.py --triggers || bad=$((bad+1))
run $P/r3/build/test_rules.py          || bad=$((bad+1))
run $P/r3/build/test_refund_race.py    || bad=$((bad+1))
run $P/r3/build/check_data.py          || bad=$((bad+1))
run $P/r4/build/check_joins.py         || bad=$((bad+1))
run $P/r4/build/verify_ra.py           || bad=$((bad+1))
run $P/bonus/build/test_fee.py         || bad=$((bad+1))
run $P/bonus/build/test_roles.py       || bad=$((bad+1))
run $P/bonus/build/test_gui_db.py      || bad=$((bad+1))
run $P/bonus/build/test_kiosk.py       || bad=$((bad+1))
run $P/bonus/build/test_lot_map.py     || bad=$((bad+1))
run $P/bonus/build/test_optimizer.py   || bad=$((bad+1))
run $P/bonus/build/test_qr_flow.py --live || bad=$((bad+1))
echo; [ $bad -eq 0 ] && echo "ALL GATES PASSED" || echo "$bad gate(s) FAILED"
exit $bad
