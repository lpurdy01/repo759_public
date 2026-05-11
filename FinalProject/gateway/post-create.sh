#!/usr/bin/env bash
# post-create.sh — Runs once after the public CUDA project devcontainer is first created.
# 1. Installs gateway Python dependencies
# 2. Writes ~/.claude/settings.json with bypassPermissions so agents freerun
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

echo "================================================================"
echo " CUDA/openEMS dev — post-create setup"
echo " Repo root: $REPO_ROOT"
echo "================================================================"
echo ""

# ── 0. Claude Code — bypass permission prompts inside the container ────────
echo "[1/2] Configuring Claude Code for freerun (bypassPermissions)..."
mkdir -p "$HOME/.claude"
cat > "$HOME/.claude/settings.json" << 'EOF'
{
  "defaultMode": "bypassPermissions"
}
EOF
echo "      ~/.claude/settings.json written."
echo ""

# ── 1. Install gateway Python dependencies ────────────────────────────────
echo "[2/2] Installing gateway dependencies..."
pip3 install --no-cache-dir -r "$SCRIPT_DIR/requirements.txt"
echo "      Dependencies installed."
echo ""

echo "================================================================"
echo " post-create complete."
echo ""
echo " To start the Euler gateway (on the HOST, not inside the container):"
echo "   uvicorn gateway.main:app --port 8080"
echo ""
echo " Verify gateway reachability from inside the container:"
echo "   curl http://localhost:8080/health"
echo "================================================================"
