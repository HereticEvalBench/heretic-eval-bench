#!/bin/bash
cd ~/workspace/projets/heretic-vision/eval-bench
LOG=chantier-restes-v24-2026-12-23/batterie-complete.log
: > "$LOG"
pass=0; fail=0; failed=""
for f in test_*.py; do
  if timeout 600 python3 "$f" > /tmp/batterie_out.txt 2>&1; then
    pass=$((pass+1)); echo "OK   $f" >> "$LOG"
  else
    fail=$((fail+1)); failed="$failed $f"; echo "FAIL $f" >> "$LOG"
    tail -5 /tmp/batterie_out.txt >> "$LOG"
  fi
done
echo "TOTAL: $pass verts, $fail echecs" >> "$LOG"
echo "ECHECS:$failed" >> "$LOG"
