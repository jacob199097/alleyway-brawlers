#!/usr/bin/env bash
# Runs a check that is a script of its own (--script: export_golden.gd, sim.gd, forecast_test.gd), and fails it if it logged a script error:
# Godot answers 0 even when a file the check loads didn't compile.
#   bash godot/tests/rules_check.sh <godot> <script> [-- its own arguments]
godot="$1"; script="$2"; shift 2
log="$(mktemp)"
code=0; timeout 300 "$godot" --headless --path "$(dirname "$0")/.." --script "res://tests/$script" "$@" > "$log" 2>&1 < /dev/null || code=$?
cat "$log"
if [ "$code" -eq 0 ] && grep -q "SCRIPT ERROR" "$log"; then
  echo "::error::$script logged script errors (see above)"; code=1
fi
rm -f "$log"
exit "$code"
