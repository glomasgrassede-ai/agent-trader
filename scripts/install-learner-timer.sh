#!/usr/bin/env bash
# Programme la décision fictive hebdomadaire du deuxième agent (compte `learner`), avec OpenCode et
# Qwen4 sur NVIDIA. Décalée de 15 minutes pour ne pas écrire en même temps que le premier agent.
# Retrait : systemctl --user disable --now agent-trader-learner.timer
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
units=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
opencode_dir=$(dirname "$(command -v opencode)")
path="$opencode_dir:$(dirname "$(command -v uv)"):/usr/local/bin:/usr/bin:/bin"
mkdir -p "$units"

cat >"$units/agent-trader-learner.service" <<UNIT
[Unit]
Description=Agent Trader : decision fictive de la semaine (deuxieme agent, avec carnet)
StartLimitIntervalSec=6h
StartLimitBurst=4

[Service]
Type=oneshot
Environment="PATH=$path"
ExecStart="$root/scripts/paper-learner-decision.sh"
TimeoutStartSec=15min
Restart=on-failure
RestartSec=30min
UNIT

cat >"$units/agent-trader-learner.timer" <<UNIT
[Unit]
Description=Agent Trader : une decision fictive par semaine (deuxieme agent)

[Timer]
OnCalendar=${LEARNER_CALENDAR:-Mon 18:15}
Persistent=true

[Install]
WantedBy=timers.target
UNIT

systemctl --user daemon-reload
systemctl --user enable --now agent-trader-learner.timer
systemctl --user list-timers agent-trader-learner.timer --no-pager
