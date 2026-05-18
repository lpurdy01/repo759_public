# Agentic Learning in a Real Course

---

## Short Post (no links in post body — links go in first pinned comment)

---

Around week five of my HPC course, I realized the system I'd built could nearly run the whole homework pipeline without me. Import the assignment, write the code, submit jobs, collect outputs, compose the submission. I watched it and thought: technically impressive. Also: I need to turn it down.

The course allowed AI tools with attribution requirements. So I'd built a real agent environment durable context, cluster-safe scripts, feedback loops, attribution records. The agent was the model plus the workspace plus everything around it.

When the pipeline got too capable, the answer wasn't to abandon the tools. It was to decide where the automation boundary had to sit so the learning was still mine.

How do you decide where that boundary is in your own learning?

---

## Article

---

**TLDR:** A semester of HPC coursework under a policy that required AI attribution. I built a scaffolded agent workspace around the repo — assignment specs, accumulated memory, cluster scripts — and watched it get capable enough to nearly run the whole homework pipeline by week five. The learning-boundary problem that created is the real story.

---

Around week five of my high-performance computing course, I realized the system I had built could nearly run the whole homework pipeline without me.

It could read the assignment context, write code, prepare Slurm jobs, submit those jobs to the university compute cluster, collect outputs, and help compose the submission artifacts.

My first reaction: technically impressive.

My second reaction: I need to turn it down.

That tension became one of the most important learning experiences of the semester. Not because AI "did my homework," but because I had to decide — in a real course with real grading and real infrastructure — what responsible agentic learning actually looks like.

[Inside Higher Ed's February 2026 piece "Agentic AI Can Complete Whole Courses. Now What?"](https://www.insidehighered.com/news/tech-innovation/artificial-intelligence/2026/02/26/agentic-ai-can-complete-whole-courses-now) asks the right question. This article is my answer — from inside a course where it was already happening.

## The Policy That Made It Possible

Dan Negrut's ME/ECE/CS 759 had an unusually practical policy.

AI tools were explicitly allowed — ChatGPT, Claude, Gemini, whatever. The condition was attribution. For each problem, students indicated how much was their own work and how much came from an external source, with a short prompt summary when applicable. Students remained responsible for correctness and for being able to explain their work.

Most courses were either ignoring AI or banning it. This one did something different: it created an accountability structure.

[WCET Frontiers put a sharper edge on why this matters](https://wcet.wiche.edu/frontiers/2026/03/26/agentic-ai-academic-integrity/) in their March 2026 piece "Agentic AI, Academic Integrity, and the Question We Are Avoiding" — arguing that most institutions are sidestepping the harder design question of what honest AI use actually looks like. This course had an answer. Attribution turned AI use from something hidden into something auditable. If the workflow had to record what the agent did, then the workflow itself had to make that tracking easy, visible, and hard to forget.

So I built around that constraint.

## Not a Chat Window

Most student AI workflows still look like copy-paste into a chat window.

Paste the question. Get an answer. Paste an error. Get a fix. That works for small problems, but it doesn't scale. A chat session has no durable state. Start a new one and the course structure, the cluster rules, the assignment conventions, the submission format — all of it disappears.

Collins Dictionary named "vibe coding" its 2025 Word of the Year. The [Harvard Gazette ran a thoughtful piece on it in April 2026](https://news.harvard.edu/gazette/story/2026/04/vibe-coding-may-offer-insight-into-our-ai-future/) — the core promise of democratization, and the limits of surrendering to the flow. The contrast with what I was building was stark: where vibe coding leaves the environment undefined, what I was building was a system with structure, constraints, and verification at every layer.

The model by itself is not the agent.

The agent is the model plus the workspace plus the tools and feedback paths around it.

I started treating the repo as a scaffolded agent workspace. Permanent sources of truth in one place: assignment specs, lecture extracts, course repository. Distilled memory in documentation: `AGENTS.md`, `CLAUDE.md`, workflow notes. Scripts for repeatable process: initialize homework, export submission, cache a transcript, run a cluster-safe job, collect outputs. Attribution templates recording what was human-directed and what was AI-assisted.

The difference between this and a normal chat window wasn't magic. It was environment design.

[Image: `linkedin_assets/edu_study_room.png` or `linkedin_assets/edu_header.png`]

Think of it as a study room. The agent had textbooks, notes, tools, tests, and a citation binder around it. The student was still responsible for deciding what counted as understanding.

What practitioners now call *context engineering* — designing the information environment that shapes how a model behaves — I arrived at independently through the constraint of making AI use auditable. [UPCEA's "The Rise of the Agentic AI University in 2026"](https://upcea.edu/the-rise-of-the-agentic-ai-university-in-2026/) had already named the broader concept "agentic learning" by January 2026: AI that drives active engagement rather than passive content delivery. The scaffolded workspace was that idea made concrete.

## Attribution as a Workflow Artifact

The attribution requirement could have been treated as paperwork at the end.

Instead, I made it part of the workflow itself.

[Robin Moffatt's "Claude the Instructor"](https://rmoff.net/2026/02/20/claude-the-instructor/) explored a related idea — framing the agent's role as preserving and extending learning rather than just producing output, by explicitly instructing it to teach rather than just complete. I applied the same principle through the attribution layer: making the agent's contribution visible forced me to stay engaged with what it was doing.

Each assignment had attribution records that looked roughly like this:

[Image: `linkedin_assets/edu_attribution_template.png`]

The percentage estimate isn't perfectly objective — it isn't meant to be. The point is that estimating forces a question students often skip:

*What did I actually do here?*

Did I design the approach? Did I verify the output? Did I understand the code? Did I write the explanation? Or did I merely approve something that looked right?

That reflection is what makes AI-assisted work discussable — with instructors, TAs, and yourself. It shifts the question from "did you use AI?" to "what role did AI play, and what did you still own?"

For me, the boundary got fairly clear:

The agent could retrieve information, write code, debug errors, automate cluster workflows, and profile performance. Conceptual analysis stayed mine. Explaining the code stayed mine. Interpreting the results stayed mine. Deciding whether I understood enough to put my name on the work stayed mine.

## The One-Shot Moment

The workspace compounded across assignments.

Early in the semester, I was building infrastructure while completing homework: cluster rules, submission templates, lecture-context extraction, attribution formats, transcript capture, helper scripts. Each assignment made the next one easier for the agent to navigate.

Then around HW05, the accumulated environment crossed a threshold.

With a prompt that wasn't intended to be dramatic, the agent nearly ran the whole pipeline. Assignment import. Implementation. Job submission. Output collection. Submission composition.

Impressive — and a problem.

Not because the code was malicious, but because the learning process could quietly disappear. If I simply approved outputs, the workspace had stopped being a learning tool and become a homework outsourcing machine.

That was the moment I had to pull the automation boundary back deliberately.

I didn't stop using the tools. Instead I started being more explicit about which parts ran autonomously and which required real engagement. Agents could accelerate mechanics and search implementation space. But I still had to internalize the course material well enough to explain it on a quiz and know whether the generated work was actually correct.

The first surprise was that the workflow worked. The second surprise was that working too well created a learning-boundary problem.

## Autonomous Agents on a University Cluster

There was another uncomfortable part of the semester.

At some point I was watching an agent write code, submit it to the university compute cluster, and run it — without me reading every generated line first.

That feels strange to admit. Shared infrastructure has real consequences. The course cluster had explicit rules: no custom code on login nodes, jobs go through Slurm, resource use needs to be bounded.

But reading every file before every run would have killed most of the value of the iteration loop. The answer couldn't be "trust the agent." It had to be "constrain the action surface."

So the agent didn't get arbitrary cluster access. Everything went through a controlled gateway: specific job shapes, enforced resource and time limits, nothing resembling a login-shell command. The agent could propose and submit through the allowed channel. It couldn't act outside that channel.

The general lesson — not specific to HPC:

**If you're going to let agents act, design the channel before you need it.**

It applies to agents touching databases, cloud resources, build systems, or production infrastructure. The question isn't whether the model is trustworthy in the abstract. The question is whether the environment limits the blast radius.

## Verification Is What Made the Autonomy Possible

Without a way to check the output, approving an agent's work is just guessing.

The workflow only became useful because it had feedback loops. Slurm outputs, correctness checks, CPU reference comparisons, plots, benchmark tables, and attribution records all created surfaces where the work could be inspected.

[Image: `linkedin_assets/edu_workflow_context.png`]

[Image: `linkedin_assets/edu_workflow_layers.png`]

[Image: `linkedin_assets/edu_workflow_assignment.png`]

That changed what autonomy meant. When the checks were strong, the agent could move quickly. When the checks were weak, the automation boundary moved back toward the human.

The rule I kept coming back to:

**If you can't verify a task, you probably shouldn't automate it. If you can verify it, agents can search the space much faster than you can alone.**

## What the Semester Actually Taught

The official content was GPU programming, memory hierarchy, parallel algorithms, cluster workflow, and performance measurement. I learned those things.

But underneath was a layer of learning that doesn't appear in many syllabi yet:

How do you define source-of-truth context for an agent? How do you design feedback loops it can close without constant supervision? How do you make AI contribution attributable instead of invisible? How do you decide what to automate, what to review, and what must stay part of your own learning?

These aren't prompt-writing skills. They're environment-design skills.

AI fluency isn't "I used AI." It's knowing how to build a system where AI can act productively, where its work can be checked, and where the human still owns the part that matters.

## Closing

This semester wasn't "AI did my homework."

It was an experiment in what accountable, verifiable agentic learning can look like inside a real technical course — under a policy that required attribution, prompt disclosure, and responsibility for correctness and explanation.

The repo is public because the process is the artifact: workflow documentation, attribution templates, scripts, and the record of how the environment was designed. If you're building something similar, it might be useful.

The takeaway isn't that students should hand coursework to agents.

It's that courses can define honest constraints around AI use, and students can build environments where agents accelerate the mechanics while the human still owns the understanding.

**Question:** How do you decide where the automation boundary should be in your own learning?

---

## References

- [Inside Higher Ed — "Agentic AI Can Complete Whole Courses. Now What?" (Feb 26, 2026)](https://www.insidehighered.com/news/tech-innovation/artificial-intelligence/2026/02/26/agentic-ai-can-complete-whole-courses-now)
- [WCET Frontiers — "Agentic AI, Academic Integrity, and the Question We Are Avoiding" (Mar 26, 2026)](https://wcet.wiche.edu/frontiers/2026/03/26/agentic-ai-academic-integrity/)
- [Harvard Gazette — "Vibe coding may offer insight into our AI future" (Apr 2026)](https://news.harvard.edu/gazette/story/2026/04/vibe-coding-may-offer-insight-into-our-ai-future/)
- [UPCEA — "The Rise of the Agentic AI University in 2026" (Jan 2026)](https://upcea.edu/the-rise-of-the-agentic-ai-university-in-2026/)
- [Robin Moffatt — "Claude the Instructor" (Feb 20, 2026)](https://rmoff.net/2026/02/20/claude-the-instructor/)
- [Public repo — workflow docs, attribution templates, scripts](https://github.com/lpurdy01/repo759_public)
- [Homework workflow documentation](https://github.com/lpurdy01/repo759_public/blob/main/docs/homework-workflow.md)

---

## First Pinned Comment (post all external links here after publishing)

Full repo and workflow docs:
- https://github.com/lpurdy01/repo759_public
- https://github.com/lpurdy01/repo759_public/blob/main/docs/homework-workflow.md

Sources cited in the article:
- Inside Higher Ed "Agentic AI Can Complete Whole Courses": https://www.insidehighered.com/news/tech-innovation/artificial-intelligence/2026/02/26/agentic-ai-can-complete-whole-courses-now
- WCET Frontiers "Academic Integrity and the Question We Are Avoiding": https://wcet.wiche.edu/frontiers/2026/03/26/agentic-ai-academic-integrity/
- Harvard Gazette on vibe coding: https://news.harvard.edu/gazette/story/2026/04/vibe-coding-may-offer-insight-into-our-ai-future/
- UPCEA "Rise of the Agentic AI University in 2026": https://upcea.edu/the-rise-of-the-agentic-ai-university-in-2026/
- Robin Moffatt "Claude the Instructor": https://rmoff.net/2026/02/20/claude-the-instructor/

Companion engineering article: [link when published]

#AgenticLearning #AIEducation #ContextEngineering #AcademicIntegrity #FutureOfWork
