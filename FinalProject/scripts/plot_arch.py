"""
Architecture diagram — agentic GPU optimization pipeline.
Clean grid: same-y rows, no diagonal arrows, explicit region gap.
Outputs: results/plots/fig_arch.{png,pdf}
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch

OUT_DIR = os.path.join(os.path.dirname(__file__), "../results/plots")
os.makedirs(OUT_DIR, exist_ok=True)

# ── palette ───────────────────────────────────────────────────────
C_DEV   = "#bf360c"   # dark orange – developer
C_SWARM = "#283593"   # dark indigo – swarm manager
C_AGENT = "#0d47a1"   # dark blue   – LLM agent
C_GW    = "#4a148c"   # dark purple – gateway
C_SSH   = "#f57f17"   # amber       – SSH (inside Euler)
C_HPC   = "#1b5e20"   # dark green  – slurm / build / gpu
C_RES   = "#006064"   # dark teal   – results

# ── figure ────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 4.5))
ax.set_xlim(0, 13)
ax.set_ylim(0, 5.8)
ax.axis("off")
fig.patch.set_facecolor("#efefef")

# ── helpers ───────────────────────────────────────────────────────
def rbox(x, y, w, h, title, sub=None, fc="#fff", ec="#888",
         lw=1.5, bold=False, fs=7.0):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.06",
        fc=fc, ec=ec, lw=lw, zorder=3))
    cy = y + h/2 + (0.12 if sub else 0)
    ax.text(x + w/2, cy, title, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal",
            color="#111", zorder=4)
    if sub:
        ax.text(x + w/2, y + h/2 - 0.15, sub, ha="center", va="center",
                fontsize=5.3, color="#444", style="italic", zorder=4)

def region(x, y, w, h, label, fc, ec):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.05",
        fc=fc, ec=ec, lw=2.2, alpha=0.40, zorder=1))
    ax.text(x + 0.20, y + h - 0.22, label, ha="left", va="top",
            fontsize=6.5, fontweight="bold", color=ec, zorder=2)

def harrow(x1, x2, y, label="", ec="#555", lw=1.6, both=False, ldy=0.22):
    ax.annotate("", xy=(x2, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="<->" if both else "->",
                                color=ec, lw=lw), zorder=5)
    if label:
        ax.text((x1+x2)/2, y + ldy, label,
                ha="center", va="bottom", fontsize=5.5,
                color=ec, zorder=6)

def varrow(x, y1, y2, label="", ec="#555", lw=1.6, ldx=0.28, side="right"):
    ax.annotate("", xy=(x, y2), xytext=(x, y1),
                arrowprops=dict(arrowstyle="->", color=ec, lw=lw), zorder=5)
    if label:
        sign = 1 if side == "right" else -1
        ax.text(x + sign*ldx, (y1+y2)/2, label,
                ha="left" if side == "right" else "right",
                va="center", fontsize=5.5, color=ec, zorder=6)

# ══════════════════════════════════════════════════════════════════
#  COORDINATE GRID
#
#  Row y-bottoms (generous spacing so labels never crowd box edges):
#    R3 = 4.00   (top row)
#    R2 = 2.80   (middle row)
#    R1 = 1.60   (lower row)
#    R0 = 0.45   (bottom row — Gateway / SSH)
#  Box height BH = 0.82 → gap between rows ≈ 0.36–0.46 (room for labels)
#
#  LOCAL region:  x = 0.15 → 4.55   (width 4.40)
#  GAP:           x = 4.55 → 5.20   (explicit 0.65 gap — no overlap)
#  EULER region:  x = 5.20 → 12.75  (width 7.55)
#
#  LOCAL column:  LX=0.45, LW=2.20
#  EULER-left:    EXA=5.50, EW=2.20
#  EULER-right:   EXB=8.30, EW=2.20
#
#  (SSH ControlMaster sits at EXA/R0 — fully inside Euler region)
# ══════════════════════════════════════════════════════════════════

BH  = 0.82
LX, LW  = 0.45, 2.20
EXA, EXB, EW = 5.50, 8.30, 2.20
R0, R1, R2, R3 = 0.45, 1.60, 2.80, 4.00

# ── region backgrounds (explicit gap between them) ────────────────
region(0.15, 0.20, 4.40, 5.30, "Local Host  (WSL2)",             "#dce8f5", "#1565c0")
region(5.20, 0.20, 7.55, 5.30, "Euler HPC Cluster  (Euler)", "#d5ecd4", "#2e7d32")

# ── LOCAL boxes ───────────────────────────────────────────────────
# Developer — same height as all other boxes, wide enough to label
rbox(LX, R3, LW, BH, "Developer",
     "merge gatekeeper",
     fc="#fff3e0", ec=C_DEV, lw=2.0, bold=True)

rbox(LX, R2, LW, BH, "Swarm Manager", "manager.py",
     fc="#e8eaf6", ec=C_SWARM)

rbox(LX, R1, LW, BH, "Optimization Agent", "Claude API · tool-use",
     fc="#e3f2fd", ec=C_AGENT, bold=True)

rbox(LX, R0, LW, BH, "FastAPI Gateway", "localhost : 8080",
     fc="#f3e5f5", ec=C_GW)

# ── EULER boxes ───────────────────────────────────────────────────
# Left euler column
rbox(EXA, R3, EW, BH, "Slurm Queue", "sbatch / squeue",
     fc="#e8f5e9", ec=C_HPC)

rbox(EXA, R0, EW, BH, "SSH ControlMaster", "2FA  (user only)",
     fc="#fffde7", ec=C_SSH, lw=1.8)

# Right euler column
rbox(EXB, R3, EW, BH, "Build Node", "nvcc · cmake · GCC 13",
     fc="#e8f5e9", ec=C_HPC)

rbox(EXB, R2, EW, BH, "GPU Node", "RTX 4000 Ada  (SM 8.9)",
     fc="#c8e6c9", ec=C_HPC, lw=2.2, bold=True)

rbox(EXB, R1, EW, BH, "Results / JSON", "gate2 · bench · gate4",
     fc="#e0f7fa", ec=C_RES)

# ══════════════════════════════════════════════════════════════════
#  ARROWS  — all strictly horizontal or vertical, labels centred
#           in the gap between boxes (not touching edges)
# ══════════════════════════════════════════════════════════════════

lcx  = LX  + LW  / 2   # local column centre-x
eacx = EXA + EW  / 2   # euler-left centre-x
ebcx = EXB + EW  / 2   # euler-right centre-x

# ── LOCAL vertical chain ──────────────────────────────────────────
# arrows point downward (from higher box to lower)
varrow(lcx, R3,      R2+BH, label="spawn / approve", ec=C_DEV,   side="right")
varrow(lcx, R2,      R1+BH, label="spawn agent",      ec=C_SWARM, side="right")
varrow(lcx, R1,      R0+BH, label="upload source",    ec=C_AGENT, side="right")

# ── Gateway ↔ SSH  (horizontal, bottom row, wide open space) ──────
row0_cy = R0 + BH/2
harrow(LX+LW, EXA, row0_cy,
       label="submit jobs  ·  poll results",
       ec=C_GW, lw=1.7, both=True, ldy=0.24)

# ── Euler-left: SSH ↑ Slurm  (clear vertical lane, no boxes between)
varrow(eacx, R0+BH, R3, label="sbatch", ec=C_SSH, side="right", ldx=0.24)

# ── Euler top: Slurm → Build  (horizontal) ───────────────────────
row3_cy = R3 + BH/2
harrow(EXA+EW, EXB, row3_cy, label="allocate", ec=C_HPC, ldy=0.24)

# ── Euler-right: Build ↓ GPU ↓ Results  (vertical) ───────────────
varrow(ebcx, R2+BH, R3, label="compile + run",  ec=C_HPC, side="right", ldx=0.24)
varrow(ebcx, R1+BH, R2, label="write results",  ec=C_RES, side="right", ldx=0.24)

# ── Legend ────────────────────────────────────────────────────────
leg = [
    mpatches.Patch(fc="#fff3e0", ec=C_DEV,   label="Developer (merge gatekeeper)"),
    mpatches.Patch(fc="#e3f2fd", ec=C_AGENT, label="Optimization Agent (Claude API)"),
    mpatches.Patch(fc="#f3e5f5", ec=C_GW,    label="FastAPI Gateway"),
    mpatches.Patch(fc="#c8e6c9", ec=C_HPC,   label="Euler GPU cluster"),
]
ax.legend(handles=leg, loc="lower right", fontsize=6.0,
          framealpha=0.95, edgecolor="#bbb",
          bbox_to_anchor=(0.998, 0.01))

ax.set_title("Agentic GPU Optimization Pipeline — openEMS CUDA Backend",
             fontsize=9.0, fontweight="bold", pad=8)

fig.tight_layout(pad=0.5)
for ext in ("png", "pdf"):
    p = os.path.join(OUT_DIR, f"fig_arch.{ext}")
    fig.savefig(p, dpi=180, bbox_inches="tight")
    print(f"Saved {p}")
plt.close(fig)
