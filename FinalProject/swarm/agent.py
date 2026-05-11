"""
swarm/agent.py — Single CUDA optimization agent using the Anthropic SDK with tools.

Each agent:
  1. Reads proposals/INDEX.md to avoid re-proposing tried approaches
  2. Proposes a novel optimization (Phase 1 — must be approved)
  3. After approval, implements, uploads, and benchmarks via the gateway (Phase 2)

The agent has NO direct Euler access. All Euler interaction goes through the
HTTP gateway (localhost:8080). The gateway enforces all safety constraints.

Tools available to the agent:
  - read_local_file    — read files under the project root  - write_local_file   — write to allowed paths only
  - run_git            — restricted git commands (checkout, add, commit, status, log)
  - gateway_status     — check gateway + Euler connection
  - gateway_upload_source — upload engine_cuda.cu/.h to Euler workspace
  - gateway_submit_and_wait — submit Slurm job, block until done
  - gateway_patch_euler — SCP file to Euler (no login-node code)

Usage:
    python3 swarm/agent.py --agent_id a1b2c3 --attempt 1 --phase proposal
    python3 swarm/agent.py --agent_id a1b2c3 --attempt 1 --phase freerun

Environment:
    ANTHROPIC_API_KEY  — required
    GATEWAY_URL        — default http://localhost:8080
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import anthropic

# Auto-load .env if ANTHROPIC_API_KEY not already set
def _load_env():
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                if k.strip() not in os.environ:
                    os.environ[k.strip()] = v.strip()

_load_env()

REPO_ROOT = Path(__file__).parent.parent
FINAL_PROJECT = REPO_ROOT
GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8080")
MODEL = "claude-sonnet-4-6"

# Token budget per phase
PROPOSAL_MAX_TOKENS = 8192
FREERUN_MAX_TOKENS  = 32768

# ──────────────────────────────────────────────────────────────────────────────
# Tool schemas
# ──────────────────────────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "read_local_file",
        "description": (
            "Read the contents of a local file. Use for reading engine_cuda.cu, "
            "engine_cuda.h, proposal files, templates, scripts, etc."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path relative to the repo root, e.g. 'openems_cuda/engine_cuda.cu'"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "write_local_file",
        "description": (
            "Write content to a local file. "
            "Allowed paths: proposals/{agent_id}_{attempt}.md, "
            "openems_cuda/engine_cuda.cu, "
            "openems_cuda/engine_cuda.h"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path relative to repo root"
                },
                "content": {
                    "type": "string",
                    "description": "Full content to write"
                }
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "run_git",
        "description": (
            "Run a restricted git command. Allowed subcommands: "
            "checkout (new branch only), add, commit, status, log, diff, branch."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "args": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Git arguments, e.g. ['checkout', '-b', 'agent/opt004/attempt-1']"
                }
            },
            "required": ["args"]
        }
    },
    {
        "name": "gateway_status",
        "description": "Check the gateway health and Euler SSH connection status.",
        "input_schema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "gateway_upload_source",
        "description": (
            "Upload a source file (engine_cuda.cu or engine_cuda.h) to this agent's "
            "Euler workspace via the gateway. Must be called before submitting a job."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "local_path": {
                    "type": "string",
                    "description": "Path relative to repo root, e.g. 'openems_cuda/engine_cuda.cu'"
                }
            },
            "required": ["local_path"]
        }
    },
    {
        "name": "gateway_submit_and_wait",
        "description": (
            "Submit a Slurm script to Euler via the gateway and wait for it to finish. "
            "Returns stdout (last 3000 chars), exit_code, and job metadata. "
            "This blocks until the job completes (typically 10-20 min)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "script": {
                    "type": "string",
                    "description": "Full Slurm script text (after template expansion)"
                },
                "max_time": {
                    "type": "string",
                    "description": "Wall time limit, e.g. '00:15:00'",
                    "default": "00:15:00"
                },
                "notes": {
                    "type": "string",
                    "description": "Short description for logging"
                }
            },
            "required": ["script"]
        }
    },
    {
        "name": "gateway_patch_euler",
        "description": (
            "Place a file on Euler via SCP (no code runs on the login node). "
            "Use only for patching openEMS source files that need to exist before the build."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "remote_path": {
                    "type": "string",
                    "description": "Absolute path on Euler, must be under the configured Euler home directory"
                },
                "content": {
                    "type": "string",
                    "description": "File content"
                }
            },
            "required": ["remote_path", "content"]
        }
    }
]


# ──────────────────────────────────────────────────────────────────────────────
# Tool execution
# ──────────────────────────────────────────────────────────────────────────────

_ALLOWED_GIT_SUBCOMMANDS = {"checkout", "add", "commit", "status", "log", "diff", "branch"}


def _allowed_write_path(path: str, agent_id: str, attempt: int) -> bool:
    # Proposal file
    if path == f"proposals/{agent_id}_{attempt}.md":
        return True
    # Any file inside openems_cuda/ (agents can add new CUDA extension files)
    if path.startswith("openems_cuda/") and (
        path.endswith(".cu") or path.endswith(".h") or path.endswith(".patch")
    ):
        return True
    return False


def execute_tool(name: str, inputs: dict, agent_id: str, attempt: int) -> str:
    """Execute a tool call and return a string result."""
    try:
        if name == "read_local_file":
            path = inputs["path"]
            full_path = REPO_ROOT / path
            if not full_path.exists():
                return f"ERROR: File not found: {path}"
            content = full_path.read_text()
            # Truncate very large files
            if len(content) > 40000:
                content = content[:40000] + f"\n...(truncated at 40000 chars, file has {len(content)} total)"
            return content

        elif name == "write_local_file":
            path = inputs["path"]
            content = inputs["content"]
            if not _allowed_write_path(path, agent_id, attempt):
                return (
                    f"ERROR: Path '{path}' is not in the allowed write list. "
                    f"Allowed: proposals/{agent_id}_{attempt}.md, "
                    f"openems_cuda/engine_cuda.cu, "
                    f"openems_cuda/engine_cuda.h"
                )
            full_path = REPO_ROOT / path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content)
            return f"OK: wrote {len(content)} bytes to {path}"

        elif name == "run_git":
            args = inputs["args"]
            if not args:
                return "ERROR: empty args"
            subcmd = args[0]
            if subcmd not in _ALLOWED_GIT_SUBCOMMANDS:
                return f"ERROR: git subcommand '{subcmd}' not allowed. Allowed: {sorted(_ALLOWED_GIT_SUBCOMMANDS)}"
            # Block force-push or push entirely
            if subcmd == "push":
                return "ERROR: git push is not allowed for agents. The user handles pushing."
            result = subprocess.run(
                ["git"] + args,
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                timeout=30,
            )
            out = result.stdout + result.stderr
            if result.returncode != 0:
                return f"ERROR (exit {result.returncode}):\n{out}"
            return out or "(no output)"

        elif name == "gateway_status":
            from gateway.client import GatewayClient
            gw = GatewayClient(agent_id=agent_id, gateway_url=GATEWAY_URL)
            return str(gw.status())

        elif name == "gateway_upload_source":
            from gateway.client import GatewayClient
            local_path = inputs["local_path"]
            full_path = REPO_ROOT / local_path
            if not full_path.exists():
                return f"ERROR: file not found: {local_path}"
            gw = GatewayClient(agent_id=agent_id, gateway_url=GATEWAY_URL)
            result = gw.upload_source(str(full_path))
            return str(result)

        elif name == "gateway_submit_and_wait":
            from gateway.client import GatewayClient, EulerDisconnectedError
            script = inputs["script"]
            max_time = inputs.get("max_time", "00:15:00")
            notes = inputs.get("notes")
            gw = GatewayClient(agent_id=agent_id, gateway_url=GATEWAY_URL)
            try:
                job, out = gw.submit_and_wait(script, max_time=max_time, notes=notes)
                stdout_tail = out["stdout"][-3000:] if out.get("stdout") else ""
                return (
                    f"Job {job['id']} (slurm {job.get('slurm_id')}) finished.\n"
                    f"exit_code: {out.get('exit_code')}\n"
                    f"--- stdout (last 3000 chars) ---\n{stdout_tail}"
                )
            except EulerDisconnectedError as e:
                return str(e)

        elif name == "gateway_patch_euler":
            from gateway.client import GatewayClient
            gw = GatewayClient(agent_id=agent_id, gateway_url=GATEWAY_URL)
            result = gw.patch_euler_file(inputs["remote_path"], inputs["content"])
            return str(result)

        else:
            return f"ERROR: unknown tool '{name}'"

    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}"


# ──────────────────────────────────────────────────────────────────────────────
# Prompt building
# ──────────────────────────────────────────────────────────────────────────────

def load_system_prompt(agent_id: str, attempt: int, phase: str) -> str:
    base = (FINAL_PROJECT / "AGENT_PROMPT.md").read_text()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"],
                                     cwd=REPO_ROOT).decode().strip()
    header = f"""
AGENT_ID:  {agent_id}
ATTEMPT:   {attempt}
COMMIT:    {commit}
PHASE:     {phase}
GATEWAY_URL: {GATEWAY_URL}
EULER_HOME: configured by the gateway
""".strip()
    return base.replace(
        "```\nAGENT_ID:  <provided at spawn>\n"
        "ATTEMPT:   <provided at spawn>\n"
        "COMMIT:    <git rev-parse HEAD at spawn>\n"
        "EULER_HOME: configured by the gateway\n```",
        f"```\n{header}\n```"
    )


def build_initial_user_message(agent_id: str, attempt: int, phase: str) -> str:
    index = (FINAL_PROJECT / "proposals" / "INDEX.md").read_text()

    if phase == "proposal":
        return f"""
You are starting Phase 1 (Proposal).

Read the proposal index below to understand what has already been tried.
Then use read_local_file to read the current engine_cuda.cu and engine_cuda.h.
Form a hypothesis for a genuinely new optimization, write your proposal file
using write_local_file, commit it on the correct branch using run_git, then stop.

## proposals/INDEX.md
```
{index}
```

Begin: first read engine_cuda.cu, then write your proposal.
""".strip()
    else:
        proposal_path = FINAL_PROJECT / "proposals" / f"{agent_id}_{attempt}.md"
        proposal = proposal_path.read_text() if proposal_path.exists() else "(no proposal file found)"
        return f"""
Phase 1 is approved. You are now in Phase 2 (Freerun).

Your approved proposal:
```
{proposal}
```

Use the available tools to implement your changes, upload via gateway,
submit the Slurm job, and report results. The gateway URL is {GATEWAY_URL}.

Steps:
1. Use read_local_file to re-read the current engine_cuda.cu
2. Use write_local_file to implement your changes
3. Use gateway_upload_source to upload to Euler
4. Read scripts/submit.slurm.tmpl, expand placeholders, submit via gateway_submit_and_wait
5. Parse gate2_result.json and bench_result.json from the job output
6. Update your proposal file with results
7. Commit everything with run_git

IMPORTANT: gateway_submit_and_wait blocks internally until a Slurm slot is free and the job
completes — it may take up to 2 hours. DO NOT call gateway_status in a loop before submitting.
Just call gateway_submit_and_wait directly; it will wait for a slot automatically.
Submit ONE job per benchmark run. Do not submit duplicate jobs.

Begin implementation now.
""".strip()


# ──────────────────────────────────────────────────────────────────────────────
# Main agent loop
# ──────────────────────────────────────────────────────────────────────────────

def run_agent(agent_id: str, attempt: int, phase: str, verbose: bool = True):
    # Add project root to sys.path so gateway.client imports work in tools
    fp_str = str(FINAL_PROJECT)
    if fp_str not in sys.path:
        sys.path.insert(0, fp_str)

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    system = load_system_prompt(agent_id, attempt, phase)
    messages = [{"role": "user", "content": build_initial_user_message(agent_id, attempt, phase)}]

    max_tokens = PROPOSAL_MAX_TOKENS if phase == "proposal" else FREERUN_MAX_TOKENS

    print(f"\n{'='*60}")
    print(f"  Agent {agent_id} | attempt {attempt} | phase {phase}")
    print(f"  Model: {MODEL} | max_tokens: {max_tokens}")
    print(f"{'='*60}\n")

    turn = 0
    while True:
        turn += 1
        if verbose:
            print(f"\n--- Agent turn {turn} ---")

        # Stream with retry on connection errors and rate limits
        final_message = None
        for attempt_n in range(5):
            try:
                current_text = ""

                with client.messages.stream(
                    model=MODEL,
                    max_tokens=max_tokens,
                    system=system,
                    tools=TOOLS,
                    messages=messages,
                ) as stream:
                    for event in stream:
                        # Print text as it streams
                        if hasattr(event, "type"):
                            if event.type == "content_block_delta":
                                delta = event.delta
                                if hasattr(delta, "text"):
                                    if verbose:
                                        print(delta.text, end="", flush=True)
                                    current_text += delta.text

                    final_message = stream.get_final_message()
                break
            except anthropic.RateLimitError as e:
                wait = 65
                print(f"\n[swarm] Rate limit hit, waiting {wait}s before retry ({attempt_n+1}/5)...")
                time.sleep(wait)
            except anthropic.BadRequestError as e:
                # 400 errors (e.g. malformed tool use) are not retryable — surface immediately
                print(f"\n[swarm] API 400 BadRequest: {e}")
                raise
            except anthropic.APIConnectionError:
                if attempt_n < 4:
                    print(f"\n[swarm] Connection error, retrying ({attempt_n+1}/5)...")
                    time.sleep(5)
                else:
                    raise
        else:
            raise RuntimeError("Exhausted retries (rate limit or connection error)")

        if verbose:
            print()

        stop = final_message.stop_reason
        content = final_message.content  # list of ContentBlock objects

        # Convert content blocks to message format
        msg_content = []
        for block in content:
            if block.type == "text":
                msg_content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                msg_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })

        messages.append({"role": "assistant", "content": msg_content})

        if stop == "tool_use":
            # Execute all tool calls and collect results
            tool_results = []
            for block in content:
                if block.type == "tool_use":
                    tool_name = block.name
                    tool_inputs = block.input
                    print(f"\n[tool] {tool_name}({list(tool_inputs.keys())})")
                    result = execute_tool(tool_name, tool_inputs, agent_id, attempt)
                    # Truncate result for display
                    display = result[:500] + "..." if len(result) > 500 else result
                    print(f"[tool result] {display}")
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })

            messages.append({"role": "user", "content": tool_results})
            continue  # next turn

        if stop == "end_turn":
            if phase == "proposal":
                print("\n[swarm] Agent finished proposal phase. Awaiting human approval.")
            else:
                print("\n[swarm] Agent finished freerun phase.")
            break

        if stop == "max_tokens":
            print(f"\n[swarm] WARNING: Hit max_tokens ({max_tokens}) on turn {turn}.")
            # If there are pending tool_use blocks, execute them before continuing —
            # otherwise the next API call will get a 400 "tool use concurrency" error
            # because the conversation has unresolved tool_use IDs.
            pending_tools = [b for b in content if b.type == "tool_use"]
            if pending_tools:
                tool_results = []
                for block in pending_tools:
                    print(f"\n[tool] {block.name}({list(block.input.keys())})")
                    result = execute_tool(block.name, block.input, agent_id, attempt)
                    display = result[:500] + "..." if len(result) > 500 else result
                    print(f"[tool result] {display}")
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })
                messages.append({"role": "user", "content": tool_results})
            else:
                messages.append({"role": "user", "content": "Continue where you left off."})
            continue

        break

    return messages


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--agent_id", required=True)
    p.add_argument("--attempt", type=int, default=1)
    p.add_argument("--phase", choices=["proposal", "freerun"], default="proposal")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args()

    if "ANTHROPIC_API_KEY" not in os.environ:
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    run_agent(args.agent_id, args.attempt, args.phase, verbose=not args.quiet)


if __name__ == "__main__":
    main()
