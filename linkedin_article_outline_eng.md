# LinkedIn Article Outline — Engineering: Agentic Optimization and the Local Minimum Problem

**Companion piece:** `linkedin_article_outline_edu.md` (education/learning story)  
**Master outline:** `linkedin_article_outline.md`

---

## Target Audience

- CUDA and GPU computing engineers
- HPC and scientific computing practitioners
- AI/ML engineers curious what "agentic engineering" looks like with real
  benchmark numbers
- Software engineers skeptical of or curious about agents replacing engineering
  judgment

This audience can handle technical detail. Use it. The education framing from
the companion article is background context here, not the story.

---

## Publication Strategy (Three-Piece Format)

1. **Short post** — lead with the two-wall frame, not the raw numbers. The
   numbers come in the article. No links in post body. End with a question aimed
   at GPU/HPC engineers. Seed first-60-minute engagement from your network.

2. **LinkedIn article** — full spine below.

3. **First pinned comment** — all external links:
   - https://github.com/lpurdy01/repo759_public
   - https://github.com/lpurdy01/repo759_public/tree/main/FinalProject
   - https://lpurdy01.github.io/rcs/gpu_openems_report.html
   - https://github.com/lpurdy01/rcs
   - Visuals from `linkedin_assets/`: `eng_header_v2.png`,
     `eng_fig1_annotated.png`, and `eng_multiagent_loop.png`
   - Education companion article (link when published)

### Hashtags (3-5 max — classification signals, not browsable streams)

```
#AgenticEngineering  #CUDA  #HPC  #GPUComputing  #AIEngineering
```

Swap `#CUDA` / `#HPC` for `#AgentOrchestration` if the AI-engineering angle
should dominate over the GPU angle for a given push.

---

## Editorial Direction: Trending Vocabulary

**"Agentic engineering"** — the 2026 evolution past vibe coding. Orchestrating
agents with discipline, specifications, and accountability. The
proposal-approve-benchmark-merge loop is a concrete instance.

**"Agent orchestration"** — industry coverage is increasingly treating
multi-agent coordination as the serious pattern behind useful autonomous
workflows. The manager/subagent tick-loop fits here.

**"Local optimum"** as the central technical frame — honest engineering vocabulary
for what was found. More trustworthy to this audience than hype in either direction.

**"Vibe coding" as foil** — one mention, early, with the CodeRabbit credibility
anchor (AI-generated PRs contained ~1.7× more issues overall, and correctness
issues were more common).
Then move on — this audience cares about the engineering.

**Short post hook:**
> *We gave agents an optimization loop, real GPU hardware, and a benchmark. The
> early results were surprisingly good. Then two walls appeared. One was the
> application architecture. The other was the agent itself.*

---

## Articles / Context This Piece Lives In

- **CodeRabbit analysis, Dec 2025** — one-line justification for correctness
  gates before benchmarks. Then move on.
- **DEV Community** — "From Vibe Coding to Agentic Engineering" — names the
  vocabulary contrast.
- **Deloitte 2026** — "AI agent orchestration" as a recognized enterprise pattern.
- **RCS report** — https://lpurdy01.github.io/rcs/gpu_openems_report.html —
  the problem motivation and follow-on direction.

---

## One-Line Thesis

> Agentic optimization finds the local best point quickly and honestly — but
> it cannot move you to the globally correct architecture, and the agents
> themselves have a comprehension ceiling for complex transformations.

---

## Short Post Candidate

We gave agents an optimization loop, real GPU hardware, and a benchmark that
could not lie.

The early results were surprisingly good. Agents were finding wins — thread
mapping, memory access patterns, synchronization — that would have taken a
specialist days of reading and measurement to identify. The speedup curve bent
upward.

Then two walls appeared.

The first was application architecture. At small grids, we hit 2.1× speedup. At
large grids, the GPU kernels were doing their job — but the openEMS extension
interface was still shaped around CPU-visible field access. At 500³, the CUDA
kernels were only about 2% of the measured CUDA timestep. Amdahl's law had
turned against us: once the accelerated part is that small, making the kernels
even faster barely moves the full application.

The second wall was the agents themselves. As the easy wins were captured,
proposals got more ambitious. The failure rate climbed. The model could reason
about memory coalescing. It struggled to reason about restructuring the
synchronization boundary between CPU extensions and GPU field buffers across
multiple files under correctness constraints.

Both walls taught the same lesson: agentic optimization is genuinely useful
inside a bounded, verifiable design space. It cannot tell you that you chose the
wrong design space. And it has a complexity ceiling — past a certain point,
the transformation is too deep for the agent to plan and execute reliably.

Local optimization is cheap now. Architecture is not.

---

## Background: Why This Problem Exists

- RCS (radar cross-section) simulation at scale hits CPU limits. The motivation
  for GPU acceleration is real — documented in the companion RCS report.
- openEMS is an open-source FDTD solver. The extension interface assumes
  CPU-visible field access; it was not designed with GPU backends in mind.
- The bet: implement Engine_CUDA as a drop-in backend, wire an agentic
  optimization loop to it, and see how far disciplined iteration can go within
  a fixed architecture.
- Link to companion education article for the "how the workflow was built" story.
  This article focuses on what the workflow found.

---

## Article Spine

### 1. The problem and the bet

- RCS simulation at scale: CPU-based FDTD becomes the bottleneck at 500³+ grids.
- openEMS is the solver. The extension interface was designed around CPU-resident
  fields — a constraint that is invisible until you try to move fields to the GPU.
- The bet: implement a CUDA backend, then let an agentic optimization loop
  iterate on it. See how far disciplined iteration can go within a fixed
  architecture — and where it stops.
- One sentence on the tooling: Claude Code (GA May 2025), Euler cluster, Slurm
  gateway. The workflow details are in the companion education article.

### 2. The optimization loop

Not a chat session. An engineering loop with accountability at each step:

- **Proposal** — agent writes a structured proposal: hypothesis, approach,
  expected impact, risks, success criteria.
- **Human review** — manager reads and approves or rejects before any
  implementation begins. No freerun without approval.
- **Freerun** — approved agent implements, builds, and tests with full autonomy
  within the approved scope.
- **Benchmark** — results submitted through a gateway to the cluster. Correctness
  gate first, then performance gate.
- **Merge/reject** — human reviews outputs and makes the merge decision.
  Agents open branches. Human is the only merge path.

Include manager/subagent tick-loop diagram. Use
`linkedin_assets/eng_multiagent_loop.png` as the polished visual, with this
Mermaid sketch kept as the editable source:

```mermaid
flowchart TD
    M["Manager / human operator<br/>sets scope, reviews proposals,<br/>merge mutex"] --> T["Periodic status tick<br/>poll jobs · inspect results · dispatch next action"]

    T --> A1["Agent opt A<br/>proposal → approved freerun"]
    T --> A2["Agent opt B<br/>proposal → approved freerun"]
    T --> A3["Agent opt C<br/>proposal → approved freerun"]

    A1 --> G["Euler gateway<br/>Slurm-only action surface"]
    A2 --> G
    A3 --> G

    G --> S["Euler compute nodes<br/>correctness + benchmark jobs"]
    S --> R["Results<br/>gate2 correctness · bench timing · plots"]
    R --> T
    R --> P["Proposal / iteration record<br/>merge or reject evidence"]
    P --> M
```

Correctness gate before benchmark gate: the CodeRabbit finding that
AI-generated PRs contained ~1.7× more issues overall is the one-line reason. If
correctness is not gated, benchmark numbers are meaningless.

### 3. Autonomous agents on a university GPU cluster

At some point I was watching an agent write CUDA code and submit it to the
university's compute cluster without me having read a single line of what it
generated. That was a deliberate choice, not an oversight. Reading every file
before submission would have killed the iteration speed. But it meant the
constraint had to live in the infrastructure, not in trust.

The agents could not run arbitrary commands on the cluster. Everything went
through a gateway — a controlled HTTP interface that accepted only approved job
shapes, enforced resource and time limits, and blocked anything resembling a
login-shell command. Direct SSH to the cluster was blocked for agents at the
settings level. The agent proposed. The gateway decided what could execute.

The lesson: constrained action surfaces are not a limitation on agent capability.
They are a precondition for trusting it. Especially as the optimization loop
became truly autonomous — agents running back-to-back iterations without active
supervision — the gateway was not a technicality. It was the thing that made the
whole setup defensible.

### 4. The arc: easy wins, diminishing returns, two walls

**Graphic: use `linkedin_assets/eng_fig1_annotated.png` here** — the annotated
speedup progression tells the arc visually better than a table.

The early optimization iterations were surprisingly capable. Agents identified
and fixed issues that a GPU specialist would have recognized, but that required
careful measurement to isolate: memory access patterns that were serializing
warps, thread/block mappings that were leaving memory bandwidth on the table,
coefficient layouts that were forcing unnecessary cache pressure. The speedup
curve moved from 11× slower than CPU to 2.1× faster — without the human writing
or reading most of the CUDA that produced that result.

This is the genuinely interesting part of agentic engineering. The agents were
abstracting away the implementation details a programmer would normally agonize
over. When a proposed change regressed (and several did), the benchmark caught
it, the branch was rejected, and the next proposal started from a clean
baseline. Regressing iterations were data, not failures — each one ruled out a
direction and narrowed the space.

Then the easy wins were taken. Proposals got more ambitious — restructuring the
host/device synchronization boundary, implementing sparse field-transfer schemes,
moving from coarse to fine-grained DMA patterns. And two things happened in
parallel:

**Wall 1 — application architecture.** The scaling data made the ceiling visible:

| Grid | CPU 4-core ms/step | CUDA full ms/step | CUDA kernel time | Kernel fraction | Non-kernel fraction |
|------|--------------------|-------------------|------------------|-----------------|---------------------|
| 100³ | 2.959              | 1.732             | 0.457ms          | 26%             | 74%                 |
| 200³ | 28.513             | 18.967            | 3.456ms          | 18%             | 82%                 |
| 500³ | 447.500            | 3,284.167         | 67.309ms         | 2%              | 98%                 |

At 500³, kernels took ~67ms per step. The full CUDA timestep was ~3,284ms.
Kernel fraction: roughly 2%.

This is Amdahl's law in the most practical possible form. If only 2% of the
measured CUDA timestep is kernel work, then even making those kernels infinitely
fast would improve the full CUDA timestep by only about 2%. The optimized
component was no longer the component that controlled application runtime.

The GPU was doing its job. The application interface was designed for a world
where fields lived in CPU memory, and no amount of kernel optimization was going
to change that.

**Wall 2 — agent comprehension.** As proposals grew more architecturally
complex, the failure rate climbed. The agents could reason about memory
coalescing and thread mapping — discrete, measurable, well-scoped changes. They
struggled to reason about restructuring the synchronization boundary between the
CPU extension dispatcher and the GPU field buffers across multiple files,
maintaining correctness invariants under the openEMS extension protocol. The
proposals for these changes were coherent. The implementations tended to break
in subtle ways the correctness gate caught but the agent could not self-correct
reliably within a single freerun.

Both walls point to the same conclusion, from different directions.

### 5. The architectural conclusion

The agents found the local best point quickly and honestly. The global result
was bounded by a constraint outside the optimization space: openEMS assumed
CPU-visible field access, and the agents could not redesign that assumption.

This is also where Amdahl's law becomes a design argument, not just a classroom
formula. A faster implementation of the Yee stencil helps only while the stencil
is a large fraction of total runtime. Once extension callbacks, probe handling,
boundary logic, synchronization, and host-visible field access dominate the
timestep, the next speedup must come from changing the application structure
around the kernel.

The interesting question is what changes if you pick a different architecture:

- Keep patching the openEMS extension interface — diminishing returns; you are
  still fighting the access-pattern assumption.
- Grace Blackwell / NVLink unified memory — reduces PCIe transfer cost but does
  not eliminate the synchronization pattern.
- GPU-native EM/RCS solver with distributed memory and halo exchange — the
  right long-term answer, but a different project entirely.

> In a world where porting code is cheap, architecture choice becomes the scarce
> skill.

The agentic loop earned its place here: it made the architectural constraint
visible faster than manual iteration would have. Running a dozen experiments
in the time it would have taken to manually write and tune three is a real
result. The conclusion — "this architecture has a ceiling, and here is exactly
where it is" — came from the data those experiments produced.

### 6. Closing

The agentic optimization loop worked, within the design space we gave it. The
benchmark that didn't improve was as informative as the one that did.

If you are considering agent-driven optimization for your own system: gate on
correctness before you gate on performance. Design the action surface before
you need it. And know the difference between the optimization space you are
searching and the architecture that defines its ceiling — because the agents
will find the local best point, and they will not tell you when the space itself
is wrong.

The RCS problem is still open. The architectural conclusion points toward a
GPU-native solver. That direction is in the RCS report and repo.

For the workflow and environment-design side of how this loop was built — the
study-room scaffolding, the attribution discipline, the learning-boundary
problem — see the companion education article.

**Closing CTA question:**  
"Has your team hit a wall where kernel speed stopped becoming application speed?
What was the architectural constraint — and did you know before or after you
optimized into it?"

---

## Candidate Article Structure

1. The problem and the bet
2. The optimization loop *(diagram)*
3. Autonomous agents on a university GPU cluster
4. The arc: easy wins, diminishing returns, two walls *(fig1 speedup graph)*
5. The architectural conclusion
6. Closing — what the loop taught, and where the problem goes next

---

## Candidate Image Assets

- **`FinalProject/results/plots/fig1_speedup_progression.png`** — primary visual
  source for section 4. Use the LinkedIn-ready annotated version:
  `linkedin_assets/eng_fig1_annotated.png`.
- **`linkedin_assets/eng_header_v2.png`** — article/header image. Leads with the
  2.107x achieved speedup while still previewing the architecture ceiling.
- **`linkedin_assets/eng_multiagent_loop.png`** — polished manager/subagent loop
  visual for section 2.
- **`FinalProject/results/plots/fig4_gate4_scaling.png`** — ms/step and speedup
  vs 50³/100³/200³; makes wall 1 visible at a glance.
- **`FinalProject/results/plots/fig5_200cube_scaling.png`** — 200³ dedicated:
  5.1ms kernel floor vs 80ms extension overhead.
- **`FinalProject/results/plots/fig7_kernel_fraction.png`** — "kernel is not
  the bottleneck" in one chart.
- **`FinalProject/results/plots/fig10_agent_workflow.png`** — manager/subagent
  workflow; use instead of or alongside the mermaid diagram.

---

## Cross-Reference

The environment-design story — AGENTS.md, attribution templates, the "agent
one-shot" learning-boundary problem, context engineering for coursework — lives
in `linkedin_article_outline_edu.md`. Close with a pointer to it.
