#!/usr/bin/env bash
# The gate. Not a dashboard — the exit code IS the merge decision.
cd "$(dirname "$0")"
python3 run_ladder.py "$@"
code=$?
echo
if [ $code -ne 0 ]; then
  echo -e "  \033[31m\033[1m🚫 EVAL GATE: FAILED — merge blocked\033[0m"
else
  echo -e "  \033[32m\033[1m✅ EVAL GATE: PASSED — safe to merge\033[0m"
fi
echo
exit $code
