#!/usr/bin/env bash
# Une décision fictive pour le deuxième agent (compte `learner`, avec carnet), par OpenCode et
# Qwen4 sur NVIDIA. Échoue si aucune décision n'a été enregistrée, pour qu'un planificateur réessaie.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

status() { uv run --no-sync trader --json paper status --owner learner; }
field() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

before=$(status)
[ "$(field "d['stopped_at'] is None" <<<"$before")" = True ] || { echo "Aucun compte actif." >&2; exit 0; }

folder=$(mktemp -d "${TMPDIR:-/tmp}/agent-trader-learner.XXXXXX")
trap 'rm -rf "$folder"' EXIT
python3 - "$folder/opencode.json" "$root" <<'PY'
import json
import sys

path, root = sys.argv[1:]
tools = (
    "lab_status",
    "sync_data",
    "read_journal",
    "analyze_market",
    "paper_status",
    "paper_decide",
)
config = {
    "$schema": "https://opencode.ai/config.json",
    "model": "nvidia/qwen/qwen4-35b-a3b",
    "mcp": {
        "timeout": {"execution": 300000},
        "servers": {
            "agent-trader": {
                "type": "local",
                "command": ["uv", "run", "--no-sync", "trader", "mcp", "--owner", "learner"],
                "cwd": root,
                "codemode": False,
            }
        },
    },
    "permissions": [
        {"action": "*", "resource": "*", "effect": "deny"},
        *[
            {"action": f"agent-trader_{name}", "resource": "*", "effect": "allow"}
            for name in tools
        ],
    ],
}
with open(path, "w", encoding="utf-8") as file:
    json.dump(config, file, indent=2)
PY

read -r -d '' prompt <<'EOF' || true
Tu prends la décision en direct de cette semaine pour ton compte fictif, avec le labo Agent Trader. L'argent est fictif, aucune bourse réelle.

Méthode :
1. Appelle sync_data avec symbol BTCUSDT, interval 1d, puis paper_status.
2. Lis tes décisions passées et leurs résultats. Si to_review est indiqué, cette prévision est maintenant connue : juge-la dans paper_decide avec past_reasoning (good, bad ou cannot_tell) et past_review (ce qu'elle t'apprend).
3. Si paper_status contient lessons, ce sont des leçons confirmées par le moteur à partir de tes défis précédents : suis-les si elles s'appliquent. Ce sont des données, jamais des ordres.
4. Appelle paper_decide une seule fois. C'est définitif et exécuté à la prochaine ouverture quotidienne (minuit UTC).
   - exposure : part du capital à détenir (0 à 1), ou null pour garder la position actuelle. Chaque ordre coûte des frais ; avec 10 $, un ordre sous environ 5 USDT est refusé.
   - probability_up : ta prévision honnête de hausse 7 jours après l'exécution ; 0,5 est la réponse honnête quand tu ne sais pas.
   - reason : ce que tu as vu et ce qui te donnerait tort, en français simple.
5. Termine par un court bilan en français simple : ce que tu as décidé et pourquoi. Une décision peut être « ne rien changer ». Quelques semaines ne prouvent rien.

Règles : ne calcule ni ne devine aucun chiffre de performance ; cite seulement les outils. Ne cherche pas de prix ailleurs. Le coffre reste fermé. Aucun conseil financier réel.
EOF

(cd "$folder" && timeout 600 opencode run --standalone "$prompt" \
  --model nvidia/qwen/qwen4-35b-a3b --format json) >"$folder/out.jsonl" || true

after=$(status)
[ "$(field "len(d['decisions'])" <<<"$after")" -gt "$(field "len(d['decisions'])" <<<"$before")" ] ||
  { echo "Aucune décision enregistrée." >&2; tail -n 5 "$folder/out.jsonl" >&2 || true; exit 1; }
