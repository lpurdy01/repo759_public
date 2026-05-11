#!/usr/bin/env bash
set -euo pipefail

# Run a non-interactive Codex subagent with the CUDA/openEMS Euler safety boundary.
#
# This wrapper intentionally does not modify ~/.codex or the repo-root .codex
# layer. It creates a temporary CODEX_HOME, copies auth/config into it, installs
# the Euler execpolicy rules, and removes the temp home after Codex exits.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
REPO_ROOT="${CODEX_REPO_ROOT:-$DEFAULT_REPO_ROOT}"

CODEX_BIN="${CODEX_BIN:-codex}"
CODEX_MODEL="${CODEX_MODEL:-gpt-5.3-codex}"
CODEX_SANDBOX="${CODEX_SANDBOX:-danger-full-access}"
SOURCE_CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
SAFE_CODEX_HOME="$(mktemp -d /tmp/openems_cuda_codex_safe_home.XXXXXX)"

cleanup() {
  rm -rf "$SAFE_CODEX_HOME"
}
trap cleanup EXIT

mkdir -p "$SAFE_CODEX_HOME/rules"
chmod 700 "$SAFE_CODEX_HOME"

if [[ -f "$SOURCE_CODEX_HOME/auth.json" ]]; then
  cp "$SOURCE_CODEX_HOME/auth.json" "$SAFE_CODEX_HOME/auth.json"
  chmod 600 "$SAFE_CODEX_HOME/auth.json"
fi

if [[ -f "$SOURCE_CODEX_HOME/config.toml" ]]; then
  cp "$SOURCE_CODEX_HOME/config.toml" "$SAFE_CODEX_HOME/config.toml"
else
  : > "$SAFE_CODEX_HOME/config.toml"
fi

cp "$SCRIPT_DIR/euler_boundary.rules" "$SAFE_CODEX_HOME/rules/euler_boundary.rules"

CODEX_HOME="$SAFE_CODEX_HOME" "$CODEX_BIN" exec \
  -C "$REPO_ROOT" \
  --model "$CODEX_MODEL" \
  --sandbox "$CODEX_SANDBOX" \
  -c 'approval_policy="never"' \
  -c 'sandbox_workspace_write.network_access=true' \
  -c 'sandbox_workspace_write.exclude_slash_tmp=true' \
  -c 'sandbox_workspace_write.exclude_tmpdir_env_var=true' \
  -c 'shell_environment_policy.inherit="core"' \
  "$@"
