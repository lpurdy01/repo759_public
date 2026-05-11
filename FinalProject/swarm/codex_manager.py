"""
swarm/codex_manager.py — Parallel prototype manager for Codex agents.

This file deliberately does not replace swarm/manager.py. It uses:
  - swarm/codex_state.json, not state.json
  - git worktrees, not the active Claude checkout
  - swarm/codex_runner.py, not runner.py

Example:
    python3 -m swarm.codex_manager status
    python3 -m swarm.codex_manager prepare --agent_id opt017 --attempt 1
    python3 -m swarm.codex_manager spawn --agent_id opt017 --attempt 1 --dry-run
"""

from __future__ import annotations

import argparse
import json
import random
import string
import subprocess
import sys
import time
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
FINAL_PROJECT = REPO_ROOT
STATE_PATH = FINAL_PROJECT / "swarm" / "codex_state.json"
DEFAULT_WORKTREE_ROOT = Path("/tmp/openems_cuda_codex_worktrees")


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"agents": {}}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n")


def new_agent_id() -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=6))


def key(agent_id: str, attempt: int) -> str:
    return f"{agent_id}_{attempt}"


def worktree_path(agent_id: str, attempt: int, root: Path) -> Path:
    return root / f"{agent_id}_attempt_{attempt}"


def branch_name(agent_id: str, attempt: int) -> str:
    return f"codex/{agent_id}/attempt-{attempt}"


def run_git(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git"] + args,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=check,
    )


def ensure_worktree(agent_id: str, attempt: int, root: Path) -> Path:
    wt = worktree_path(agent_id, attempt, root)
    br = branch_name(agent_id, attempt)
    root.mkdir(parents=True, exist_ok=True)

    if wt.exists():
        return wt

    existing = run_git(["branch", "--list", br], check=True).stdout.strip()
    if existing:
        run_git(["worktree", "add", str(wt), br])
    else:
        run_git(["worktree", "add", "-b", br, str(wt), "HEAD"])
    return wt


def cmd_prepare(args) -> None:
    agent_id = args.agent_id or new_agent_id()
    attempt = args.attempt
    wt = ensure_worktree(agent_id, attempt, Path(args.worktree_root))

    state = load_state()
    k = key(agent_id, attempt)
    state["agents"].setdefault(k, {
        "agent_id": agent_id,
        "attempt": attempt,
        "provider": "codex",
        "phase": "proposal",
        "status": "prepared",
        "created_at": time.time(),
    })
    state["agents"][k]["worktree"] = str(wt)
    state["agents"][k]["branch"] = branch_name(agent_id, attempt)
    save_state(state)

    print(f"Prepared Codex agent {k}")
    print(f"  worktree: {wt}")
    print(f"  branch:   {branch_name(agent_id, attempt)}")


def cmd_spawn(args) -> None:
    from swarm.codex_runner import spawn

    agent_id = args.agent_id or new_agent_id()
    attempt = args.attempt
    wt = ensure_worktree(agent_id, attempt, Path(args.worktree_root))
    phase = args.phase

    state = load_state()
    k = key(agent_id, attempt)
    state["agents"][k] = {
        "agent_id": agent_id,
        "attempt": attempt,
        "provider": "codex",
        "phase": phase,
        "status": "dry_run" if args.dry_run else "running",
        "worktree": str(wt),
        "branch": branch_name(agent_id, attempt),
        "model": args.model,
        "sandbox": args.sandbox,
        "spawned_at": time.time(),
    }
    save_state(state)

    rc = spawn(
        agent_id,
        attempt,
        phase,
        wt,
        model=args.model,
        sandbox=args.sandbox,
        dry_run=args.dry_run,
    )

    state = load_state()
    state["agents"][k]["last_exit_code"] = rc
    if args.dry_run:
        state["agents"][k]["status"] = "dry_run_complete"
    elif rc == 0:
        state["agents"][k]["status"] = "awaiting_approval" if phase == "proposal" else "awaiting_merge"
    else:
        state["agents"][k]["status"] = "failed"
    save_state(state)

    if rc != 0:
        sys.exit(rc)


def cmd_status(args) -> None:
    state = load_state()
    agents = state.get("agents", {})
    if not agents:
        print("No Codex agents in codex_state.json.")
        return
    print(f"{'Agent':<12} {'Attempt':<8} {'Phase':<10} {'Status':<20} Worktree")
    print("-" * 100)
    for info in agents.values():
        print(
            f"{info['agent_id']:<12} {info['attempt']:<8} "
            f"{info.get('phase', '-'):<10} {info.get('status', '-'):<20} "
            f"{info.get('worktree', '-')}"
        )


def cmd_worktrees(args) -> None:
    out = run_git(["worktree", "list", "--porcelain"]).stdout
    print(out, end="")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prototype Codex-only swarm manager")
    sub = parser.add_subparsers(dest="cmd")

    prep = sub.add_parser("prepare", help="Create a Codex worktree and state entry")
    prep.add_argument("--agent_id", default=None)
    prep.add_argument("--attempt", type=int, default=1)
    prep.add_argument("--worktree-root", default=str(DEFAULT_WORKTREE_ROOT))

    spawn_p = sub.add_parser("spawn", help="Run or preview a Codex agent")
    spawn_p.add_argument("--agent_id", default=None)
    spawn_p.add_argument("--attempt", type=int, default=1)
    spawn_p.add_argument("--phase", choices=["proposal", "freerun"], default="proposal")
    spawn_p.add_argument("--worktree-root", default=str(DEFAULT_WORKTREE_ROOT))
    spawn_p.add_argument("--model", default="gpt-5.3-codex")
    spawn_p.add_argument("--sandbox", default="danger-full-access")
    spawn_p.add_argument("--dry-run", action="store_true")

    sub.add_parser("status", help="Show Codex prototype agent state")
    sub.add_parser("worktrees", help="Show git worktrees")

    args = parser.parse_args()
    if args.cmd == "prepare":
        cmd_prepare(args)
    elif args.cmd == "spawn":
        cmd_spawn(args)
    elif args.cmd == "status":
        cmd_status(args)
    elif args.cmd == "worktrees":
        cmd_worktrees(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    sys.path.insert(0, str(FINAL_PROJECT))
    main()
