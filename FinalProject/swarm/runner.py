"""
swarm/runner.py — Spawn a claude CLI subprocess using a subscription slot.

Replaces the direct anthropic SDK call in agent.py for subscription-based runs.
The claude binary is invoked with:
  - CLAUDE_CONFIG_DIR pointing to the chosen slot's config dir
  - CLAUDECODE="" to bypass the nested-session guard
  - --dangerously-skip-permissions so the agent can use file/git/bash tools
  - System prompt via --system
  - Initial user message via stdin

The agent uses Claude Code's built-in tools (Read, Write, Edit, Bash, Glob, Grep)
plus curl calls to the gateway HTTP API instead of the custom Python tool wrappers.
"""

import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
FINAL_PROJECT = REPO_ROOT

# Gateway URL injected into every agent prompt
GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8080")


def _build_system_prompt(agent_id: str, attempt: int, phase: str) -> str:
    """Load AGENT_PROMPT.md and inject runtime variables."""
    # Re-use the existing loader from agent.py
    sys.path.insert(0, str(FINAL_PROJECT))
    from swarm.agent import load_system_prompt
    return load_system_prompt(agent_id, attempt, phase)


def _build_user_message(agent_id: str, attempt: int, phase: str) -> str:
    """Build the initial user message, adapted for built-in CLI tools."""
    sys.path.insert(0, str(FINAL_PROJECT))
    from swarm.agent import build_initial_user_message

    base = build_initial_user_message(agent_id, attempt, phase)

    # Append tool guidance for CLI mode (curl instead of Python gateway tools)
    cli_guidance = textwrap.dedent(f"""

    --- CLI TOOL GUIDANCE ---
    You are running as a Claude Code CLI agent with full built-in tools (Read, Write,
    Edit, Bash, Glob, Grep). Use them directly — do NOT look for Python gateway functions.

    Gateway calls via curl (gateway is at {GATEWAY_URL}):

      # Check status
      curl -s {GATEWAY_URL}/status | python3 -m json.tool

      # Upload source file
      curl -s -X POST {GATEWAY_URL}/agents/{agent_id}/source \\
           -F "file=@openems_cuda/engine_cuda.cu"

      # Submit Slurm job (script as JSON body)
      curl -s -X POST {GATEWAY_URL}/jobs \\
           -H 'Content-Type: application/json' \\
           -d '{{"agent_id": "{agent_id}", "script": "<slurm script>", "max_time": "00:20:00"}}'

      # Poll job status (repeat until status != running/pending)
      curl -s {GATEWAY_URL}/jobs/<job_id> | python3 -m json.tool

    For git: use the Bash tool to run git commands from the repo root.
    Repo root is: {REPO_ROOT}

    Do NOT use the Python SDK or import anthropic. Use only built-in CLI tools + curl.
    """)
    return base + cli_guidance


def spawn(agent_id: str, attempt: int, phase: str, slot: dict) -> int:
    """
    Spawn a claude CLI subprocess for this agent on the given slot.
    Streams output to stdout.  Returns the process exit code.
    """
    system_prompt = _build_system_prompt(agent_id, attempt, phase)
    user_message = _build_user_message(agent_id, attempt, phase)

    env = os.environ.copy()
    env["CLAUDE_CONFIG_DIR"] = slot["config_dir"]
    env["CLAUDECODE"] = ""          # bypass nested-session guard
    env["GATEWAY_URL"] = GATEWAY_URL
    env["PYTHONUNBUFFERED"] = "1"   # force unbuffered output through the pipe

    cmd = [
        "claude",
        "--dangerously-skip-permissions",
        "--print",
        "--system-prompt", system_prompt,
    ]

    print(f"\n[runner] slot={slot['name']}  config={slot['config_dir']}")
    print(f"[runner] phase={phase}  agent={agent_id}  attempt={attempt}")
    print(f"[runner] launching: claude --dangerously-skip-permissions --print ...\n")

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,   # merge stderr into stdout stream
        env=env,
        cwd=str(REPO_ROOT),
        text=True,
        bufsize=1,
    )

    # Feed user message via stdin, then close
    proc.stdin.write(user_message)
    proc.stdin.close()

    # Stream output line-by-line so the user can watch progress
    for line in proc.stdout:
        print(line, end="", flush=True)

    proc.wait()
    return proc.returncode


def spawn_with_slot_tracking(agent_id: str, attempt: int, phase: str) -> int:
    """Pick best available slot, record usage, and spawn."""
    from swarm.slots import best_slot, record_message

    slot = best_slot()
    if slot is None:
        print("[runner] ERROR: No subscription slots available.", file=sys.stderr)
        return 1

    record_message(slot["name"])
    return spawn(agent_id, attempt, phase, slot)
