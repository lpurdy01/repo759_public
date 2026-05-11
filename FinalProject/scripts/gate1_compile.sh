#!/usr/bin/env bash
# gate1_compile.sh — Gate 1: local nvcc compile check inside the devcontainer.
#
# Compiles engine_cuda.cu against stub headers so agents get immediate feedback
# on CUDA syntax errors before submitting to Euler (which takes ~5 min queue + run).
#
# Usage (from repo root, inside the devcontainer):
#   bash scripts/gate1_compile.sh [path/to/engine_cuda.cu]
#
# The optional argument lets agents test a modified .cu file at any path.
# Defaults to openems_cuda/engine_cuda.cu.
#
# Exit code:
#   0  — compile succeeded (syntax/types OK, can submit to Euler)
#   1  — compile failed (fix errors before submitting)
#
# Note: stubs/ provides minimal placeholder types for Engine_Multithread,
# Operator_Multithread, and ArrayLib::ArrayNIJK. Only CUDA and C++ syntax
# is checked — link-time and runtime correctness are verified on Euler (Gate 2).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
STUBS_DIR="$REPO_ROOT/openems_cuda/stubs"

SOURCE="${1:-$REPO_ROOT/openems_cuda/engine_cuda.cu}"

if [ ! -f "$SOURCE" ]; then
    echo "ERROR: source file not found: $SOURCE" >&2
    exit 1
fi

if ! command -v nvcc &>/dev/null; then
    echo "ERROR: nvcc not found. Are you inside the public CUDA project devcontainer?" >&2
    exit 1
fi

echo "================================================================"
echo " Gate 1: local nvcc compile check"
echo " Source: $SOURCE"
echo " Stubs:  $STUBS_DIR"
echo " nvcc:   $(nvcc --version | grep 'release' | awk '{print $5,$6}' | tr -d ',')"
echo "================================================================"

TMPDIR_OUT=$(mktemp -d)
trap 'rm -rf "$TMPDIR_OUT"' EXIT

nvcc \
    -std=c++17 \
    -arch=sm_89 \
    -I "$STUBS_DIR" \
    -c "$SOURCE" \
    -o "$TMPDIR_OUT/engine_cuda.o" \
    -Xcompiler -Wall \
    2>&1

echo ""
echo "================================================================"
echo " Gate 1: PASS — compile succeeded. Safe to submit to Euler."
echo "================================================================"
