# Repository Design & Agentic Workflow

This repository is designed for collaborative human-AI learning in an HPC course workflow. It supports both human interaction and agentic AI assistance while maintaining proper attribution.

## Table of Contents

- [Directory Structure](#directory-structure)
- [Euler Interaction Model](#euler-interaction-model)
- [Workflow Overview](#workflow-overview)
- [Transcript Capture](#transcript-capture)
- [Attribution System](#attribution-system)
- [Submission Workflow](#submission-workflow)
- [Scripts Reference](#scripts-reference)

---

## Directory Structure

```
repo759_public/
├── HW01/                    # Assignment code (graded by instructors)
├── HW02/                    # Flat structure, no subdirectories
├── ...
│
├── docs/                    # Documentation
│   ├── EULER_RULES.md       # Euler cluster usage guide
│   └── REPO_DESIGN.md       # This file
│
├── transcripts/             # Claude Code session transcripts
│   ├── HW01/                # Per-assignment transcripts
│   ├── HW02/
│   └── HW03/
│
├── attribution/             # Per-assignment attribution records
│   ├── HW01_ATTRIBUTION.md
│   └── HW02_ATTRIBUTION.md
│
├── submissions/             # Canvas submission drafts
│   ├── HW01_submission.md   # Markdown source
│   └── HW01_submission.pdf  # Exported PDF
│
├── templates/               # Templates for new assignments
│   ├── ATTRIBUTION_TEMPLATE.md
│   └── SUBMISSION_TEMPLATE.md
│
├── scripts/                 # Utility scripts
│   ├── session_to_markdown.py
│   ├── cache_session.py
│   └── export_submission.py
│
├── raw_docs/                # Raw notes and documentation
│
├── context_submodules/      # Course materials (submodule)
│   ├── CS_ECE_ME_759/       # General course docs
│   └── HW_Assignment_docs/  # Assignment specs (HWXX.md, HWXX.pdf)
│
├── AGENTS.md                # Agent quick-start (read this first)
└── team.txt                 # Team identifier for grading
```

---

## Euler Interaction Model

### Architecture

Code is developed **locally** and transferred to Euler via **SCP** for execution. There is **no git repo clone on Euler**. Each assignment gets a flat working directory on Euler.

```
Local (repo759_public/)              Euler (~/)
┌──────────────┐    scp →    ┌──────────────┐
│ HW04/        │ ──────────→ │ ~/HW04/      │
│  task1.cu    │             │  task1.cu     │
│  task1.sh    │             │  task1.sh     │
│              │   ← scp    │  Output.out   │
│  Output.out  │ ←────────── │  task1 (bin)  │
└──────────────┘             └──────────────┘
```

```mermaid
sequenceDiagram
    participant L as Local repo
    participant E as Euler Login Node
    participant C as Euler Compute Node

    Note over L: Write and review code locally
    L->>E: scp task1.cu task1.sh euler:~/HW04/
    L->>E: ssh euler — sbatch task1.sh
    E->>C: Slurm schedules GPU job
    C->>C: nvcc compile and run CUDA kernel
    C->>E: Write output files to ~/HW04/
    L->>E: ssh euler — squeue (poll status)
    L->>L: scp euler:~/HW04/ output back
    Note over L: Plot results and write analysis
    L->>E: ssh euler — rm compiled binaries
```

### Why SCP Instead of Git

- Euler only needs source files and scripts — not the full repo, submodules, or docs
- No git credentials or SSH keys needed on Euler
- Faster iteration cycle: edit locally → scp → sbatch → check output
- Avoids accidental pushes from Euler or merge conflicts
- Scales to multiple repos: any local project can scp to its own `~/ProjectName/` on Euler

### Euler Directory Convention

| Location | Purpose |
|----------|---------|
| `~/HW01/` | Assignment 1 working directory |
| `~/HW02/` | Assignment 2 working directory |
| `~/HWXX/` | Pattern for all assignments |

**Rules:**
- Always use `~/HWXX/` subdirectories — never scatter files in `~/` root
- Only keep source files, scripts, and current outputs on Euler
- Clean up compiled binaries when no longer needed
- Download output files to the local repo before cleaning

### Euler Transfer Commands

**Upload source files:**
```bash
ssh euler "mkdir -p ~/HW04"
scp HW04/task1.cu HW04/task1.sh euler:~/HW04/
# Or multiple files:
scp HW04/*.cu HW04/*.cuh HW04/*.sh euler:~/HW04/
```

**Submit and monitor job:**
```bash
ssh euler "cd ~/HW04 && sbatch task1.sh"
ssh euler "squeue -u your_username"
ssh euler "cat ~/HW04/TaskOutput.out"
```

**Download results:**
```bash
scp euler:~/HW04/TaskOutput.out HW04/
# Or multiple:
scp euler:~/HW04/*.out HW04/
```

**Clean up binaries on Euler (after downloading outputs):**
```bash
ssh euler "rm ~/HW04/task1 ~/HW04/task2"  # compiled binaries only
```

### Multi-Repo Scaling

This SCP model scales naturally. Any local project can use Euler by:

1. Choosing a directory name on Euler (e.g., `~/my-project/`)
2. Using `scp` to transfer source files
3. Using `ssh euler "cd ~/my-project && sbatch script.sh"` to run

The Euler home directory stays organized as a flat set of project directories, each containing only what's needed for execution.

---

## Workflow Overview

```mermaid
flowchart TD
    INIT["Initialize HWXX/ structure"] --> DEV["Develop locally with agent"]
    DEV --> EULER["SCP + sbatch on Euler GPU"]
    EULER --> RESULTS["Download outputs & generate plots"]
    RESULTS --> ATTR["Update attribution & cache transcript"]
    ATTR --> WRITE["Write conceptual analysis manually"]
    WRITE --> EXPORT["Export PDF & submit to Canvas"]
    EXPORT -.->|next assignment| INIT
```

### Starting a New Assignment

```bash
# Initialize assignment structure locally
python scripts/cache_session.py HW04 --init
```

This creates:
- `HW04/` - Code directory
- `attribution/HW04_ATTRIBUTION.md` - Attribution tracking (from template)
- `submissions/HW04_submission.md` - Canvas submission draft (from template)
- `transcripts/HW04/` - Session transcript folder

### During Work Sessions

1. **User authenticates SSH** (required each session):
   ```bash
   ssh euler
   ```

2. **Work collaboratively** with Claude Code — write code in `HWXX/`

3. **Transfer and test on Euler** (scp → sbatch → check output → scp back)

4. **Cache session** when reaching a milestone:
   ```bash
   python scripts/cache_session.py HW04
   ```

### Finalizing Submission

1. **Update attribution** in `attribution/HW04_ATTRIBUTION.md`

2. **Complete submission draft** in `submissions/HW04_submission.md`
   - Fill in analysis sections (marked with `<!-- LEVI: -->`)
   - Review AI assistant-assisted sections

3. **Cache final session**:
   ```bash
   python scripts/cache_session.py HW04 --final
   ```

4. **Export to PDF**:
   ```bash
   python scripts/export_submission.py HW04
   ```

5. **Git commit and push**:
   ```bash
   git add HW04/ attribution/ submissions/
   git commit -m "Complete HW04

   Co-Authored-By: AI assistant <noreply@anthropic.com>"
   git push
   ```

6. **Upload PDF to Canvas**

---

## Transcript Capture

Claude Code sessions are automatically saved to `~/.claude/projects/`. The scripts convert these to readable markdown.

### Commands

```bash
# List available sessions
python scripts/session_to_markdown.py --list

# Convert latest session
python scripts/session_to_markdown.py

# Convert specific session
python scripts/session_to_markdown.py <session-id>

# Convert all sessions
python scripts/session_to_markdown.py --all
```

### How It Works

- `session_to_markdown.py` reads JSONL files from Claude Code's project-session directory. The project key is derived from the checkout path by default and can be overridden with `CLAUDE_PROJECT_KEY`.
- Extracts user messages, assistant responses, and tool call summaries
- Outputs readable markdown with timestamps
- `cache_session.py` calls this internally and moves the result to `transcripts/HWXX/`

### Transcript Format

Transcripts include:
- Session metadata (ID, timestamps, message count)
- User messages
- Assistant responses
- Tool calls (summarized)

System prompts and internal thinking are excluded by default for readability.

---

## Attribution System

### Per-Task Attribution

Following course policy, each task includes:

```markdown
**Attribution:** Levi [X]% / AI assistant [Y]%

**Work breakdown:**
- **Levi's contribution:** [What you did]
- **AI assistant's contribution:** [What AI assistant did]

**Prompt summary:** [One sentence describing your prompt]
```

### Attribution Guidelines

| Scenario | Typical Split |
|----------|---------------|
| You provided raw content, AI assistant reformatted | Levi 80-90% |
| You described requirements, AI assistant implemented | Levi 30-40% |
| Collaborative back-and-forth | Levi 50% |
| AI assistant generated from minimal prompt | Levi 10-20% |
| You wrote code, AI assistant reviewed | Levi 90-95% |

### Edge Cases

- **Raw content reformatting**: If you gathered all information (e.g., from lectures) and AI assistant just structured it → You did the intellectual work, high Levi %
- **Boilerplate generation**: Standard scripts (Slurm, Makefile) → AI assistant higher %
- **Analysis sections**: Even with code assistance, analysis should reflect YOUR understanding

---

## Submission Workflow

### Markdown Tags

Use HTML comments to track who wrote what:

```markdown
<!-- LEVI: --> Your analysis here
<!-- CLAUDE: --> AI assistant-assisted content (review before submitting)
<!-- COLLAB: --> Collaboratively written
```

These are automatically removed during PDF export.

### Export Process

```bash
python scripts/export_submission.py HW04
```

This exports both `submissions/HW04_submission.md` and `attribution/HW04_ATTRIBUTION.md` to PDF.

**Local dependencies required:**
- `pandoc`
- `wkhtmltopdf`

Install with: `sudo apt-get install pandoc wkhtmltopdf`

---

## Scripts Reference

### cache_session.py

Caches current session and initializes assignment structure.

```bash
python scripts/cache_session.py HW04 [--init] [--final]
```

| Flag | Description |
|------|-------------|
| `--init`, `-i` | Initialize new assignment (creates dirs + templates) |
| `--final`, `-f` | Mark as final submission cache |

**What `--init` creates:**
- `HWXX/` directory
- `attribution/HWXX_ATTRIBUTION.md` (from template, with `[XX]` replaced)
- `submissions/HWXX_submission.md` (from template)
- `transcripts/HWXX/` directory

### session_to_markdown.py

Converts Claude Code JSONL sessions to readable markdown.

```bash
python scripts/session_to_markdown.py [session_id] [--list] [--all] [--thinking]
```

| Flag | Description |
|------|-------------|
| `--list`, `-l` | List available sessions |
| `--all`, `-a` | Convert all sessions |
| `--thinking`, `-t` | Include internal thinking |
| `--output`, `-o` | Custom output path |

### export_submission.py

Exports submission and attribution markdown to PDF.

```bash
python scripts/export_submission.py HW04 [--no-clean] [--submission] [--attribution]
```

| Flag | Description |
|------|-------------|
| `--no-clean` | Keep comment tags in output |
| `--submission` | Export only submission PDF |
| `--attribution` | Export only attribution PDF |

---

## Git Conventions

### Commit Messages

Include co-author tag when AI assistant contributed:

```
Add convolution kernel implementation

- Implemented tiled convolution with shared memory
- Added timing benchmarks

Co-Authored-By: AI assistant <noreply@anthropic.com>
```

### Branch Strategy

All work on `main` branch (grading requirement). Use clear commits to track progress.

---

## Claude Code Integration

### Capabilities (with SSH ControlMaster)

After you authenticate (`ssh euler`), AI assistant can:
- Run commands on Euler via `ssh euler "command"`
- Upload files: `scp file euler:~/HWXX/`
- Submit jobs: `ssh euler "cd ~/HWXX && sbatch script.sh"`
- Check status: `ssh euler "squeue -u your_username"`
- Download files: `scp euler:~/HWXX/output.out HWXX/`
- Read output files

### Limitations

AI assistant cannot:
- Enter passwords or complete Duo 2FA
- Run interactive programs (vim, gdb directly)
- Maintain connection if it times out

See [EULER_RULES.md](EULER_RULES.md#ssh-controlmaster-setup) for setup details.
