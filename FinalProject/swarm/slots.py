"""
swarm/slots.py — Subscription slot tracker for multi-account Claude Code agents.

Each slot = a CLAUDE_CONFIG_DIR pointing to a separately authenticated account.
Tracks 5-hour window usage so the dispatcher can pick the least-exhausted slot.

Slot config lives in swarm/slots.json.  Add new accounts by editing that file
or calling `python3 -m swarm.slots add --name agent2 --config-dir ~/.claude-agent2`.
"""

import json
import time
from pathlib import Path

SLOTS_FILE = Path(__file__).parent / "slots.json"
WINDOW_SECONDS = 5 * 3600  # 5-hour rolling window per account

_DEFAULT_SLOTS = [
    {
        "name": "agent1",
        "config_dir": str(Path.home() / ".claude-agent1"),
        "window_start": None,
        "messages_used": 0,
    }
]


def load_slots() -> list:
    if SLOTS_FILE.exists():
        return json.loads(SLOTS_FILE.read_text())
    save_slots(_DEFAULT_SLOTS)
    return list(_DEFAULT_SLOTS)


def save_slots(slots: list):
    SLOTS_FILE.write_text(json.dumps(slots, indent=2))


def _expire_windows(slots: list) -> list:
    now = time.time()
    for slot in slots:
        if slot["window_start"] and (now - slot["window_start"]) > WINDOW_SECONDS:
            slot["window_start"] = None
            slot["messages_used"] = 0
    return slots


def best_slot() -> dict | None:
    """Return the slot with the most remaining quota (fresh window first)."""
    slots = _expire_windows(load_slots())
    save_slots(slots)

    # Prefer slots with no active window (full quota)
    fresh = [s for s in slots if not s["window_start"]]
    if fresh:
        return fresh[0]

    # Otherwise pick the one closest to its 5hr reset
    return min(slots, key=lambda s: s["window_start"])


def record_message(slot_name: str):
    """Call after each agent launch to advance the window counter."""
    slots = _expire_windows(load_slots())
    now = time.time()
    for slot in slots:
        if slot["name"] == slot_name:
            if not slot["window_start"]:
                slot["window_start"] = now
            slot["messages_used"] += 1
    save_slots(slots)


def slot_status() -> list:
    """Human-readable status for all slots."""
    slots = _expire_windows(load_slots())
    save_slots(slots)
    now = time.time()
    rows = []
    for s in slots:
        if s["window_start"]:
            elapsed = now - s["window_start"]
            remaining_min = max(0, int((WINDOW_SECONDS - elapsed) / 60))
            window_str = f"{remaining_min}min remaining"
        else:
            window_str = "fresh (no active window)"
        rows.append({
            "name": s["name"],
            "config_dir": s["config_dir"],
            "messages_used": s["messages_used"],
            "window": window_str,
        })
    return rows


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    import argparse
    p = argparse.ArgumentParser(description="Manage Claude Code subscription slots")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("status", help="Show all slot window usage")

    ap = sub.add_parser("add", help="Register a new slot")
    ap.add_argument("--name", required=True)
    ap.add_argument("--config-dir", required=True)

    rp = sub.add_parser("reset", help="Reset a slot's window counter")
    rp.add_argument("--name", required=True)

    args = p.parse_args()

    if args.cmd == "status" or args.cmd is None:
        rows = slot_status()
        if not rows:
            print("No slots configured.")
        for r in rows:
            print(f"  {r['name']:<12} {r['window']:<28} msgs={r['messages_used']}  dir={r['config_dir']}")

    elif args.cmd == "add":
        slots = load_slots()
        if any(s["name"] == args.name for s in slots):
            print(f"Slot '{args.name}' already exists.")
            return
        slots.append({"name": args.name, "config_dir": args.config_dir,
                       "window_start": None, "messages_used": 0})
        save_slots(slots)
        print(f"Added slot '{args.name}' → {args.config_dir}")

    elif args.cmd == "reset":
        slots = load_slots()
        for s in slots:
            if s["name"] == args.name:
                s["window_start"] = None
                s["messages_used"] = 0
        save_slots(slots)
        print(f"Reset slot '{args.name}'")


if __name__ == "__main__":
    main()
