"""
swarm/codex_runner.py — Prototype Codex subprocess runner.

This is intentionally separate from swarm/runner.py so Claude agents can keep
running undisturbed. It launches Codex in a dedicated worktree and uses the
Codex-side Euler boundary from codex_security/.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
FINAL_PROJECT = REPO_ROOT
GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8080")
DEFAULT_MODEL = os.environ.get("CODEX_MODEL", "gpt-5.3-codex")


def _git_head(repo: Path) -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo).decode().strip()


def _system_prompt(agent_id: str, attempt: int, phase: str, worktree: Path) -> str:
    base = (FINAL_PROJECT / "AGENT_PROMPT.md").read_text()
    base = base.replace(
        "Commit the proposal file on branch `agent/{AGENT_ID}/attempt-{ATTEMPT}`.",
        "Commit the proposal file on branch `codex/{AGENT_ID}/attempt-{ATTEMPT}`.",
    ).replace(
        "Only work on branch `agent/{AGENT_ID}/attempt-{ATTEMPT}`.",
        "Only work on branch `codex/{AGENT_ID}/attempt-{ATTEMPT}`.",
    )
    header = f"""
AGENT_ID:  {agent_id}
ATTEMPT:   {attempt}
COMMIT:    {_git_head(worktree)}
PHASE:     {phase}
GATEWAY_URL: {GATEWAY_URL}
EULER_HOME: configured by the gateway
""".strip()
    return base.replace(
        "```\nAGENT_ID:  <provided at spawn>\n"
        "ATTEMPT:   <provided at spawn>\n"
        "COMMIT:    <git rev-parse HEAD at spawn>\n"
        "EULER_HOME: configured by the gateway\n```",
        f"```\n{header}\n```",
    )


def _user_message(agent_id: str, attempt: int, phase: str, worktree: Path) -> str:
    index = (worktree / "proposals" / "INDEX.md").read_text()
    codex_guidance = textwrap.dedent(f"""

    --- CODEX CLI GUIDANCE ---
    You are running as a Codex CLI subagent in a dedicated git worktree:
    {worktree}

    Euler access is gateway-only. Do not run ssh, scp, sftp, rsync, sbatch, srun,
    squeue, sacct, or scancel directly. Use curl against {GATEWAY_URL}.

    Gateway calls:

      curl -s {GATEWAY_URL}/status | python3 -m json.tool

      curl -s -X POST {GATEWAY_URL}/agents/{agent_id}/source \\
           -F "file=@openems_cuda/engine_cuda.cu"

      curl -s -X POST {GATEWAY_URL}/jobs \\
           -H 'Content-Type: application/json' \\
           -d '{{"agent_id": "{agent_id}", "script": "<slurm script>", "max_time": "00:20:00"}}'

    Do not push. The human manager handles merge and publish.
    """)

    if phase == "proposal":
        body = f"""
You are starting Phase 1 (Proposal).

Read the proposal index below to understand what has already been tried.
Then read the current engine CUDA files. Form a genuinely new optimization
hypothesis, write proposals/{agent_id}_{attempt}.md using the
proposal template, commit it on branch codex/{agent_id}/attempt-{attempt}, then stop.

## proposals/INDEX.md
```
{index}
```
""".strip()
    else:
        proposal_path = worktree / "proposals" / f"{agent_id}_{attempt}.md"
        proposal = proposal_path.read_text() if proposal_path.exists() else "(no proposal file found)"
        body = f"""
Phase 1 is approved. You are now in Phase 2 (Freerun).

Your approved proposal:
```
{proposal}
```

Implement the approved change, upload source through the gateway, submit one
Slurm job through the gateway, parse results, update your proposal, commit, and stop.
""".strip()

    return _system_prompt(agent_id, attempt, phase, worktree) + "\n\n" + body + codex_guidance


def spawn(
    agent_id: str,
    attempt: int,
    phase: str,
    worktree: Path,
    *,
    model: str = DEFAULT_MODEL,
    sandbox: str = "danger-full-access",
    dry_run: bool = False,
) -> int:
    wrapper = FINAL_PROJECT / "codex_security" / "codex_safe_exec.sh"
    prompt = _user_message(agent_id, attempt, phase, worktree)

    env = os.environ.copy()
    env["CODEX_REPO_ROOT"] = str(worktree)
    env["CODEX_MODEL"] = model
    env["CODEX_SANDBOX"] = sandbox
    env["GATEWAY_URL"] = GATEWAY_URL

    cmd = [str(wrapper), "-"]
    print(f"[codex-runner] agent={agent_id} attempt={attempt} phase={phase}")
    print(f"[codex-runner] worktree={worktree}")
    print(f"[codex-runner] model={model} sandbox={sandbox}")

    if dry_run:
        print("[codex-runner] dry run: would execute:")
        print(" ".join(cmd))
        print("\n--- prompt preview ---")
        print(prompt[:4000])
        if len(prompt) > 4000:
            print(f"\n...(truncated preview; prompt has {len(prompt)} chars)")
        return 0

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        cwd=str(worktree),
        text=True,
        bufsize=1,
    )
    assert proc.stdin is not None
    assert proc.stdout is not None
    proc.stdin.write(prompt)
    proc.stdin.close()
    for line in proc.stdout:
        print(line, end="", flush=True)
    proc.wait()
    return proc.returncode


if __name__ == "__main__":
    print("Use python3 -m swarm.codex_manager ...", file=sys.stderr)
    sys.exit(2)
