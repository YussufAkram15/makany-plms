#!/bin/bash
# Rebuild the whole PLMS schema from scratch: drop, tables, constraints, indexes, triggers, sample data, then the bonus (audit, views, roles) and the demo users.
cd "$(dirname "$0")/.."
LOGDIR="${LOGDIR:-/tmp/plms-logs}"; mkdir -p "$LOGDIR"; export LOGDIR
SQLCL="${SQLCL:-$HOME/tools/sqlcl_x/sqlcl/bin/sql}"
S="$PWD/sql"; B="$PWD/../bonus/sql"; ROOT="$PWD/../../.."
./build/run.sh "$S/90_drop_all.sql" "$S/01_create_tables.sql" "$S/02_constraints.sql" "$S/03_indexes.sql" "$S/04_triggers.sql" "$S/05_sample_data.sql" "$B/11_exit_fee.sql" "$B/06_audit.sql" "$B/07_views.sql" "$B/07b_manager_views.sql" "$B/08_roles.sql" "$B/13_lot_map.sql" "$B/12_kiosk.sql" "$B/14_optimizer_stats.sql" "$@"
# demo users and public synonyms run as SYSTEM, with the demo password from .env (never written into a file)
SP=$(grep '^ORACLE_PWD' "$ROOT/.env" | cut -d= -f2); DP=$(grep '^DEMO_PWD' "$ROOT/.env" | cut -d= -f2); KP=$(grep '^KIOSK_PWD' "$ROOT/.env" | cut -d= -f2)
F09="$B/09_users_synonyms.sql"; command -v cygpath >/dev/null 2>&1 && F09="$(cygpath -m "$F09")"       # Windows paths for SQLcl under Git Bash
( echo "SET DEFINE ON"; echo "DEFINE demo_pwd = $DP"; echo "DEFINE kiosk_pwd = $KP"; echo "WHENEVER SQLERROR CONTINUE"; echo "@\"$F09\""; echo "EXIT" ) | "$SQLCL" -S system/"$SP"@localhost:1521/FREEPDB1 > "$LOGDIR/09_users.log" 2>&1
echo "09_users_synonyms.sql: $(grep -cE '^ORA-' "$LOGDIR/09_users.log") error line(s) (ORA-01918 for DROP USER on a first run is fine)"
