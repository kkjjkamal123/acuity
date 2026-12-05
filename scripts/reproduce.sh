#!/bin/sh
# Judge's one-command check, no API keys or model calls needed:
# tests -> from-scratch rebuild compared with the committed tasks (task set, answers, data, image bytes) -> analysis + report
# re-graded from the committed raw model replies. Logs land in evidence/.
set -eu
mkdir -p evidence
uv run pytest -q 2>&1 | tee evidence/pytest.log
start=$(date +%s)
uv run acuity generate --out /tmp/acuity_rebuild > evidence/generate.log
echo "generation took $(( $(date +%s) - start )) s" | tee -a evidence/generate.log
uv run python scripts/compare_rebuild.py out /tmp/acuity_rebuild | tee evidence/rebuild_check.log
uv run acuity analyze | tee evidence/analyze.log
uv run acuity report
echo "OK: open report/index.html"
