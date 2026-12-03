#!/bin/sh
# Claude Pro quota is shared with interactive Claude Code use: run this while idle (e.g. overnight).
# Resumable: rerun after a quota reset and it picks up where it stopped.
cd "$(dirname "$0")/.."
uv run acuity eval claude:haiku --variant clean --workers 2
uv run acuity eval claude:sonnet --variant clean --workers 2
