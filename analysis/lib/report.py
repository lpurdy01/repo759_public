"""
HTML report generator for CUDA performance analysis.

Produces a self-contained HTML file (inline CSS, base64-encoded images)
that developers can open in any browser without additional dependencies.

The report includes:
  - GPU info header
  - Key metrics summary table
  - Roofline model (embedded PNG)
  - Bandwidth utilization chart (embedded PNG)
  - Occupancy chart (embedded PNG)
  - SM throughput chart (embedded PNG)
  - Per-kernel detailed analysis section
  - AI-generated interpretation notes (if provided)
  - Recommendations for optimization

Usage:
    from lib.report import ReportBuilder

    builder = ReportBuilder(gpu_specs=specs, title="CUDA Performance Analysis")
    builder.set_summary_json(summary_dict)
    builder.add_plot("roofline", "roofline.png", "Roofline Model")
    builder.add_plot("bandwidth", "bandwidth.png", "Memory Bandwidth")
    builder.add_interpretation("matmul_tiled", text="The kernel is compute-bound...")
    builder.add_recommendation("Consider using warp-level primitives for reduction...")
    builder.save("report/report.html")
"""

import base64
import json
import os
from datetime import datetime
from typing import Dict, List, Optional


CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: 14px;
    color: #1a1a2e;
    background: #f5f5f7;
    line-height: 1.6;
}
.page-wrap { max-width: 1100px; margin: 0 auto; padding: 20px 24px 60px; }

/* Header */
.header {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    color: white;
    padding: 28px 32px;
    border-radius: 12px;
    margin-bottom: 24px;
}
.header h1 { font-size: 1.7em; font-weight: 700; margin-bottom: 6px; }
.header .subtitle { font-size: 0.95em; color: #a8b2c1; }
.gpu-badge {
    display: inline-block;
    background: rgba(255,255,255,0.15);
    border-radius: 20px;
    padding: 4px 14px;
    font-size: 0.85em;
    margin-top: 10px;
}

/* Sections */
.section {
    background: white;
    border-radius: 10px;
    padding: 20px 24px;
    margin-bottom: 18px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.08);
}
.section h2 {
    font-size: 1.1em;
    font-weight: 700;
    border-bottom: 2px solid #e8e8ec;
    padding-bottom: 8px;
    margin-bottom: 16px;
    color: #0f3460;
}
.section h3 {
    font-size: 0.95em;
    font-weight: 600;
    color: #444;
    margin: 14px 0 6px;
}

/* Metric cards */
.metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 12px;
    margin-bottom: 10px;
}
.metric-card {
    background: #f8f9ff;
    border: 1px solid #e0e4ff;
    border-radius: 8px;
    padding: 14px 16px;
    text-align: center;
}
.metric-card .value {
    font-size: 1.6em;
    font-weight: 700;
    color: #0f3460;
}
.metric-card .unit { font-size: 0.8em; color: #888; }
.metric-card .label { font-size: 0.82em; color: #555; margin-top: 4px; }

/* Status badges */
.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 0.78em;
    font-weight: 600;
}
.badge-green  { background: #d4edda; color: #155724; }
.badge-yellow { background: #fff3cd; color: #856404; }
.badge-red    { background: #f8d7da; color: #721c24; }
.badge-blue   { background: #cce5ff; color: #004085; }

/* Tables */
table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88em;
}
th {
    background: #f0f3ff;
    padding: 8px 10px;
    text-align: left;
    font-weight: 600;
    color: #333;
    border-bottom: 2px solid #dde3ff;
}
td {
    padding: 7px 10px;
    border-bottom: 1px solid #f0f0f4;
}
tr:hover td { background: #fafbff; }
.num { text-align: right; font-variant-numeric: tabular-nums; }

/* Plots */
.plot-wrap { margin: 8px 0 4px; text-align: center; }
.plot-wrap img { max-width: 100%; border-radius: 6px; border: 1px solid #e8e8ec; }
.plot-caption { font-size: 0.82em; color: #888; margin-top: 6px; }

/* Interpretation boxes */
.interpret-box {
    background: #f0f7ff;
    border-left: 4px solid #0078d4;
    border-radius: 0 6px 6px 0;
    padding: 12px 16px;
    margin: 10px 0;
    font-size: 0.9em;
}
.interpret-box .tag {
    font-size: 0.78em;
    font-weight: 700;
    color: #0078d4;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 4px;
}

/* Recommendations */
.rec-box {
    background: #fff8e1;
    border-left: 4px solid #f9a825;
    border-radius: 0 6px 6px 0;
    padding: 12px 16px;
    margin: 8px 0;
    font-size: 0.9em;
}
.rec-box .tag {
    font-size: 0.78em;
    font-weight: 700;
    color: #e65100;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 4px;
}

/* Progress bars (for efficiency % visualization) */
.bar-wrap { display: flex; align-items: center; gap: 8px; }
.bar-bg {
    flex: 1;
    height: 8px;
    background: #e8e8ec;
    border-radius: 4px;
    overflow: hidden;
}
.bar-fill {
    height: 100%;
    border-radius: 4px;
    transition: width 0.3s;
}
.bar-fill.good  { background: #28a745; }
.bar-fill.ok    { background: #ffc107; }
.bar-fill.poor  { background: #dc3545; }
.bar-label { font-size: 0.82em; min-width: 40px; text-align: right; }

/* Footer */
.footer {
    text-align: center;
    font-size: 0.8em;
    color: #aaa;
    margin-top: 30px;
}
"""


def _img_to_b64(path: str) -> str:
    """Read an image file and return a base64 data URI."""
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "pdf": "application/pdf", "svg": "image/svg+xml"}.get(ext, "image/png")
    return f"data:{mime};base64,{data}"


def _eff_class(pct: float) -> str:
    if pct >= 70:
        return "good"
    if pct >= 40:
        return "ok"
    return "poor"


def _badge_from_bottleneck(b: str) -> str:
    if "compute" in b.lower():
        return '<span class="badge badge-blue">Compute-bound</span>'
    return '<span class="badge badge-yellow">Memory-bound</span>'


class ReportBuilder:
    """Builds a self-contained HTML performance report."""

    def __init__(self, gpu_specs: dict, title: str = "CUDA Performance Report"):
        self.gpu_specs = gpu_specs
        self.title = title
        self._plots: List[Dict] = []              # {id, path, caption, section}
        self._interpretations: List[Dict] = []    # {kernel, text}
        self._recommendations: List[str] = []
        self._summary: Optional[dict] = None
        self._kernel_table_rows: List[dict] = []  # per-kernel metric rows
        self._theoretical_rows: List[dict] = []   # theoretical bounds rows

    def set_summary(self, summary: dict):
        """Set the top-level summary dict (from analyze.py summary.json)."""
        self._summary = summary

    def add_plot(self, plot_id: str, image_path: str, caption: str, section: str = ""):
        """Register a plot image to be embedded in the report."""
        self._plots.append({
            "id": plot_id,
            "path": image_path,
            "caption": caption,
            "section": section,
        })

    def add_kernel_row(self, row: dict):
        """
        Add a row to the per-kernel metrics table.

        Expected keys (all optional):
            kernel, ai, gflops, bw_gbps, sm_pct, dram_pct,
            occ_pct, duration_ms, bottleneck
        """
        self._kernel_table_rows.append(row)

    def add_theoretical_row(self, row: dict):
        """
        Add a row to the theoretical bounds table.

        Expected keys: kernel, n, block_dim, dtype, ai_tiled,
                       roofline_tiled, bottleneck, occ_pct
        """
        self._theoretical_rows.append(row)

    def add_interpretation(self, kernel: str, text: str):
        """Add an AI-generated interpretation block for a kernel."""
        self._interpretations.append({"kernel": kernel, "text": text})

    def add_recommendation(self, text: str):
        """Add an optimization recommendation."""
        self._recommendations.append(text)

    def save(self, output_path: str):
        """Render and save the HTML report."""
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        html = self._render()
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Saved HTML report: {output_path}")

    # ─────────────────────────────────────────────────────────────────────
    # Rendering
    # ─────────────────────────────────────────────────────────────────────

    def _render(self) -> str:
        gpu = self.gpu_specs
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        sections = []
        sections.append(self._render_header(gpu, now))
        sections.append(self._render_gpu_summary(gpu))

        if self._summary:
            sections.append(self._render_key_metrics())

        # Plots: group by section tag
        plot_sections = {}
        for p in self._plots:
            sec = p["section"] or "Plots"
            plot_sections.setdefault(sec, []).append(p)

        for sec_name, plots in plot_sections.items():
            sections.append(self._render_plot_section(sec_name, plots))

        if self._theoretical_rows:
            sections.append(self._render_theoretical_table())

        if self._kernel_table_rows:
            sections.append(self._render_kernel_table())

        if self._interpretations:
            sections.append(self._render_interpretations())

        if self._recommendations:
            sections.append(self._render_recommendations())

        sections.append(self._render_footer(now))

        body = "\n".join(sections)
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{self.title}</title>
<style>
{CSS}
</style>
</head>
<body>
<div class="page-wrap">
{body}
</div>
</body>
</html>"""

    def _render_header(self, gpu: dict, now: str) -> str:
        gpu_name = gpu.get("full_name", "Unknown GPU")
        return f"""<div class="header">
  <h1>{self.title}</h1>
  <div class="subtitle">Generated: {now}</div>
  <div class="gpu-badge">&#x1F5A5; {gpu_name}</div>
</div>"""

    def _render_gpu_summary(self, gpu: dict) -> str:
        rows = [
            ("Peak FP32", f"{gpu.get('peak_fp32_tflops', 'N/A')} TFLOPS"),
            ("Peak FP64", f"{gpu.get('peak_fp64_tflops', 'N/A')} TFLOPS"),
            ("Memory Bandwidth", f"{gpu.get('memory_bandwidth_gbps', 'N/A')} GB/s"),
            ("Memory Type", gpu.get("memory_type", "N/A")),
            ("VRAM", f"{gpu.get('vram_gb', 'N/A')} GB"),
            ("L2 Cache", f"{gpu.get('l2_cache_mb', 'N/A')} MB"),
            ("SM Count", str(gpu.get("sm_count", "N/A"))),
            ("Architecture", gpu.get("architecture", "N/A")),
        ]
        ridge_fp32 = gpu.get("peak_fp32_tflops", 0) * 1000 / max(gpu.get("memory_bandwidth_gbps", 1), 1)
        ridge_fp64 = gpu.get("peak_fp64_tflops", 0) * 1000 / max(gpu.get("memory_bandwidth_gbps", 1), 1)
        rows.append(("Ridge Point (FP32)", f"{ridge_fp32:.1f} FLOP/byte"))
        rows.append(("Ridge Point (FP64)", f"{ridge_fp64:.1f} FLOP/byte"))

        table_rows = "".join(
            f"<tr><td><strong>{label}</strong></td><td>{value}</td></tr>"
            for label, value in rows
        )
        return f"""<div class="section">
  <h2>GPU Hardware Summary</h2>
  <table><tbody>{table_rows}</tbody></table>
</div>"""

    def _render_key_metrics(self) -> str:
        s = self._summary
        cards = []

        def card(value, unit, label):
            return (f'<div class="metric-card">'
                    f'<div class="value">{value}</div>'
                    f'<div class="unit">{unit}</div>'
                    f'<div class="label">{label}</div>'
                    f'</div>')

        if "max_sm_pct" in s:
            cards.append(card(f"{s['max_sm_pct']:.0f}", "%", "Peak SM Throughput"))
        if "max_dram_pct" in s:
            cards.append(card(f"{s['max_dram_pct']:.0f}", "%", "Peak DRAM Utilization"))
        if "max_occ_pct" in s:
            cards.append(card(f"{s['max_occ_pct']:.0f}", "%", "Peak Occupancy"))
        if "max_ai" in s:
            cards.append(card(f"{s['max_ai']:.1f}", "FLOP/B", "Peak Arithmetic Intensity"))
        if "total_kernels" in s:
            cards.append(card(str(s["total_kernels"]), "kernels", "Kernels Profiled"))

        grid = f'<div class="metrics-grid">{"".join(cards)}</div>'
        return f'<div class="section"><h2>Key Metrics at a Glance</h2>{grid}</div>'

    def _render_plot_section(self, section_name: str, plots: list) -> str:
        inner = []
        for p in plots:
            if os.path.exists(p["path"]):
                b64 = _img_to_b64(p["path"])
                inner.append(f"""  <div class="plot-wrap">
    <img src="{b64}" alt="{p['caption']}">
    <div class="plot-caption">{p['caption']}</div>
  </div>""")
            else:
                inner.append(f'  <p><em>Plot not available: {p["path"]}</em></p>')
        return f'<div class="section"><h2>{section_name}</h2>{"".join(inner)}</div>'

    def _render_theoretical_table(self) -> str:
        header = """<tr>
  <th>Kernel</th><th>n</th><th>block_dim</th><th>dtype</th>
  <th class="num">AI (FLOP/B)</th><th class="num">Roof (GFLOPS)</th>
  <th class="num">Occ %</th><th>Bottleneck</th>
</tr>"""
        rows_html = []
        for r in self._theoretical_rows:
            bott = r.get("bottleneck", "")
            rows_html.append(f"""<tr>
  <td>{r.get('kernel','')}</td>
  <td class="num">{r.get('n','')}</td>
  <td class="num">{r.get('block_dim','')}</td>
  <td>{r.get('dtype','')}</td>
  <td class="num">{r.get('ai_tiled', 0):.2f}</td>
  <td class="num">{r.get('roofline_tiled', 0):.0f}</td>
  <td class="num">{r.get('occ_pct', 0):.0f}</td>
  <td>{_badge_from_bottleneck(bott)}</td>
</tr>""")
        return f"""<div class="section">
  <h2>Theoretical Performance Bounds</h2>
  <table><thead>{header}</thead><tbody>{"".join(rows_html)}</tbody></table>
</div>"""

    def _render_kernel_table(self) -> str:
        header = """<tr>
  <th>Kernel</th>
  <th class="num">AI (FLOP/B)</th>
  <th class="num">GFLOPS</th>
  <th class="num">BW (GB/s)</th>
  <th class="num">SM %</th>
  <th class="num">DRAM %</th>
  <th class="num">Occ %</th>
  <th class="num">Time (ms)</th>
  <th>Bottleneck</th>
</tr>"""
        rows_html = []
        for r in self._kernel_table_rows:
            sm = r.get("sm_pct", 0) or 0
            dr = r.get("dram_pct", 0) or 0
            bott = r.get("bottleneck", "")

            def bar(pct):
                cls = _eff_class(pct)
                return (f'<div class="bar-wrap">'
                        f'<div class="bar-bg"><div class="bar-fill {cls}" '
                        f'style="width:{min(pct,100):.0f}%"></div></div>'
                        f'<span class="bar-label">{pct:.0f}%</span></div>')

            rows_html.append(f"""<tr>
  <td>{r.get('kernel','')}</td>
  <td class="num">{r.get('ai', 0) or 0:.2f}</td>
  <td class="num">{r.get('gflops', 0) or 0:.0f}</td>
  <td class="num">{r.get('bw_gbps', 0) or 0:.1f}</td>
  <td>{bar(sm)}</td>
  <td>{bar(dr)}</td>
  <td class="num">{r.get('occ_pct', 0) or 0:.0f}</td>
  <td class="num">{r.get('duration_ms', 0) or 0:.3f}</td>
  <td>{_badge_from_bottleneck(bott)}</td>
</tr>""")

        return f"""<div class="section">
  <h2>Measured Kernel Performance (ncu)</h2>
  <table><thead>{header}</thead><tbody>{"".join(rows_html)}</tbody></table>
</div>"""

    def _render_interpretations(self) -> str:
        blocks = []
        for item in self._interpretations:
            blocks.append(f"""<div class="interpret-box">
  <div class="tag">&#x1F916; Analysis &mdash; {item['kernel']}</div>
  {item['text']}
</div>""")
        return f"""<div class="section">
  <h2>Performance Interpretation</h2>
  {"".join(blocks)}
</div>"""

    def _render_recommendations(self) -> str:
        items = "".join(
            f'<div class="rec-box"><div class="tag">&#x26A0; Recommendation</div>{r}</div>'
            for r in self._recommendations
        )
        return f'<div class="section"><h2>Optimization Recommendations</h2>{items}</div>'

    def _render_footer(self, now: str) -> str:
        return f"""<div class="footer">
  Generated by analysis/lib/report.py &bull; {now} &bull; repo759_public HPC Analysis
</div>"""


# ---------------------------------------------------------------------------
# Standalone test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    sys.path.insert(0, "..")
    from lib.gpu_specs import GPU_SPECS

    specs = GPU_SPECS["a100_40gb"]
    builder = ReportBuilder(gpu_specs=specs, title="CUDA Performance Analysis (Demo)")

    builder.set_summary({
        "max_sm_pct": 72.3,
        "max_dram_pct": 68.5,
        "max_occ_pct": 100.0,
        "max_ai": 16.0,
        "total_kernels": 4,
    })

    builder.add_theoretical_row({
        "kernel": "matmul_tiled",
        "n": 1024,
        "block_dim": 16,
        "dtype": "float",
        "ai_tiled": 16.0,
        "roofline_tiled": 15500,
        "bottleneck": "compute-bound",
        "occ_pct": 100.0,
    })

    builder.add_kernel_row({
        "kernel": "matmul_kernel<float>",
        "ai": 14.2,
        "gflops": 9800,
        "bw_gbps": 690,
        "sm_pct": 72.3,
        "dram_pct": 44.4,
        "occ_pct": 97,
        "duration_ms": 0.234,
        "bottleneck": "compute-bound",
    })

    builder.add_interpretation(
        "matmul_kernel<float>",
        "The tiled matmul kernel achieves 72% SM throughput, indicating reasonable "
        "compute utilization. The arithmetic intensity of 14.2 FLOP/byte places it "
        "well into the compute-bound region (ridge point: 9.75 FLOP/byte). "
        "Remaining headroom can be recovered by tuning register pressure and "
        "increasing tile size to improve L1 reuse."
    )

    builder.add_recommendation(
        "For matmul, try <code>block_dim=32</code> on Ampere to maximize shared "
        "memory tile size and reduce global memory traffic by 2x."
    )

    builder.save("demo_report.html")
    print("Demo report saved to demo_report.html")
