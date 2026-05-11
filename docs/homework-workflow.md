# Homework Workflow

This document describes the public version of the homework workflow from the
private course repository. It is included to show the process and infrastructure,
not to distribute homework solutions or course-only materials.

For a GitHub reader, the important point is that this was not just "LLM usage."
It was an engineered workspace: context, rules, scripts, verification, and
attribution were all treated as first-class parts of the system.

## Philosophy

Using agents for homework is unconventional, and I did not want the workflow to
collapse into "paste problem into chatbot, paste answer back out." The repo was
designed around a different premise: the agent should operate inside a structured
learning environment where its actions are grounded, constrained, verified, and
attributed.

At the start of the course, there was public discussion around the idea that a
college course could distribute an `AGENTS.md` file with the assignment repo so
the coding agent was explicitly instructed to teach, check understanding, and
avoid simply doing all the work. One reference point for that idea was Robin
Moffatt's "Claude the Instructor" post:

<https://rmoff.net/2026/02/20/claude-the-instructor/>

The workflow in this repo grew from that same design space. I wanted agents to
automate parts of the work that seemed less durable as future skills:
information retrieval, boilerplate code writing, performance evaluation, and
iterative optimization. I still wanted to leave the course with an understanding
of the concepts, so the workflow reserved conceptual explanations, result
interpretation, and final homework analysis for manual review and writing.

That split is visible in the submission template: sections tagged `LEVI` were
the places where I expected myself to explain what the code did, why results
looked the way they did, and what I learned from the exercise.

## Agent Design Model

A plain LLM chat has no durable state. The model is static, the chat is
ephemeral, and each new chat starts without memory of the previous one. Even a
single long chat is limited by its context window: a task can only scale as far
as the right context can fit and remain usable.

The durable part is outside the chat: the workspace, information sources,
scripts, rules, and feedback tools the agent can access. In this workflow, the
agent was not just "the model." The agent was the combination of:

- an LLM session;
- the repository;
- uneditable truth sources;
- distilled repo rules and memory;
- executable scripts;
- Slurm/Euler feedback loops;
- transcript capture;
- attribution records;
- human review.

That is the system an operator actually engineers.

```mermaid
graph TB
    subgraph Context["Context Fed to LLM"]
        GT["Permanent Ground Truth<br/>assignment specs · lecture context · course repo"]
        DM["Distilled Memory<br/>AGENTS.md · CLAUDE.md · docs/"]
        WS["Repository Workspace<br/>HWXX/ · evolving notes"]
    end

    LLM(["LLM Session<br/>(Claude Code)"])

    subgraph Actions["Actions"]
        SK["Scripts and Skills"]
        SL["Slurm Jobs<br/>(Euler GPU nodes)"]
    end

    subgraph Artifacts["Artifacts and Records"]
        RES["Results and Plots"]
        TR["Transcripts"]
        AT["Attribution Files"]
    end

    HR["Human Review<br/>and Conceptual Analysis"]

    GT --> LLM
    DM --> LLM
    WS --> LLM
    LLM --> SK
    LLM --> TR
    LLM --> AT
    SK --> SL
    SL --> RES
    RES --> WS
    TR --> HR
    AT --> HR
    RES --> HR
    HR --> LLM
```

In practical terms, this meant the repository carried much of the intelligence
that a normal chat session forgets: where trusted context lived, how cluster
work had to be run, how outputs were verified, how submissions were composed,
and how agent contributions were recorded.

## What A Good Agent Needs

The workflow treated an effective agent as needing several kinds of support:

- Permanent ground truth: assignment specs, public course repo materials, lecture
  extracts, and project documentation.
- Mutable distilled memory: `AGENTS.md`, `CLAUDE.md`, repo docs, and evolving
  notes that summarized how work should be done.
- Tools and skills: scripts for initializing homework folders, converting
  transcripts, exporting reports, profiling CUDA kernels, and interacting with
  Euler safely.
- Feedback paths: Slurm jobs, output files, plots, correctness checks, profiler
  reports, and human-written analysis.
- Traceability: transcript capture and attribution files showing what the agent
  did and how much of the final result was human-guided.

All of these are in support of "context engineering". With a chat LLM interface you are responsible for making sure the context of the agent has correct and relevant information so it can effectively accomplish its task. Then you copy and paste feedback to develop and refine. 
In an agentic workflow the agent is responsible for its own context engineering, and the quality of the context it can build for itself is dependent on the enviornmnet it is within, and the tools it has access to. 


Over the time period (Q1 2026) that I was completing this course best practices and methods to accomplish the LLM's memory and refrence information was still being discussed. I thought RAG would be excessive and burdensom for this scale of project, and skills were only added to Claude Code a month before the semester started, so I built my own versions of the core primatives: 

- static truth souces
- knowledge distilations and memory
- skills / mostly-static process memory

```mermaid
flowchart LR
    subgraph A["Static Truth Sources"]
        direction TB
        a1["context_submodules/<br/>assignment specs"]
        a2["lecture extracts"]
        a3["public course repo"]
    end
    subgraph B["Knowledge Distillations and Memory"]
        direction TB
        b1["AGENTS.md"]
        b2["CLAUDE.md"]
        b3["docs/ operational rules"]
    end
    subgraph C["Skills and Process Memory"]
        direction TB
        c1["scripts/ workflows"]
        c2["submission templates"]
        c3["Slurm execution patterns"]
    end
    LLM(["LLM Context Window"])
    A --> LLM
    B --> LLM
    C --> LLM
```

Later public writing, such as Andrej Karpathy's LLM context-window notes, gave cleaner language to the same basic idea:

<https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f/revisions>

This workflow built local versions of those ideas using ordinary repository
structure: context folders, docs, scripts, templates, and repeatable
verification loops.

Where it fell short was in define relationship structures. On the next agentic framework I setup I think I will define skills using the standard structure, and add a relationship standard to the knowledge system as the llm-wiki concept describes. Zettelkesten notes help humanss start to structure their refrence and relation knowledge maps, and current research looks like it helps LLMs too. 

## Repository Roles

The private repo used these directories as part of the agent environment:

- `context_submodules/`: uneditable or high-trust reference material. This
  included assignment specs, lecture context, and the public course support repo.
- `docs/`: LLM-derived operational rules, Euler safety notes, repo structure
  descriptions, and deeper process memory.
- `AGENTS.md` and `CLAUDE.md`: surface-level entry instructions that agents read
  before acting.
- `scripts/`: executable skills for transcript capture, report export,
  assignment initialization, and lecture-context extraction.
- `templates/`: structured forms for attribution and submissions.
- `HWXX/`: flat assignment working directories.
- `attribution/`: task-by-task human/AI contribution records.
- `transcripts/`: captured action traces from agent sessions.
- `submissions/`: final prose and PDF drafts prepared for submission.

This public repo keeps that shape, but omits private homework content.

## Assignment Loop

The private homework loop was:

1. Convert assignment specs and lecture content into agent-readable formats.
2. Initialize `HWXX/`, attribution, submission, and transcript directories.
3. Develop locally with the agent operating inside the repo context.
4. Transfer only required source files and Slurm scripts to Euler with `scp`.
5. Run custom code only through `sbatch` on compute nodes.
6. Download outputs and generate plots locally.
7. Record attribution and prompt summaries.
8. Cache the transcript for action traceability.
9. Manually write or heavily review conceptual explanations and analysis.
10. Export the final Markdown submission to PDF.

```mermaid
flowchart TD
    A["1. Convert specs and lecture<br/>to agent-readable formats"] --> B["2. Initialize HWXX/<br/>attribution and transcripts"]
    B --> C["3. Develop locally<br/>with agent in repo context"]
    C --> D["4. SCP source files to Euler"]
    D --> E["5. Run via sbatch<br/>on GPU compute nodes"]
    E --> F["6. Download outputs<br/>and generate plots"]
    F --> G["7. Record attribution<br/>and prompt summaries"]
    G --> H["8. Cache transcript"]
    H --> I["9. Manually write<br/>conceptual analysis"]
    I --> J["10. Export Markdown<br/>submission to PDF"]
    J -.->|next assignment| A
```

## Scope Control

The workflow evolved during the course. Through the early assignments, I was
closely supervising the agent and building infrastructure while completing the
work. Around HW05, the infrastructure had become strong enough that an agent
could nearly run the whole pipeline from assignment import to submission. That
was technically interesting, but it also made the learning boundary too loose.

After that point, the process needed tighter scope control: agents could help
with code, profiling, performance evaluation, and mechanical composition, but I 
kept more of the conceptual analysis and explanation work manual. The goal was
not maximum automation. The goal was an accountable learning workflow where
automation handled friction while I still had to understand the ideas.

## Academic Integrity

The workflow was designed to make AI use visible rather than hidden:

- attribution files recorded estimated human and AI contribution by task;
- transcript files preserved prompts, tool calls, and decision trails;
- submission templates marked which sections needed human explanation;
- Slurm output and generated plots provided verification artifacts;
- final analysis sections were written or reviewed for personal understanding.

The public repo omits the private homework artifacts, but keeps the mechanism so
the approach can be inspected without redistributing restricted course content.

## Portfolio Takeaway

The interesting skill demonstrated here is not that an agent can write code. The
interesting skill is designing the environment around the agent: deciding what
information is authoritative, what actions are allowed, how feedback returns to
the system, where human judgment stays in the loop, and how the final work
remains explainable after the chat session is gone.
