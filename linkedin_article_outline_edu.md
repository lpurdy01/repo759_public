# LinkedIn Article Outline — Education: Agentic Learning in a Real Course

**Companion piece:** `linkedin_article_outline_eng.md` (engineering/optimization story)  
**Master outline:** `linkedin_article_outline.md`

---

## Target Audience

- Students and recent graduates figuring out how to use AI honestly in coursework
- Educators and professors designing AI policy for technical courses
- EdTech practitioners and learning engineers
- People reacting to the "agentic AI can complete whole courses" discourse
- Hiring managers curious what "AI fluency" actually looks like in a new grad

Keep technical references brief and always serve the pedagogical point. This
audience does not need to know what CUDA or openEMS is.

---

## Publication Strategy (Three-Piece Format)

1. **Short post** — hook on the "agent one-shot" tension. No links in body.
   End with a question aimed at educators and students (e.g., "How do you decide
   where the automation boundary should be in your own learning?"). Seed first-60-
   minute engagement from your network.

2. **LinkedIn article** — full spine below.

3. **First pinned comment** — all external links:
   - https://github.com/lpurdy01/repo759_public
   - https://github.com/lpurdy01/repo759_public/blob/main/docs/homework-workflow.md
   - Visuals from `linkedin_assets/`: `edu_attribution_template.png`,
     `edu_workflow_context.png`, `edu_workflow_layers.png`,
     `edu_workflow_assignment.png`, and the study-room header once finalized
   - Engineering companion article (link when published)

### Hashtags (3-5 max — classification signals, not browsable streams)

```
#AgenticLearning  #AIEducation  #ContextEngineering  #AcademicIntegrity  #FutureOfWork
```

---

## Editorial Direction: Trending Vocabulary

**"Agentic learning"** — UPCEA and Inside Higher Ed use this as of early 2026
for AI that drives active learning rather than passive content delivery. Your
workflow is a concrete implementation.

**"Context engineering"** — the 2026 replacement for "prompt engineering."
Your CLAUDE.md / AGENTS.md system is context engineering applied to coursework.
Readers who know the term recognize what you built; readers who don't learn it.

**"Vibe coding"** as foil — Collins Dictionary 2025 Word of the Year. The
contrast: vibe coding = surrender to the flow; what you built = accountable,
boundary-enforced, verifiable.

**"AI fluency"** — emerging as a graduation-standard concept. Frame the outcome
as genuine AI-systems fluency: not "I used AI" but "I know how to design an
environment that makes AI accountable."

**"Attribution as engineering constraint"** — attribution turned AI use from a
hidden shortcut into something auditable and discussable.

**Contrarian hook:**
> *I had an agent nearly complete my coursework — and that's when I actually
> started learning.*

---

## Articles This Piece Is Written In Context Of / Addresses

- **Inside Higher Ed, Feb 2026** — "Agentic AI Can Complete Whole Courses. Now
  What?" — This article is the constructive answer: what accountable agent use
  looks like when you design around it rather than ban it.

- **WCET Frontiers, March 2026** — "Agentic AI, Academic Integrity, and the
  Question We Are Avoiding" — Your workflow is a practical answer to the open
  question this piece leaves hanging.

- **Harvard Gazette, April 2026** — "Vibe coding may offer insight into our AI
  future" — Grounds the "honest experiment" framing in mainstream discourse.

- **UPCEA / Inside Higher Ed, Jan 2026** — "The Rise of the Agentic AI University
  in 2026" — Names agentic learning as an emerging concept; positions this as
  ahead of the wave.

- **Robin Moffatt** — "Claude the Instructor" — One of the ideas floating around
  at the time; worth a brief mention to show the article exists in a broader
  conversation.

---

## One-Line Thesis

> You can design coursework where agents accelerate the mechanics and the student
> still owns the understanding — but only if you build the environment
> deliberately, not accidentally.

---

## Short Post Candidate

Around week five of my HPC course, I realized the system I'd built could nearly
run the whole homework pipeline without me. Import assignment, write code, submit
jobs, collect outputs, compose submission. I watched it and thought: this is
technically impressive. And also: I need to turn it down.

The course explicitly allowed AI/LLM tools with per-problem percentage
attribution and short prompt summaries. That policy made honest experimentation
possible. I used it to build a repo-level agent environment — not a chat window,
but a system: durable context, distilled rules, cluster-safe scripts, feedback
loops, attribution records, correctness checks. The agent was the model plus the
workspace plus everything around it.

When the pipeline got too capable, the answer was not to abandon the tools. It
was to decide where the automation boundary had to be so that the learning was
still mine. Conceptual analysis. Explaining the code. Interpreting the results.
Those stayed human-authored or heavily reviewed.

The semester lesson: AI fluency is not "use AI." It is knowing how to design the
environment, set the boundary, and decide what you still have to understand
yourself.

---

## Article Spine

### 1. A course policy that made honest experimentation possible

- Thank Dan Negrut and ME/CS/ECE 759.
- The policy: AI tools allowed, per-problem percentage attribution required,
  prompt summaries required when applicable, and students remained responsible
  for correctness and explanation.
- Frame as unusually practical — most courses were banning or ignoring; this one
  created an accountability structure.
- What attribution did: turned AI use from a hidden shortcut into an engineering
  constraint. Made it discussable. Made it auditable.
- Tone: grateful, not defensive. The policy is the enabling condition for
  everything that follows.

> The policy did something important: it turned AI use from a hidden shortcut
> into an engineering constraint.

### 2. Agent as teacher, not substitute

- Early design goal: can the agent help me learn, rather than help me skip?
- Inspired partly by Robin Moffatt's "Claude the Instructor" — instructing the
  agent to teach and preserve learning rather than just produce output.
- The implementation required a second design decision: how do you make AI
  contribution visible? The answer was attribution as a workflow artifact, not
  an afterthought.
- **Attribution template:** use `linkedin_assets/edu_attribution_template.png`
  as the concrete visual.
  Each submission included a per-task record:
  ```
  Task: parallel reduction / prefix-sum implementation
  AI contribution: ~70%
  What I verified / reviewed: CPU reference match, kernel behavior, analysis text
  Prompt summary: implement the CUDA approach and explain the tradeoffs
  Human-authored sections: conceptual analysis and final submission writeup
  ```
  This forced reflection on what was actually understood versus merely approved.
  It also made the work discussable — with TAs, in review, with yourself.
- What the agent did: retrieve course material, write and explain code, run
  workflows, profile and optimize, help explain concepts in context.
- What you retained: designing the environment, setting the learning boundary,
  deciding what counted as understanding, writing and reviewing conceptual
  analysis.

### 3. The study room: what "building the context" actually meant

The core insight behind the whole approach is that a chat session has no durable
state. The model is not the agent. The model plus its environment is the agent.

**Graphic:** use the study-room header once finalized
(`linkedin_assets/edu_study_room.png` / `edu_header.png`). Until then,
`linkedin_assets/edu_study_room_wireframe.png` captures the intended composition:
an agent situated in a study room with labeled artifacts around it — textbooks
(permanent truth: assignment specs, lecture extracts), a notebook (distilled
memory: CLAUDE.md, AGENTS.md, docs), a desk with scripts (executable process:
repeatable Slurm and analysis tools), a test sheet (feedback loops: correctness
checks, benchmark outputs, plots), and a citation log (attribution: transcripts,
percentage records). Contrast with a second panel: a student copy-pasting into
ChatGPT with none of these.

The caption: the difference between an agent that can one-shot a homework
pipeline and a student using a chat window is not the model. It is everything
around the model.

**Term to own:** *scaffolded agent workspace*. This avoids the physical-body
implication of "embodiment," keeps the education-theory resonance of
scaffolding, and makes the article's central claim concrete: the learning system
was not just a model, but a model situated inside durable context, tools,
feedback, and attribution.

- What made it compound: each assignment improved the environment for the next.
  Most students were still copy-pasting into ChatGPT. This treated the repo
  itself as the agent environment. That shift made work scale.
- Note the vocabulary: what you built is what practitioners now call context
  engineering. You arrived at the primitives independently, before the term
  settled.

### 4. The "agent one-shot" moment (the central story)

Around HW05, a single prompt plus the accumulated environment let the agent
nearly run the entire pipeline: read and import the assignment, produce working
code, submit jobs, collect outputs, compose submission artifacts.

This was a turning point with two distinct reactions:

1. *Technically impressive* — the environment had become genuinely powerful.
2. *Pedagogically dangerous* — if I approved everything without engaging, the
   learning was gone.

The response was scope control, not abandonment. Agents continued handling
mechanical implementation, profiling, and iteration. Conceptual explanation and
final analysis remained human-authored or required genuine engagement before
approval.

This is the article's central tension. It is not a story about AI failure or AI
magic. It is a story about designing a boundary under pressure — and noticing
that without deliberate design, automation will happily consume the learning
process along with the drudgery.

> The first surprise was that the workflow worked. The second surprise was that
> working too well created a learning-boundary problem.

### 5. The part people don't talk about: autonomous agents on a university server

At some point I was sitting at my desk watching an agent write code, submit it
to the university's compute cluster, and run it — without me reading a single
line of that code first.

That is a genuinely uncomfortable thing to admit. It is also, at a certain scale
of experimentation, probably inevitable. The agents were fast. The iteration
loop was tight. Reading every generated file before execution would have
eliminated most of the velocity gain.

What made it responsible was not trust. It was constraints. The agents could not
just run any command on the cluster. Everything went through a gateway I
controlled — a restricted interface that accepted only specific approved job
shapes, enforced time and resource limits, and blocked anything that looked like
a login-shell command. The agent could propose. It could not act outside the
channel.

This became especially important during autonomous optimization, when agents were
running back-to-back iterations without direct supervision. The gateway was not
a technicality. It was the thing that made autonomous operation on shared
infrastructure defensible.

The general lesson is not specific to HPC: if you are going to let agents act,
design the channel before you need it.

### 6. Verification is what made the autonomy possible

Without a way to check the output, approving an agent's work is just guessing.

The attribution templates were one form of verification — forcing explicit
reflection on what was understood. Correctness tests were another — Slurm job
outputs, plots, field comparisons — giving something concrete to check before
calling a result acceptable. Both made it possible to move faster without losing
the thread of accountability.

Generalizable thesis: if you cannot verify a task, you should not automate it.
If you can verify it, agents can search the space much more quickly than you can
alone.

### 7. What the semester actually taught

The technical content — GPU programming, HPC workflow, electromagnetic simulation
— was the course material. But the layer underneath was a set of skills that do
not appear in any syllabus yet:

How to define what counts as a source of truth for an agent. How to design a
feedback loop that the agent can close without supervision. How to set a
boundary that preserves your own engagement without eliminating the tool's value.
How to know, at the end, what you understand versus what you merely approved.

These are not prompt-writing skills. They are environment-design skills.
AI fluency, as it's beginning to be called in higher education, is not the
ability to get a good answer from a chat window. It is the ability to build a
system where the agent is accountable and the human is still doing something
irreplaceable.

### 8. Closing

This semester was not "AI did my homework." It was an experiment in what
accountable, verifiable agentic learning can look like inside a real HPC course,
under a policy that required attribution, prompt disclosure, and responsibility
for correctness and explanation.

The repo is public because the process is the artifact — workflow documentation,
attribution templates, scripts, and the record of what was human-directed and
what was AI-assisted. If you are building something similar, it may be useful.

For readers interested in what happened when the same system was turned toward
autonomous CUDA optimization — and what the agents found when they hit the limits
of both application architecture and their own comprehension — that story is in
the companion engineering article.

> I do not think the takeaway is that students should hand coursework to agents.
> The takeaway is that courses can define honest constraints around AI use, and
> students can build environments where agents accelerate the mechanics while the
> human still owns the understanding.

**Closing CTA question:**  
"How do you decide where the automation boundary should be in your own learning?"

---

## Candidate Article Structure

1. A course policy that made honest experimentation possible
2. Building an agent environment, not just using a chatbot
3. The study room: what context engineering looks like in practice *(graphic)*
4. When the homework pipeline became too capable
5. The part people don't talk about: autonomous code on a university server
6. Verification is what made the autonomy possible
7. What the semester actually taught
8. Companion: what happened when the same system met autonomous CUDA optimization

---

## Candidate Image Assets

- **Study room graphic / education header** — use final
  `linkedin_assets/edu_study_room.png` / `edu_header.png` when available.
  Current planning asset: `linkedin_assets/edu_study_room_wireframe.png`.
- `docs/homework-workflow.md` Mermaid diagrams — agent environment, assignment
  loop, static truth / memory / skills. Rendered assets already exist as
  `linkedin_assets/edu_workflow_context.png`,
  `linkedin_assets/edu_workflow_layers.png`, and
  `linkedin_assets/edu_workflow_assignment.png`.
- Attribution template visual: `linkedin_assets/edu_attribution_template.png`.

---

## Cross-Reference

The CUDA optimization story — local minimum finding, two walls (application
architecture and agent comprehension), manager/subagent loop, 500³ architectural
result — lives in `linkedin_article_outline_eng.md`. Close with a pointer to it.
