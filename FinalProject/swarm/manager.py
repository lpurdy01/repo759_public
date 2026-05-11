"""
swarm/manager.py — Spawn and manage multiple CUDA optimization agents.

The manager:
  - Spawns agents (Phase 1: proposal, then waits for human approval)
  - After approval, spawns the same agent into Phase 2 (freerun)
  - Updates proposals/INDEX.md after merges
  - Enforces the human-as-merge-mutex rule

Two execution modes (auto-detected):
  subscription  — spawns `claude` CLI subprocess using a subscription slot
                  (CLAUDE_CONFIG_DIR from swarm/slots.json).  No API key needed.
  api           — calls Anthropic SDK directly (requires ANTHROPIC_API_KEY).
                  Legacy mode; still works for one-off runs.

Usage:
    # Spawn a new proposal agent (subscription mode auto-selected if no API key)
    python3 -m swarm.manager spawn --agent_id opt016

    # After reviewing proposals/opt016_1.md, approve and start freerun
    python3 -m swarm.manager approve --agent_id opt016 --attempt 1

    # Check status of all agents
    python3 -m swarm.manager status

    # Show subscription slot window usage
    python3 -m swarm.manager slots
"""

import argparse
import json
import os
import random
import string
import sys
import time
from pathlib import Path

# Auto-load .env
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
SWARM_STATE = FINAL_PROJECT / "swarm" / "state.json"


def load_state() -> dict:
    if SWARM_STATE.exists():
        return json.loads(SWARM_STATE.read_text())
    return {"agents": {}}


def save_state(state: dict):
    SWARM_STATE.write_text(json.dumps(state, indent=2))


def new_agent_id() -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=6))


def _use_subscription_mode(force: bool = False) -> bool:
    """
    True when subscription CLI mode should be used.
    Priority:
      1. --subscription flag (force=True) → always subscription
      2. Slots configured in slots.json → subscription
      3. No ANTHROPIC_API_KEY in environment → subscription
      4. API key present and no slots → api-key mode
    """
    if force:
        return True
    slots_file = FINAL_PROJECT / "swarm" / "slots.json"
    if slots_file.exists():
        import json
        slots = json.loads(slots_file.read_text())
        if slots:  # non-empty list = subscription slots configured
            return True
    return "ANTHROPIC_API_KEY" not in os.environ


def _run_agent(agent_id: str, attempt: int, phase: str, force_subscription: bool = False):
    """Dispatch to subscription runner or legacy API runner."""
    if _use_subscription_mode(force=force_subscription):
        import importlib, swarm.runner as _r; importlib.reload(_r)
        from swarm.runner import spawn_with_slot_tracking
        rc = spawn_with_slot_tracking(agent_id, attempt, phase)
        if rc != 0:
            print(f"[manager] WARNING: agent subprocess exited with code {rc}")
    else:
        from swarm.agent import run_agent
        run_agent(agent_id, attempt, phase=phase)


def cmd_spawn(args):
    agent_id = args.agent_id or new_agent_id()
    attempt = args.attempt

    state = load_state()
    key = f"{agent_id}_{attempt}"
    if key in state["agents"]:
        print(f"Agent {key} already exists. Use a different agent_id or attempt.")
        sys.exit(1)

    force_sub = getattr(args, 'subscription', False)
    mode = "subscription" if _use_subscription_mode(force=force_sub) else "api-key"
    state["agents"][key] = {
        "agent_id": agent_id,
        "attempt": attempt,
        "phase": "proposal",
        "status": "running",
        "spawned_at": time.time(),
        "mode": mode,
    }
    save_state(state)

    print(f"Spawning agent {agent_id} attempt {attempt} (proposal phase) [{mode} mode]...")
    print(f"Proposal file will be: proposals/{agent_id}_{attempt}.md")
    print()

    _run_agent(agent_id, attempt, phase="proposal", force_subscription=force_sub)

    state = load_state()
    state["agents"][key]["status"] = "awaiting_approval"
    save_state(state)

    print(f"\n[manager] Agent {key} finished proposal phase.")
    print(f"Review: proposals/{agent_id}_{attempt}.md")
    print(f"Approve: python3 -m swarm.manager approve --agent_id {agent_id} --attempt {attempt}")


def cmd_approve(args):
    agent_id = args.agent_id
    attempt = args.attempt
    key = f"{agent_id}_{attempt}"

    state = load_state()
    if key not in state["agents"]:
        print(f"Agent {key} not found. Did you run spawn first?")
        sys.exit(1)

    proposal_path = FINAL_PROJECT / "proposals" / f"{agent_id}_{attempt}.md"
    if not proposal_path.exists():
        print(f"Proposal file not found: {proposal_path}")
        sys.exit(1)

    print(f"Approving agent {key} for freerun...")
    state["agents"][key]["phase"] = "freerun"
    state["agents"][key]["status"] = "running"
    save_state(state)

    force_sub = getattr(args, 'subscription', False)
    _run_agent(agent_id, attempt, phase="freerun", force_subscription=force_sub)

    state = load_state()
    state["agents"][key]["status"] = "awaiting_merge"
    save_state(state)

    print(f"\n[manager] Agent {key} finished freerun. Review PR and merge if passing.")


def cmd_status(args):
    state = load_state()
    if not state["agents"]:
        print("No agents spawned yet.")
        return

    print(f"{'Agent':<12} {'Attempt':<8} {'Phase':<12} {'Status':<20} {'Mode':<14}")
    print("-" * 70)
    for key, info in state["agents"].items():
        mode = info.get("mode", "api-key")
        print(f"{info['agent_id']:<12} {info['attempt']:<8} {info['phase']:<12} {info['status']:<20} {mode:<14}")


def cmd_slots(args):
    from swarm.slots import slot_status
    rows = slot_status()
    if not rows:
        print("No slots configured. Edit swarm/slots.json or run:")
        print("  python3 -m swarm.slots add --name agent2 --config-dir ~/.claude-agent2")
        return
    print(f"{'Slot':<12} {'Window':<28} {'Msgs':<6}  Config dir")
    print("-" * 75)
    for r in rows:
        print(f"{r['name']:<12} {r['window']:<28} {r['messages_used']:<6}  {r['config_dir']}")


def main():
    p = argparse.ArgumentParser(description="CUDA optimization agent swarm manager")
    sub = p.add_subparsers(dest="cmd")

    sp = sub.add_parser("spawn", help="Spawn a new proposal agent")
    sp.add_argument("--agent_id", default=None, help="Agent ID (random if not given)")
    sp.add_argument("--attempt", type=int, default=1)
    sp.add_argument("--subscription", action="store_true", help="Force subscription CLI mode")
    sp.add_argument("--api", action="store_true", help="Force API key mode")

    ap = sub.add_parser("approve", help="Approve proposal and start freerun")
    ap.add_argument("--agent_id", required=True)
    ap.add_argument("--attempt", type=int, default=1)
    ap.add_argument("--subscription", action="store_true", help="Force subscription CLI mode")
    ap.add_argument("--api", action="store_true", help="Force API key mode")

    sub.add_parser("status", help="Show agent status")
    sub.add_parser("slots", help="Show subscription slot window usage")

    args = p.parse_args()

    if args.cmd == "spawn":
        cmd_spawn(args)
    elif args.cmd == "approve":
        cmd_approve(args)
    elif args.cmd == "status":
        cmd_status(args)
    elif args.cmd == "slots":
        cmd_slots(args)
    else:
        p.print_help()


if __name__ == "__main__":
    # Allow `python3 swarm/manager.py` from repo root
    sys.path.insert(0, str(REPO_ROOT))
    main()
