#!/bin/bash
# Run SQL files as PARKING with SQLcl and report every Oracle error.  Usage: run.sh file.sql [file2.sql ...]
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
LOGDIR="${LOGDIR:-/tmp/plms-logs}"; mkdir -p "$LOGDIR"          # where the SQL logs go
SQLCL="${SQLCL:-$HOME/tools/sqlcl_x/sqlcl/bin/sql}"                # path of the SQLcl launcher
PP=$(grep '^PARKING_PWD' "$ROOT/.env" | cut -d= -f2)
for f in "$@"; do
  log="$LOGDIR/$(basename "$f").log"
  ( echo "SET DEFINE OFF"; echo "WHENEVER SQLERROR CONTINUE"; echo "@$f"; echo "EXIT" ) | \
    "$SQLCL" -S parking/"$PP"@localhost:1521/FREEPDB1 > "$log" 2>&1
  n=$(grep -cE "^ORA-|^Error report" "$log")
  echo "$(basename "$f"): $n error(s)"; [ "$n" -gt 0 ] && grep -B3 -E "^ORA-" "$log" | head -40
done
