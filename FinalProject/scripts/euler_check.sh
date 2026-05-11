#!/usr/bin/env bash
# euler_check.sh — Verify Euler is ready to run the demo.
#
# Run on the Euler login node after euler_setup.sh + build jobs complete:
#   bash ~/repos/repo759_public/FinalProject/scripts/euler_check.sh
#
# Exits 0 if all checks pass, 1 if anything is missing.

EULER_HOME="${HOME}"
REPO="$EULER_HOME/repos/repo759_public"
OPENEMS_INSTALL="$EULER_HOME/opt/openEMS"
OPENEMS_VENV="$OPENEMS_INSTALL/venv"
TESTS="$REPO/FinalProject/tests"
REFERENCE="$TESTS/reference"

PASS=0
FAIL=0

check() {
    local label="$1"
    local ok="$2"   # must be "1" to pass
    if [ "$ok" = "1" ]; then
        printf "  [OK]  %s\n" "$label"
        PASS=$((PASS+1))
    else
        printf "  [!!]  %s\n" "$label"
        FAIL=$((FAIL+1))
    fi
}

echo "================================================================"
echo " Euler Demo Readiness Check"
echo " User: $(whoami)   Date: $(date)"
echo "================================================================"
echo ""
echo "── Repo ────────────────────────────────────────────────────────"
check "repo759_public present: $REPO" "$([ -d "$REPO/FinalProject/openems_cuda" ] && echo 1 || echo 0)"
check "engine_cuda.cu present" "$([ -f "$REPO/FinalProject/openems_cuda/engine_cuda.cu" ] && echo 1 || echo 0)"
check "sphere CPU reference present" "$([ -f "$REFERENCE/sphere_rcs_cpu.h5" ] && echo 1 || echo 0)"

echo ""
echo "── openEMS install ─────────────────────────────────────────────"
check "openEMS binary: $OPENEMS_INSTALL/bin/openEMS" "$([ -f "$OPENEMS_INSTALL/bin/openEMS" ] && echo 1 || echo 0)"
check "libopenEMS.so present" "$([ -f "$OPENEMS_INSTALL/lib/libopenEMS.so.0" ] && echo 1 || echo 0)"

if [ -f "$OPENEMS_INSTALL/lib/libopenEMS.so.0" ]; then
    HAS_CUDA=$(strings "$OPENEMS_INSTALL/lib/libopenEMS.so.0" 2>/dev/null | grep -c 'Engine_CUDA' || true)
    check "libopenEMS compiled with Engine_CUDA" "$([ "${HAS_CUDA:-0}" -gt 0 ] && echo 1 || echo 0)"
fi

echo ""
echo "── Python venv ─────────────────────────────────────────────────"
check "venv present: $OPENEMS_VENV" "$([ -f "$OPENEMS_VENV/bin/activate" ] && echo 1 || echo 0)"
check "openEMS .so compiled" "$(ls "$OPENEMS_VENV"/lib*/python*/site-packages/openEMS/openEMS.cpython-*.so 2>/dev/null | grep -q . && echo 1 || echo 0)"
check "CSXCAD .so compiled" "$(ls "$OPENEMS_VENV"/lib*/python*/site-packages/CSXCAD/CSXCAD.cpython-*.so 2>/dev/null | grep -q . && echo 1 || echo 0)"
check "h5py installed" "$(ls "$OPENEMS_VENV"/lib*/python*/site-packages/h5py/*.so 2>/dev/null | grep -q . && echo 1 || echo 0)"

echo ""
echo "── CUDA modules ────────────────────────────────────────────────"
check "nvidia/cuda/12.5.0 available" "$(module avail nvidia/cuda/12.5.0 2>&1 | grep -q '12.5.0' && echo 1 || echo 0)"
CUDA_LIB=$(find /opt/apps/cuda -name 'libcudart.so.12' 2>/dev/null | head -1)
check "libcudart.so.12 found on system" "$([ -n "$CUDA_LIB" ] && echo 1 || echo 0)"

echo ""
echo "── Slurm partition ─────────────────────────────────────────────"
check "instruction partition exists" "$(sinfo -p instruction --noheader 2>/dev/null | grep -q 'instruction' && echo 1 || echo 0)"
check "RTX 4000 Ada available" "$(sinfo -p instruction --noheader -o '%G' 2>/dev/null | grep -q 'rtx4000ada' && echo 1 || echo 0)"

echo ""
echo "── Python import (login node, CUDA libs loaded) ────────────────"
if [ -f "$OPENEMS_VENV/bin/activate" ]; then
    source "$OPENEMS_VENV/bin/activate" 2>/dev/null
    # Load CUDA library path so the compiled .so can dlopen libcudart
    module load nvidia/cuda/12.5.0 2>/dev/null || true
    export LD_LIBRARY_PATH="$OPENEMS_INSTALL/lib:${LD_LIBRARY_PATH:-}"
    check "openEMS importable (with CUDA)" "$(python3 -c 'from openEMS import openEMS' 2>/dev/null && echo 1 || echo 0)"
    check "CSXCAD importable" "$(python3 -c 'from CSXCAD import ContinuousStructure' 2>/dev/null && echo 1 || echo 0)"
    deactivate 2>/dev/null || true
fi

echo ""
echo "================================================================"
if [ "$FAIL" -eq 0 ]; then
    echo " All $PASS checks passed. Ready to run:"
    echo "   cd ~/repos/repo759_public/FinalProject"
    echo "   sbatch scripts/demo.slurm"
else
    echo " $FAIL check(s) FAILED, $PASS passed."
    echo ""
    echo " If openEMS or venv is missing, run setup first:"
    echo "   bash ~/repos/repo759_public/FinalProject/scripts/euler_setup.sh"
    echo "   # Then wait ~40 min for Slurm jobs to complete."
fi
echo "================================================================"

[ "$FAIL" -eq 0 ]
