# LinkedIn Article Visual Assets — Progress Tracker

Two articles: **EDU** (education/learning) and **ENG** (engineering/optimization).

---

## Asset Inventory

### Engineering Article Assets

| Asset | File | Status | Notes |
|-------|------|--------|-------|
| Annotated fig1 (two-wall arc) | `eng_fig1_annotated.png` | **DONE** | Two-wall phases, annotations, gold star peak |
| Agent workflow diagram | `../FinalProject/results/plots/fig10_agent_workflow.png` | EXISTS | Clean enough to use as-is |
| Scaling wall chart | `../FinalProject/results/plots/fig7_kernel_fraction.png` | EXISTS | Best single image; use as-is |
| Gate 4 scaling | `../FinalProject/results/plots/fig4_gate4_scaling.png` | EXISTS | Right panel (speedup vs grid) is cleaner for LinkedIn |
| Engineering header v1 | `eng_header.png` | **REJECTED** | "2%" stat framing — leads with failure, misleading |
| Engineering header v2 | `eng_header_v2.png` | **DONE** | 1200×628px; "2.107×" hero stat + arc trajectory curve |

### Education Article Assets

| Asset | File | Status | Notes |
|-------|------|--------|-------|
| Study room graphic | `edu_study_room.png` | **NEEDS NANO BANANA PRO** | Wireframe done → `edu_study_room_wireframe.png`; spec in PROGRESS.md below |
| Attribution template example | `edu_attribution_template.png` | **DONE** | Card format, AI/Human bar, monospace fields |
| Homework workflow diagram 1 (context loop) | `edu_workflow_context.png` | **DONE v2** | Backwards-C feedback lane; no crossing arrows; Actions+Artifacts side-by-side |
| Homework workflow diagram 2 (truth/memory/skills) | `edu_workflow_layers.png` | **DONE v2** | Groups stacked vertically → fan arrows to LLM; no crossing |
| Homework workflow diagram 3 (assignment loop) | `edu_workflow_assignment.png` | **DONE v2** | Single column 10 steps; loop-back on right; Human step green-bordered |
| Education header | `edu_header.png` | **OUTSOURCED** | Same as study room graphic; Nano Banana Pro produces both |

---

## Graphic Specs

### eng_fig1_annotated.png
**Purpose:** Show the optimization arc — easy wins → diminishing returns → two walls.  
**Base:** Existing `fig1_speedup_progression.png` right-hand panel (speedup trajectory).  
**Additions:**
- Shaded green region over opt003–opt008: label "Easy wins — agents abstracting GPU details"
- Vertical dashed line after opt011 (peak merged result)
- Label zone opt012+: "Proposals getting more ambitious — failure rate climbs"
- Two annotation callouts:
  - "Wall 1: Application architecture (extension interface)"
  - "Wall 2: Agent comprehension ceiling (complex transforms fail)"
- Keep the existing red X not-merged markers and green merged markers  
**Size:** ~1200×600px, 150dpi

---

### edu_study_room.png
**Purpose:** Core visual for education article section 3. Shows what separates an
agent-in-repo from a chat-window user. Two panels side by side.

**Panel A — "The Scaffolded Agent" (left):**
A student's study room. Simple isometric or flat-lay style. Items in the room:
- Bookshelf labeled "Truth Sources" (assignment specs, lecture notes, course repo)
- Open notebook labeled "Memory" (CLAUDE.md, AGENTS.md, accumulated docs)
- Desk with terminal/scripts labeled "Tools" (Slurm scripts, PDF export, benchmarks)
- A test paper with checkmarks labeled "Feedback" (correctness checks, Slurm outputs)
- A citation binder labeled "Attribution" (transcripts, percentage records)
- Agent/robot figure sitting at the desk, surrounded by all of this
- Room label: "The agent in a workspace"

**Panel B — "The Chat Window" (right):**
Stark contrast. Empty white space. Single chat bubble floating.
A figure pasting text into a box. No books, no notes, no tools.
Room label: "Copy → paste → hope"

**Divider:** A vertical line between panels with text: "Same model. Different environment."

**Caption below:** "The difference between an agent that can one-shot a homework
pipeline and a student using a chat window is not the model. It's everything around it."

**Style:** Clean flat illustration. Muted blues and greens for Panel A (warm, organized).
Cool grays for Panel B (sparse, sterile). Sans-serif labels. No shadows.  
**Size:** 1200×628px (also serves as education article header)

**Structural wireframe file:** `edu_study_room_wireframe.png` — rough layout, boxes and labels, built in matplotlib so Nano Banana Pro can see the intended proportions.

---

### edu_attribution_template.png
**Purpose:** Make the attribution workflow concrete. Appears in section 2 (agent as teacher).  
**Content:** A clean rendered example of a single filled-out attribution record:

```
─────────────────────────────────────────────────────
 ATTRIBUTION RECORD — HW03, Task 2: Parallel Reduction
─────────────────────────────────────────────────────
 Task description:    Implement parallel prefix-sum in CUDA
 AI contribution:     ~70%
 Human contribution:  ~30%

 What the agent did:  Wrote initial kernel, suggested
                      warp shuffle intrinsics, fixed bank
                      conflict in shared memory layout.

 What I verified:     Read and understood the kernel.
                      Confirmed output matches CPU reference.
                      Wrote the conceptual explanation section.

 Prompt summary:      "Implement parallel reduction for
                      prefix sum, explain the bank conflict
                      tradeoff vs. warp shuffle approach."

 Human-authored:      Conceptual analysis, submission writeup.
─────────────────────────────────────────────────────
```

**Style:** Monospace or clean sans-serif. Light border. Two-tone: header row dark, body light.
Subtle left accent bar in teal/green. Looks like a filled form, not a code block.  
**Size:** ~800×500px

---

### edu_workflow_context.png / edu_workflow_layers.png / edu_workflow_assignment.png
**Purpose:** Render the three mermaid diagrams from `docs/homework-workflow.md` as
standalone PNGs for embedding in the education article.  
**Approach:** Redraw in matplotlib as clean flowcharts (no mmdc available).  
**Style:** Match the clean aesthetic of the other edu assets. Blues/greens, light backgrounds.  
**Size:** Each ~1000×600px

---

### edu_header.png / eng_header.png
**Education header:**  
Same as study room graphic (1200×628). The study room IS the header if well-executed.

**Engineering header v2 (`eng_header_v2.png`):**  
Leads with the achievement, not the ceiling. Dark background.
- "2.107×" hero stat (large white bold)
- Subtitle: "GPU speedup achieved vs. CPU baseline"
- Story lines: "11 optimization passes. 11× slower → 2× faster. Then the architecture set the ceiling."
- Supporting: "At 500³ grid: GPU kernels = 2% of total runtime."
- Right panel: actual optimization trajectory curve (opt001→opt011), red dot at 11× start, gold star at 2.107× peak, arch. ceiling dotted line
**Size:** 1200×628px

---

## Build Order

1. [x] Working directory and this file
2. [x] `eng_fig1_annotated.png` — Python matplotlib ✓
3. [x] `edu_study_room_wireframe.png` — Python matplotlib structural layout ✓
4. [x] Nano Banana Pro spec written (above) — ready to paste ✓
5. [x] `edu_attribution_template.png` — Python matplotlib ✓
6. [x] `edu_workflow_layers.png` — Python matplotlib ✓
7. [x] `edu_workflow_assignment.png` — Python matplotlib ✓
8. [x] `edu_workflow_context.png` — Python matplotlib ✓
9. [x] `eng_header.png` — v1 (rejected, 2% framing) ✓
9b.[x] `eng_header_v2.png` — v2 (2.107× achievement + arc trajectory) ✓
10. [x] Three workflow diagrams redesigned v2 — no crossing arrows ✓
11. [ ] `edu_study_room.png` + `edu_header.png` — Nano Banana Pro (use wireframe + spec below)

---

## Notes

- No mmdc (mermaid CLI) or node available. All renders via Python/matplotlib + PIL.
- Study room graphic outsourced to Nano Banana Pro — provide wireframe + spec above.
- LinkedIn article header: 1200×628px. Must read at 300×157px thumbnail scale.
- All assets land in `linkedin_assets/`. Article text references them by relative path.
