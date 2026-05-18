# LinkedIn Article Outline - ME/CS/ECE 759 Semester Reflection

---

## Publication Strategy (Three-Piece Format)

LinkedIn suppresses reach ~60% when posts contain external links. To maximize
engagement, publish as three coordinated pieces:

1. **Short post** — hook + 3-5 punchy insights, no links in body. End with a
   question to drive comments (e.g., "Is your team doing agentic engineering or
   just vibe coding?"). Seed engagement from your own network in the first 60
   minutes — the algorithm uses that window to decide distribution.

2. **LinkedIn article** — the full long-form piece linked from the post. Full
   spine below. Include performance data prominently (dwell time is the #1
   ranking signal; specific numbers like "2.107× speedup" and "kernels were
   only about 2% of the measured CUDA timestep at 500³" make readers stop and
   read).

3. **First pinned comment** — posted immediately after the short post goes live.
   Contains all external links: GitHub repo, homework workflow doc, final project,
   RCS repo, RCS report. This keeps links out of the post body while still making
   them reachable.

### Hashtag guidance

LinkedIn removed hashtag following in late 2024. Hashtags are now classification
signals for LinkedIn's interest-graph algorithm, not browsable streams. Use 3-5
max — more is flagged as spam-adjacent.

Recommended set:
```
#AgenticAI  #ContextEngineering  #AIEngineering  #HPC  #CUDA
```

Swap `#HPC` / `#CUDA` for `#AIEducation` if the education angle is the primary
hook for a given version.

---

## Editorial Direction: Trending Vocabulary

Use these terms deliberately — they place the article inside active conversations
without feeling forced. Priority order:

**"Context engineering"** (use prominently)
Context engineering has fully displaced "prompt engineering" as the term serious
practitioners use as of 2026. Definition that circulates: "Unlike prompt
engineering (the *how* of asking), context engineering is the *what* — what data,
knowledge, tools, memory, and structure you give the model." The CLAUDE.md /
AGENTS.md system described in this article is a textbook real-world example. Name
it as such.

**"Agentic engineering"** (use as the positioning term)
The 2026 evolution past "vibe coding." Defined as orchestrating agents with
discipline, specs, and accountability rather than surrendering to the flow. This
article sits squarely in that framing. "Agentic engineering" vs. "vibe coding" is
the active contrast to lean into.

**"Vibe coding"** (use as a foil)
Collins Dictionary 2025 Word of the Year. Searches jumped 6,700% in spring 2025.
The 2026 narrative is the "vibe hangover": CodeRabbit found AI-generated PRs
contained about 1.7× more issues overall, with correctness and security issues
also elevated. This article's verification-first approach is the disciplined
alternative. Name the contrast early.

**"Agent orchestration" / "The orchestrators"**
Industry coverage is increasingly treating multi-agent coordination as the
serious pattern behind useful autonomous workflows. The manager/subagent
tick-loop diagram is a concrete instance of this. Lean into "orchestrator, not
coder" as an identity frame.

**"AI-native development"**
Describes workflows where agents are first-class actors, not afterthoughts. The
repo-level environment built here (durable context, feedback loops, constrained
action surface) is AI-native development in practice.

**Hook framing to consider:**
> *Everyone is vibe coding. Here's what happens when you refuse to — and build a
> real engineering environment around agents instead.*

---

## Articles This Piece Is Written In Context Of / Addresses

Cite or reference these where relevant to ground the article in live discourse
and signal to the LinkedIn algorithm that the content is topically current.

**Academic integrity / education angle:**

- Inside Higher Ed, Feb 2026 — "Agentic AI Can Complete Whole Courses. Now What?"
  AI agents now log into Canvas, watch lectures, and submit assignments. This
  article is a constructive response to that question: what does *accountable*
  agent use in a course look like?

- WCET Frontiers, March 2026 — "Agentic AI, Academic Integrity, and the Question
  We Are Avoiding." This piece frames the open question that the ME/CS/ECE 759
  workflow answers practically.

- Harvard Gazette, April 2026 — "Vibe coding may offer insight into our AI
  future." Signals mainstream academic legitimacy for the vibe-coding conversation.

- UPCEA / Inside Higher Ed, Jan 2026 — "The Rise of the Agentic AI University in
  2026." Frames "agentic learning" (using agents to drive active learning rather
  than passive content delivery) as an emerging concept; this article is a
  concrete implementation.

**AI engineering / vibe coding angle:**

- CodeRabbit analysis, Dec 2025 — AI-generated PRs contained about 1.7× more
  issues overall, with correctness issues more common. Use as the "this is why I
  did it differently" citation for the verification thesis.

- DEV Community — "From Vibe Coding to Agentic Engineering: When Coding Becomes
  Orchestrating Agents." Defines the vocabulary contrast this article inhabits.

- The New Stack — "5 Key Trends Shaping Agentic Development in 2026." Context
  for the agent orchestration framing.

- Deloitte 2026 Technology Predictions — "Unlocking exponential value with AI
  agent orchestration." Signals that multi-agent orchestration is a recognized
  enterprise trend, not just a hobbyist pattern.

**Claude Code / tooling context:**

- Claude Code GA, May 2025. This article describes early-adopter use during and
  just after the GA launch window — worth flagging.

- OpenAI Codex CLI reached 3M weekly active users and 75K GitHub stars by April
  2026. Active "Claude Code vs. Codex CLI" comparison discourse is circulating in
  2026 — naming both tools places the article inside that conversation.

---

## Working Angle

This should be a semester reflection, not only a project announcement.

The public story is:

- I took an HPC course in a moment when coding agents were becoming much more
  capable.
- The course policy explicitly allowed tools like ChatGPT, Claude, and Gemini as
  long as each problem stated how much was the student versus another source, and
  included a one-sentence prompt summary when applicable.
- I used that freedom to build an end-to-end agentic learning environment:
  context, rules, scripts, cluster safety, transcript capture, attribution,
  verification, and human-written conceptual analysis.
- By mid-semester, the infrastructure became strong enough that agents could
  nearly one-shot a homework pipeline, which forced a scope-control problem:
  how do you keep automation from deleting the learning process?
- The final project pushed the same infrastructure into autonomous CUDA
  optimization for openEMS.
- The technical result was useful, but the bigger lesson was architectural:
  agents can rapidly optimize a tractable, verifiable local design space, but
  they do not magically move you to the globally right architecture.

---

## Short Post Candidate

Wrapped up a semester of high-performance computing at UW-Madison where the most
interesting thing I built was not only the final CUDA project, but the workflow
around it.

The course rules explicitly allowed AI/LLM use as long as each problem stated how
much was me versus another source, with a short prompt summary when applicable. I
am thankful for that structure. It made it possible to experiment honestly with
agents as part of the learning process rather than treating them as something
hidden off to the side.

I ended up building a repo-level agent environment: assignment context, lecture
context, `AGENTS.md`/`CLAUDE.md` memory, Slurm-safe scripts, transcript capture,
submission templates, attribution records, profiling tools, and verification
loops. The agent was not just a chat window. It was the model plus the workspace
plus the tools and feedback paths around it.

By the middle of the course, that system was strong enough that an agent could
nearly run the whole homework pipeline from assignment import to submission.
That was technically impressive, and also a sign that I needed to pull the
automation boundary back so I still had to explain the concepts myself.

For the final project, I used the same ideas to build a CUDA backend for openEMS
and an agentic optimization loop. The result: a working `Engine_CUDA`, a 2.107x
small-grid speedup, and a much more interesting negative result. The GPU kernels
got faster, but large-grid performance was dominated by openEMS' CPU-oriented
extension interface.

That feels like the broader AI lesson too: if you can verify a task, agents can
help search a local optimization space very quickly. But the global result still
depends on picking the right architecture.

---

## Article TLDR Candidate

This semester I used ME/CS/ECE 759 as an experiment in agentic learning and
agentic HPC development.

Because the course policy allowed AI/LLM tools with percentage attribution and
short prompt summaries, I built a workflow where agents could help with code,
Slurm execution, profiling, and optimization while preserving a record of what
was human-directed and what was AI-assisted. The result was a repo-level
environment for coursework: durable context, distilled rules, executable scripts,
cluster-safe actions, transcript capture, attribution files, and human-written
conceptual analysis.

That same environment became the foundation for the final project: a
CUDA-accelerated openEMS FDTD backend and an autonomous optimization workflow.
The CUDA engine improved from roughly 11x slower than the CPU baseline to a
2.107x small-grid speedup. The larger finding was that the core GPU kernels were
not the final bottleneck; openEMS' CPU-oriented extension interface prevented
kernel speed from becoming application speed.

The semester lesson: AI makes implementation cheaper, but architecture matters
more than ever. If you can verify a result, agents can rapidly search a local
optimization space. They cannot save you from choosing the wrong design space.

---

## Article Spine

### 1. Gratitude and setup

- Thank Dan Negrut and the ME/CS/ECE 759 course structure.
- Frame the policy as unusually practical:
  - AI tools such as ChatGPT, Claude, and Gemini were allowed.
  - Per-problem percentage attribution was required.
  - Prompt summaries were required when applicable.
  - Students were responsible for correctness and being able to explain their work.
- This created an honest experimental surface:
  - no pretending tools were not being used;
  - no pure handoff;
  - explicit accountability.
- Tone: grateful, reflective, not defensive.

Possible line:

> The policy did something important: it turned AI use from a hidden shortcut
> into an engineering constraint.

### 2. The beginning: agent as teacher, not substitute

- Early-course idea: an `AGENTS.md` distributed with a course repo, where the
  agent is instructed to teach and preserve learning.
- Mention the Robin Moffatt "Claude the Instructor" reference as one of the
  ideas floating around.
- Your implementation:
  - `AGENTS.md` and `CLAUDE.md` as entry memory;
  - docs as durable operational memory;
  - context submodules as ground truth;
  - scripts as repeatable skills;
  - attribution/transcripts as audit trail.
- The agent's role:
  - retrieve information;
  - write code;
  - run Slurm workflows safely;
  - profile and optimize;
  - help explain concepts.
- Your retained role:
  - design the environment;
  - set boundaries;
  - decide what counted as understanding;
  - write/review conceptual analysis.

### 3. Building context before "context engineering" had a clean vocabulary

- Time period:
  - Claude Code skills were new.
  - Public vocabulary around LLM context engineering / LLM wiki patterns was
    still forming.
  - You recreated several of those primitives manually.
- Useful framing:
  - A chat session has no durable state.
  - The repo, docs, tools, and feedback loops are the durable part.
  - "The agent" is not just the model; it is model + workspace + tools + truth
    sources + feedback + human review.
- Components:
  - permanent truth: assignment specs, public course repo, lecture extracts;
  - distilled memory: docs, AGENTS.md, CLAUDE.md;
  - executable process: scripts for session caching, PDF export, Euler/Slurm;
  - feedback: Slurm outputs, plots, correctness checks, benchmarks;
  - traceability: transcripts and attribution.

Story to tell:

- Most students were still at copy/paste ChatGPT or Copilot usage.
- This workflow treated the repo itself as the agent environment.
- That shift made work scale across assignments because each task improved the
  environment for the next task.

### 4. The homework pipeline got "too good"

- Through early assignments, you were supervising closely while building the
  infrastructure.
- Around HW05, a prompt plus the accumulated environment let the agent nearly
  one-shot the full homework pipeline:
  - read/import assignment;
  - produce code;
  - submit Slurm jobs;
  - collect outputs;
  - compose submission artifacts.
- This was a turning point:
  - technically impressive;
  - pedagogically dangerous.
- Scope control became necessary:
  - agents could handle mechanical implementation and profiling;
  - you preserved conceptual explanation and final analysis as human-authored or
    heavily reviewed sections.
- This is a good "learning reflection" story because it is not pure hype.

Possible line:

> The first surprise was that the workflow worked. The second surprise was that
> working too well created a learning-boundary problem.

### 5. Euler and safe autonomous HPC

- Euler is the UW-Madison College of Engineering Slurm cluster.
- Important course/cluster rule:
  - no custom code on login nodes;
  - custom code runs through Slurm compute jobs.
- Agentic challenge:
  - agents are useful when they can run tools;
  - HPC clusters are not a place where "just let it run commands" is safe.
- Infrastructure:
  - Slurm scripts;
  - SCP-based transfer;
  - gateway that submits only approved job shapes;
  - direct SSH denied for agents;
  - job limits, partition limits, runtime limits.
- Story:
  - building the "agent can act" interface was as important as writing code.
  - Safe autonomy needed a constrained action surface.

### 6. Final project: autonomous CUDA optimization

- Technical project:
  - CUDA backend for openEMS FDTD;
  - `Engine_CUDA` as a drop-in backend;
  - goal came from RCS simulation scaling limits.
- Concrete numbers:
  - first correct CUDA backend: 48.7 ms/step at 100^3, about 11x slower than CPU;
  - best merged iteration: 1.793 ms/step, 2.107x speedup over 4-core CPU baseline;
  - at 500^3, CUDA kernels around 67 ms/step but full CUDA timestep around
    3284 ms/step;
  - kernel fraction about 2% at 500^3.
- Agentic optimization:
  - proposal phase;
  - human review/approval;
  - freerun implementation;
  - Slurm benchmark through gateway;
  - merge/reject decision by human.
- Include the "human as merge mutex" phrase if it fits.
- Mention several iterations:
  - opt003 fixed the engine dispatch bug;
  - opt006 improved managed memory and shared-memory tiling;
  - opt007 fixed memory coalescing;
  - opt011 added probe-gather fast path.
- Story:
  - agents are good at exploring a verifiable optimization space.
  - Negative and regressing attempts were also useful data.

### 7. Manager/subagent tick-loop diagram

Use a diagram in the article. It should show:

- Manager agent/operator.
- Periodic status tick:
  - check proposals;
  - check Slurm jobs;
  - check benchmark outputs;
  - decide spawn/approve/merge/reject.
- Three-ish subagents:
  - `opt006`, `opt007`, `opt011` or generic `opt A/B/C`.
- Gateway boundary:
  - only `sbatch`;
  - no direct login-node execution.
- Verification:
  - correctness gate;
  - benchmark gate;
  - proposal/result record.

Mermaid draft:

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

### 8. The plateau: local optimum vs architecture

- Agents rapidly improved the CUDA backend within the chosen design:
  - preserve openEMS front end;
  - implement drop-in `Engine_CUDA`;
  - optimize field update and host/device synchronization.
- But the large-grid result showed the local optimum:
  - kernels improved;
  - application did not scale because openEMS extension callbacks expect
    CPU-visible field access.
- Amdahl's law is the clean way to explain this:
  - once the CUDA kernels are only about 2% of the measured timestep at 500³,
    making the kernels faster barely moves the full application;
  - the next speedup has to come from changing the structure around the kernel.
- This is the semester's sharpest technical lesson:
  - agentic optimization can find the local best point quickly;
  - the global answer may require a different architecture.
- Tie to hardware architecture:
  - software is often designed around assumptions from the hardware era it came
    from;
  - porting an algorithm is now cheaper;
  - choosing the right target architecture is more important.
- Future options:
  - keep patching openEMS;
  - use Grace Blackwell/unified memory as a bridge;
  - build GPU-native EM/RCS solver with distributed memory and halo exchange.
- Your likely stance:
  - unified memory may help, but redesign for distributed parallelism is the
    stronger long-term route.

Possible line:

> In a world where porting code is cheap, architecture choice becomes the scarce
> skill.

### 9. What I actually learned

Good semester-reflection bullets:

- CUDA memory hierarchy and coalescing are not abstract lecture topics when a
  single thread/block mapping changes whether the GPU is useful.
- Unified Memory is not magic; page migration and access patterns matter.
- Slurm/HPC workflow is an engineering discipline, not just "run it on the
  cluster."
- Benchmarking needs correctness gates and meaningful baselines.
- Verification is the boundary that makes autonomy possible.
- Attribution is not bureaucracy; it makes AI-assisted work discussable.
- The human skill shifts from "type every line" toward:
  - defining truth sources;
  - designing feedback loops;
  - interpreting failures;
  - choosing architectures;
  - deciding where learning must stay manual.

### 10. Closing thesis

- This semester was not "AI did my homework."
- It was an experiment in what accountable, verifiable agentic learning can look
  like inside a real HPC course.
- The repo is useful because it preserves the process:
  - public final project;
  - public workflow documentation;
  - sanitized homework structure;
  - attribution templates;
  - scripts and analysis infrastructure.
- Close with link to repo and reports.

Possible closing:

> I do not think the takeaway is that students should hand coursework to
> agents. The takeaway is that courses can define honest constraints around AI
> use, and students can build environments where agents accelerate the mechanics
> while the human still owns the understanding.

---

## Additional Stories Worth Considering

### Story: the course policy as an enabling constraint

- This is a strong opener because it explains why the experiment was legitimate.
- Thank Dan Negrut directly.
- Emphasize that attribution turned AI use into something auditable.
- Avoid sounding like "permission to skip work"; frame it as permission to build
  new tooling honestly.

### Story: the attribution templates

- Simple but powerful artifact:
  - task-by-task percentage estimates;
  - prompt summaries;
  - notes on AI contribution.
- This makes a good concrete screenshot or link.
- It shows academic integrity was designed into the workflow, not added later.

### Story: the "agent one-shot" moment

- This is the most memorable learning-boundary anecdote.
- The emotional arc is good:
  - I wanted to accelerate;
  - the system became powerful;
  - then I realized I needed brakes.
- Use as the hinge between homework workflow and final project autonomy.

### Story: the m_type dispatch bug

- A nice technical debugging story:
  - first CUDA engine was "correct" enough to run but used wrong dispatch path;
  - fixing engine type was more important than optimizing kernels at that stage.
- Lesson:
  - before optimizing, verify that the system is actually measuring what you
    think it is measuring.

### Story: managed memory regression

- CUDA Unified Memory sounded like the right abstraction, but first regressed.
- It became useful only after understanding residency/access patterns.
- Good bridge to the "unified memory crutch" idea:
  - abstractions help;
  - they do not remove architecture.

### Story: the 500^3 result

- Best evidence for the openEMS conclusion.
- Kernels: about 67 ms/step.
- Full CUDA timestep: about 3284 ms/step.
- Message:
  - the GPU did its part;
  - the application interface dominated.

### Story: economic limit of autonomous agents

- The final report mentions an unconstrained freerun cost spike.
- Use carefully if included:
  - not as spectacle;
  - as a lesson that autonomy needs budget boundaries, rate limits, and
    observability.
- Could be useful for the article if you want to discuss practical agent ops.

### Story: "verification makes autonomy possible"

- This links homework, RCS, and CUDA:
  - homework: Slurm outputs and attribution;
  - RCS: Mie validation;
  - CUDA: CPU/CUDA field comparison and benchmarks.
- Strong generalizable thesis.

---

## Candidate Article Structure

1. **Intro: A course policy that made honest experimentation possible**
2. **Building an agent environment, not just using a chatbot**
3. **When the homework workflow became too capable**
4. **Turning the same system toward autonomous CUDA optimization**
5. **What the CUDA project found**
6. **The bigger lesson: local optimization is cheap, architecture is not**
7. **What I would build differently next time**
8. **Links / try it**

---

## Candidate Image / Embed Assets

Use existing public repo assets where possible:

- `docs/homework-workflow.md` Mermaid diagrams:
  - agent environment diagram;
  - static truth / memory / skills diagram;
  - assignment loop diagram.
- `FinalProject/results/plots/fig10_agent_workflow.png`
  - manager/subagent optimization workflow.
- `FinalProject/results/plots/fig1_speedup_progression.png`
  - optimization history.
- `FinalProject/results/plots/fig7_kernel_fraction.png`
  - strongest "kernel is not the bottleneck" figure.
- New diagram to render:
  - manager with periodic status tick and three optimization agents.

---

## Links To Include (go in pinned comment, not post body)

- Public course-workflow/final-project repo:
  - https://github.com/lpurdy01/repo759_public
- Homework workflow narrative:
  - https://github.com/lpurdy01/repo759_public/blob/main/docs/homework-workflow.md
- CUDA/openEMS final project:
  - https://github.com/lpurdy01/repo759_public/tree/main/FinalProject
- RCS repo:
  - https://github.com/lpurdy01/rcs
- RCS GPU/openEMS follow-on report:
  - https://lpurdy01.github.io/rcs/gpu_openems_report.html
