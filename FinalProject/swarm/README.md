# CUDA Optimization Agent Swarm

Autonomous CUDA kernel optimization using the Anthropic SDK. Each agent proposes and tests one optimization to `engine_cuda.cu`, gated by human review and Euler's gateway safety constraints.

## Safety Architecture

```
┌─────────────────────────────────────────────────────┐
│  WSL2 host                                          │
│                                                     │
│  ┌──────────────────────────┐                       │
│  │  Agent (claude-sonnet)   │                       │
│  │  swarm/agent.py          │                       │
│  │                          │                       │
│  │  - Reads local files     │                       │
│  │  - Writes proposals/*.md │                       │
│  │  - Calls gateway HTTP    │──► http://localhost:8080
│  │  - NO direct ssh euler   │                       │
│  └──────────────────────────┘                       │
│                                                     │
│  ┌──────────────────────────┐                       │
│  │  Euler Gateway           │──► sbatch only        │
│  │  gateway/main.py         │    (login-node safe)  │
│  └──────────────────────────┘                       │
│                                                     │
│  .claude/settings.json denies:                      │
│    Bash(ssh euler*)                                 │
│    Bash(scp * euler*)                               │
└─────────────────────────────────────────────────────┘
```

## Quickstart

```bash
# 1. Ensure gateway is running (user must authenticate first)
ssh euler    # your 2FA
cd ~/repos/repo759_public/FinalProject
uvicorn gateway.main:app --host 127.0.0.1 --port 8080 &
curl http://localhost:8080/health   # expect euler_connected: true

# 2. Set API key
export ANTHROPIC_API_KEY=...

# 3. Spawn a proposal agent
cd ~/repos/repo759_public/FinalProject
python3 -m swarm.manager spawn --agent_id opt004

# 4. Review the proposal
cat proposals/opt004_1.md
# Edit/reject/approve

# 5. Approve and start freerun
python3 -m swarm.manager approve --agent_id opt004 --attempt 1

# 6. Review PR opened by agent, merge if Gate 2 passes
# 7. Update proposals/INDEX.md (manager's job, not agent's)
```

## Two-Phase Workflow

### Phase 1 — Proposal (requires human approval)
Agent reads INDEX.md + engine_cuda.cu, writes `proposals/{id}_{n}.md`, stops.
Human reviews, edits, approves or rejects.

### Phase 2 — Freerun (after approval)
Agent:
1. Implements changes to `engine_cuda.cu` (local edit)
2. Uploads via `POST /agents/{id}/source` (gateway)
3. Expands `submit.slurm.tmpl` and submits via `POST /jobs` (gateway)
4. Waits for results, parses gate2_result.json + bench_result.json
5. Updates proposal with results, commits, opens PR
6. Stops — human is merge mutex

## Gateway Constraints (enforced, not optional)

| Constraint | Value |
|---|---|
| Partition | `instruction` only |
| Max wall time | 30 min |
| Max GPUs | 1 per job |
| Max concurrent jobs | 5 (all agents) |
| Home disk | Block >15 GB |
| Login node code | Blocked (SCP only via `/euler/patch`) |
| Direct SSH | Denied in `.claude/settings.json` |

## Running Multiple Agents

Each agent gets a unique ID and works on its own branch. The gateway enforces
the global job limit so concurrent agents queue rather than overload Euler.

```bash
# Spawn multiple proposals in parallel (different terminal windows or tmux panes)
python3 -m swarm.manager spawn --agent_id opt004 &
python3 -m swarm.manager spawn --agent_id opt005 &
python3 -m swarm.manager status
```

---

## Multi-Subscription Architecture (cost optimization)

Rather than burning API tokens, agents can run as `claude` CLI subprocesses, each
authenticated to their own separate Claude subscription account. This allows:

- **Manager** (you, Max/Pro plan): always-on awareness, lightweight dispatch, merge gating
- **Agent slots** (separate Pro $20/mo accounts): full-throttle optimization work within their 5hr window
- **Window rotation**: when one agent's quota is exhausted, the dispatcher routes to the next slot

### How it works

The `claude` CLI reads auth from `CLAUDE_CONFIG_DIR` (default `~/.claude`). Point it
to a different directory and it uses a completely independent account:

```bash
# One-time setup: create config dirs for each agent slot
mkdir ~/.claude-agent1
mkdir ~/.claude-agent2

# Authenticate each slot once (user must log in interactively)
CLAUDE_CONFIG_DIR=~/.claude-agent1 claude   # log in as agent account 1
CLAUDE_CONFIG_DIR=~/.claude-agent2 claude   # log in as agent account 2
```

Convenience aliases (add to `~/.bashrc`):
```bash
alias claude-agent1="CLAUDE_CONFIG_DIR=~/.claude-agent1 claude"
alias claude-agent2="CLAUDE_CONFIG_DIR=~/.claude-agent2 claude"
```

Requirements:
- Each agent slot needs a **separate Anthropic account** (different email)
- Update Claude Code first: `npm install -g @anthropic-ai/claude-code`
- If re-auth is needed, verify with `echo $CLAUDE_CONFIG_DIR`

### Planned dispatcher logic

The swarm manager needs to be refactored to:
1. Spawn `claude --dangerously-skip-permissions` subprocesses instead of calling the Anthropic Python SDK
2. Track per-slot window usage (5hr rolling window, reset timestamp per slot)
3. Pick the slot with the most remaining quota at dispatch time
4. Fall back gracefully when all slots are exhausted (queue until next window opens)

Status: **not yet implemented** — current `agent.py` still uses the Anthropic Python SDK (API key, pay-per-token).
