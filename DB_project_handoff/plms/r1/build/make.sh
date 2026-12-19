#!/bin/bash
# Two-pass build: render, read heading page numbers, rebuild, render again.
set -e
B="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d)
node $B/build.js $T >/dev/null
f=$(ls $T/*.docx)
(cd $T && soffice --headless --convert-to pdf "$f" >/dev/null 2>&1)
python3 -I $B/pages.py "${f%.docx}.pdf" $B/config.json
node $B/build.js $T >/dev/null
(cd $T && soffice --headless --convert-to pdf "$f" >/dev/null 2>&1)
python3 -I $B/pages.py "${f%.docx}.pdf" $B/config.json --check
zip -d "$f" '*/' >/dev/null 2>&1 || true
cp "$f" "${f%.docx}.pdf" "$B/.."/
echo "$T"
