#!/usr/bin/env bash
# init_slot.sh — Create and authenticate a new agent subscription slot.
#
# Usage:
#   ./swarm/init_slot.sh agent2 ~/.claude-agent2
#
# Creates the config dir, writes the standard deny rules, then launches
# claude interactively so you can log in with the agent's account.
# After login, registers the slot in swarm/slots.json.

set -e

NAME="${1:?Usage: $0 <slot-name> <config-dir>}"
CONFDIR="${2:?Usage: $0 <slot-name> <config-dir>}"

mkdir -p "$CONFDIR"

cat > "$CONFDIR/settings.json" << 'JSON'
{
  "permissions": {
    "allow": [
      "Bash(*)",
      "Edit(*)",
      "Write(*)",
      "Read(*)",
      "Glob(*)",
      "Grep(*)",
      "WebFetch(*)",
      "WebSearch(*)",
      "TodoWrite(*)",
      "NotebookEdit(*)"
    ],
    "deny": [
      "Bash(ssh euler*)",
      "Bash(ssh -O*)",
      "Bash(scp * euler*)",
      "Bash(scp euler*)",
      "Bash(git push*)"
    ]
  }
}
JSON

echo "[init_slot] Settings written to $CONFDIR/settings.json"
echo "[init_slot] Launching claude for $NAME — log in with the agent account now."
echo ""

CLAUDE_CONFIG_DIR="$CONFDIR" claude

echo ""
echo "[init_slot] Registering slot in swarm/slots.json..."
cd "$(dirname "$0")/.."
python3 -m swarm.slots add --name "$NAME" --config-dir "$CONFDIR"
echo "[init_slot] Done. Test with: python3 -m swarm.manager slots"
