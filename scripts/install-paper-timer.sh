#!/usr/bin/env bash
# Programme une décision fictive par semaine (systemd, compte utilisateur).
# Retrait : systemctl --user disable --now agent-trader-paper.timer
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
units=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
path=$(dirname "$(command -v opencode)"):$(dirname "$(command -v uv)"):/usr/local/bin:/usr/bin:/bin
mkdir -p "$units"

cat >"$units/agent-trader-paper.service" <<UNIT
[Unit]
Description=Agent Trader : decision fictive de la semaine
StartLimitIntervalSec=6h
StartLimitBurst=4

[Service]
Type=oneshot
Environment="PATH=$path"
ExecStart="$root/scripts/paper-decision.sh"
TimeoutStartSec=15min
Restart=on-failure
RestartSec=30min
UNIT

cat >"$units/agent-trader-paper.timer" <<UNIT
[Unit]
Description=Agent Trader : une decision fictive par semaine

[Timer]
OnCalendar=${PAPER_CALENDAR:-Mon 18:00}
Persistent=true

[Install]
WantedBy=timers.target
UNIT

systemctl --user daemon-reload
systemctl --user enable --now agent-trader-paper.timer
systemctl --user list-timers agent-trader-paper.timer --no-pager
