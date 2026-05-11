#!/usr/bin/env bash
# euler_python_install.slurm — Create Python venv and install openEMS bindings.
#
# Must run AFTER euler_build.slurm (depends on ~/opt/openEMS being populated).
# Uses native Python 3.12 on Euler compute nodes — no Singularity needed.
# The same compiler (gcc/12.2.0) is used for C++ libs and Python extensions,
# avoiding any ABI mismatch.
#
# What this does:
#   1. Creates ~/opt/openEMS/venv (Python 3 venv using Euler's native Python)
#   2. pip installs: numpy, h5py (from PyPI — compute nodes have internet)
#   3. pip installs CSXCAD Python bindings from the cloned openEMS-Project source
#   4. pip installs openEMS Python bindings from the cloned openEMS-Project source
#
# After this job completes, agents can activate the venv with:
#   source ~/opt/openEMS/venv/bin/activate
#   export LD_LIBRARY_PATH=~/opt/openEMS/lib:$LD_LIBRARY_PATH
#
# Submit manually (if needed):
#   sbatch ~/repos/repo759_public/FinalProject/scripts/euler_python_install.slurm

#SBATCH --job-name=openems_python_venv
#SBATCH --partition=instruction
#SBATCH --time=00:30:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --output=euler_python_install_%j.out

set -euo pipefail

EULER_HOME="${HOME}"
OPENEMS_PROJECT="$EULER_HOME/repos/openEMS-Project"
OPENEMS_INSTALL="$EULER_HOME/opt/openEMS"
OPENEMS_VENV="$OPENEMS_INSTALL/venv"

module load nvidia/cuda/12.5.0
export CC=/usr/bin/gcc
export CXX=/usr/bin/g++

echo "================================================================"
echo " openEMS Python venv — Slurm job $SLURM_JOB_ID"
echo " Node: $(hostname)"
echo " Date: $(date)"
echo " Python: $(python3 --version)"
echo " Venv: $OPENEMS_VENV"
echo "================================================================"
echo ""

# ── Sanity checks ─────────────────────────────────────────────────────────────
if [ ! -f "$OPENEMS_INSTALL/bin/openEMS" ]; then
    echo "ERROR: openEMS binary not found: $OPENEMS_INSTALL/bin/openEMS"
    echo "euler_build.slurm must complete before this job runs."
    echo "Was this job submitted with --dependency=afterok:<build_job_id>?"
    exit 1
fi

if [ ! -d "$OPENEMS_PROJECT" ]; then
    echo "ERROR: openEMS-Project not cloned: $OPENEMS_PROJECT"
    echo "Run euler_setup.sh first."
    exit 1
fi

# ── Create venv ───────────────────────────────────────────────────────────────
echo "[1/4] Creating Python venv at $OPENEMS_VENV..."
python3 -m venv "$OPENEMS_VENV"
source "$OPENEMS_VENV/bin/activate"
pip install --upgrade pip wheel setuptools cython --quiet
echo ""

# ── numpy + h5py ──────────────────────────────────────────────────────────────
echo "[2/4] Installing numpy + h5py..."
pip install numpy h5py --quiet
echo ""

# ── CSXCAD Python bindings ────────────────────────────────────────────────────
echo "[3/4] Building CSXCAD Python bindings from source..."
export LD_LIBRARY_PATH="$OPENEMS_INSTALL/lib:${LD_LIBRARY_PATH:-}"

CSXCAD_PYTHON=""
for candidate in \
    "$OPENEMS_PROJECT/CSXCAD" \
    "$OPENEMS_PROJECT/python-CSXCAD" \
    "$OPENEMS_PROJECT/CSXCAD/python"; do
    if [ -f "$candidate/setup.py" ] || [ -f "$candidate/pyproject.toml" ]; then
        CSXCAD_PYTHON="$candidate"
        break
    fi
done

if [ -n "$CSXCAD_PYTHON" ]; then
    echo "      Found CSXCAD Python package at: $CSXCAD_PYTHON"
    cd "$CSXCAD_PYTHON"
    pip install . --no-build-isolation
else
    echo "      CSXCAD Python source not found — trying PyPI..."
    pip install CSXCAD || echo "WARNING: CSXCAD not available"
fi
echo ""

# ── openEMS Python bindings ───────────────────────────────────────────────────
echo "[4/4] Building openEMS Python bindings from source..."

OPENEMS_PYTHON=""
for candidate in \
    "$OPENEMS_PROJECT/openEMS" \
    "$OPENEMS_PROJECT/python-openEMS" \
    "$OPENEMS_PROJECT/openEMS/python"; do
    if [ -f "$candidate/setup.py" ] || [ -f "$candidate/pyproject.toml" ]; then
        OPENEMS_PYTHON="$candidate"
        break
    fi
done

if [ -n "$OPENEMS_PYTHON" ]; then
    echo "      Found openEMS Python package at: $OPENEMS_PYTHON"
    cd "$OPENEMS_PYTHON"
    pip install . --no-build-isolation
else
    echo "      openEMS Python source not found — trying PyPI..."
    pip install openEMS || echo "WARNING: openEMS not available"
fi
echo ""

# ── Verify ────────────────────────────────────────────────────────────────────
echo "=== Installed packages ==="
pip list | grep -iE 'csxcad|openems|numpy|h5py'

echo ""
echo "=== Import check ==="
export LD_LIBRARY_PATH="$OPENEMS_INSTALL/lib:${LD_LIBRARY_PATH:-}"
# Run import check from /tmp to avoid Python finding the source package
# in the current directory (which wouldn't have compiled .so extensions).
cd /tmp
python3 -c "
from CSXCAD import ContinuousStructure
from openEMS import openEMS
import h5py, numpy
print('CSXCAD: OK')
print('openEMS: OK')
print('h5py:', h5py.__version__)
print('numpy:', numpy.__version__)
"

echo ""
echo "================================================================"
echo " Python venv complete."
echo " Venv: $OPENEMS_VENV"
echo ""
echo " Agents can now run:"
echo "   source $OPENEMS_VENV/bin/activate"
echo "   export LD_LIBRARY_PATH=$OPENEMS_INSTALL/lib:\$LD_LIBRARY_PATH"
echo "   python3 run_cavity.py --engine cpu --output cpu_fields.h5"
echo "================================================================"
