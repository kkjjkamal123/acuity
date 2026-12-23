#!/bin/sh
# Judge's one-command check, no API keys or model calls needed:
# tests -> from-scratch rebuild compared with the committed tasks (task set, answers, data, image bytes) -> analysis + report
# re-graded from the committed raw model replies. Logs land in evidence/.
set -eu
mkdir -p evidence
# Log first, then print: piping into tee would hide a failing exit code from `set -e`.
logged() { log=$1; shift; "$@" > "$log" && s=0 || s=$?; cat "$log"; return $s; }
logged evidence/pytest.log uv run pytest -q
start=$(date +%s)
uv run acuity generate --out /tmp/acuity_rebuild > evidence/generate.log
echo "generation took $(( $(date +%s) - start )) s" | tee -a evidence/generate.log
logged evidence/rebuild_check.log uv run python scripts/compare_rebuild.py out /tmp/acuity_rebuild
logged evidence/analyze.log uv run acuity analyze
uv run acuity report
echo "OK: open report/index.html"
