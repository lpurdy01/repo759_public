"""
local_minimum_3d_wireframe.png — 3D surface showing multiple local minima
with two gradient descent paths reaching different endpoints.
Run from linkedin_assets/:  python3 build_local_minimum_3d.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d import Axes3D

DPI  = 150
W_IN = 10.0
H_IN = 7.0

fig = plt.figure(figsize=(W_IN, H_IN))
ax = fig.add_subplot(111, projection='3d')
fig.patch.set_facecolor("#0d1b2a")
ax.set_facecolor("#0d1b2a")

# ── Loss surface ───────────────────────────────────────────────────────────────
x = np.linspace(-3.5, 3.5, 120)
y = np.linspace(-3.5, 3.5, 120)
X, Y = np.meshgrid(x, y)

# Multiple local minima surface
# Global minimum at (-1.5, -1.5), local minimum at (1.5, 1.2)
Z = (
    0.15 * (X**2 + Y**2)                             # bowl shape baseline
    - 1.8 * np.exp(-((X+1.5)**2 + (Y+1.5)**2) / 0.6)  # global min (deep)
    - 0.9 * np.exp(-((X-1.5)**2 + (Y-1.2)**2) / 0.5)  # local min A
    - 0.6 * np.exp(-((X+1.0)**2 + (Y-1.8)**2) / 0.4)  # local min B (shallow)
    + 0.3 * np.sin(2.0 * X) * np.cos(2.0 * Y)         # texture / ridges
    + 1.5                                              # shift up
)

# Surface plot
surf = ax.plot_surface(X, Y, Z, cmap="viridis", alpha=0.75,
                       rstride=2, cstride=2, linewidth=0, antialiased=True)

# ── Gradient descent path A: starts top-right, lands in local min ─────────────
# Simulate path rolling from (2.8, 2.5) toward local min at (1.5, 1.2)
t_a = np.linspace(0, 1, 40)
px_a = 2.8 - 1.3 * t_a + 0.15 * np.sin(5 * t_a)
py_a = 2.5 - 1.3 * t_a + 0.10 * np.sin(7 * t_a)
# Evaluate z on surface for each point (nearest-grid lookup)
def surface_z(px, py):
    xi = int(np.clip((px + 3.5) / 7.0 * 119, 0, 119))
    yi = int(np.clip((py + 3.5) / 7.0 * 119, 0, 119))
    return Z[yi, xi] + 0.12

pz_a = np.array([surface_z(px_a[i], py_a[i]) for i in range(len(t_a))])

ax.plot(px_a, py_a, pz_a, color="#f08020", lw=2.5, zorder=6, alpha=0.9)
ax.scatter([px_a[0]], [py_a[0]], [pz_a[0]], color="#f08020", s=60, zorder=7)
ax.scatter([px_a[-1]], [py_a[-1]], [pz_a[-1]], color="#f08020", s=90,
           marker="^", zorder=7)
ax.text(px_a[0]+0.1, py_a[0]+0.1, pz_a[0]+0.15, "Start A",
        color="#f08020", fontsize=9, fontweight="bold")
ax.text(px_a[-1]-0.3, py_a[-1]-0.3, pz_a[-1]+0.20,
        "Local\noptimum", color="#f08020", fontsize=8, fontweight="bold",
        ha="center")

# ── Gradient descent path B: starts top-left, lands in global min ─────────────
t_b = np.linspace(0, 1, 40)
px_b = -3.0 + 1.5 * t_b + 0.12 * np.sin(6 * t_b)
py_b = 2.0  - 3.5 * t_b + 0.10 * np.sin(8 * t_b)
pz_b = np.array([surface_z(px_b[i], py_b[i]) for i in range(len(t_b))])

ax.plot(px_b, py_b, pz_b, color="#4a9eda", lw=2.5, zorder=6,
        alpha=0.9, linestyle="--")
ax.scatter([px_b[0]], [py_b[0]], [pz_b[0]], color="#4a9eda", s=60, zorder=7,
           marker="D")
ax.scatter([px_b[-1]], [py_b[-1]], [pz_b[-1]], color="#2ecc71", s=120,
           marker="*", zorder=7)
ax.text(px_b[0]-0.2, py_b[0]+0.1, pz_b[0]+0.15, "Start B",
        color="#4a9eda", fontsize=9, fontweight="bold")
ax.text(px_b[-1]+0.2, py_b[-1]-0.3, pz_b[-1]+0.25,
        "Global\noptimum", color="#2ecc71", fontsize=8, fontweight="bold",
        ha="center")

# ── Style ──────────────────────────────────────────────────────────────────────
ax.set_xlabel("Design dimension 1", color="#8a9aaa", fontsize=9, labelpad=8)
ax.set_ylabel("Design dimension 2", color="#8a9aaa", fontsize=9, labelpad=8)
ax.set_zlabel("Cost (lower = better)", color="#8a9aaa", fontsize=9, labelpad=8)
ax.tick_params(colors="#8a9aaa", labelsize=7)
for pane in [ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane]:
    pane.fill = False
    pane.set_edgecolor("#1e3a55")
ax.grid(True, color="#1e3a55", alpha=0.4, linewidth=0.5)

ax.view_init(elev=28, azim=-55)

ax.set_title("Local vs Global Optimum — Same algorithm, different starting design space",
             color="#e8f0f8", fontsize=10, fontweight="bold", pad=12)

plt.tight_layout()
out = "local_minimum_3d_wireframe.png"
plt.savefig(out, dpi=DPI, bbox_inches="tight",
            facecolor="#0d1b2a", pad_inches=0.15)
print(f"Saved {out}")
