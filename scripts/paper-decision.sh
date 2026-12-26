#!/usr/bin/env bash
# Une décision fictive par Claude Code, avec les seuls outils utiles du labo.
# Échoue si aucune décision n'a été enregistrée, pour qu'un planificateur réessaie.
set -euo pipefail
cd "$(dirname "$0")/.."

status() { uv run --no-sync trader --json paper status; }
field() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

before=$(status)
[ "$(field "d['stopped_at'] is None" <<<"$before")" = True ] || { echo "Aucun compte actif." >&2; exit 0; }

prefix=mcp__agent-trader__
claude -p "Prends la décision en direct de cette semaine pour le compte fictif, avec le labo Agent Trader." \
  --strict-mcp-config --mcp-config .mcp.json --tools Skill \
  --allowedTools "Skill(agent-trader)" ${prefix}lab_status ${prefix}sync_data ${prefix}read_journal \
  ${prefix}analyze_market ${prefix}paper_status ${prefix}paper_decide \
  --max-budget-usd "${PAPER_BUDGET_USD:-0.5}" --no-session-persistence "$@" </dev/null

after=$(status)
[ "$(field "len(d['decisions'])" <<<"$after")" -gt "$(field "len(d['decisions'])" <<<"$before")" ] ||
  { echo "Aucune décision enregistrée." >&2; exit 1; }
