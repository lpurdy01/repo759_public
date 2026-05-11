#!/usr/bin/env python3
"""
Cache the current Claude Code session when finalizing an assignment.

This script:
1. Converts the current session to markdown
2. Copies it to the appropriate assignment transcript folder
3. Updates the attribution file with the session link

Usage:
    python cache_session.py HW01           # Cache for HW01
    python cache_session.py HW01 --final   # Mark as final submission cache
"""

import argparse
import shutil
from datetime import datetime
from pathlib import Path
import subprocess
import sys

REPO_PATH = Path(__file__).parent.parent
TRANSCRIPTS_DIR = REPO_PATH / "transcripts"
ATTRIBUTION_DIR = REPO_PATH / "attribution"
SCRIPTS_DIR = REPO_PATH / "scripts"


def cache_session(hw_name, is_final=False):
    """Cache the current session for an assignment."""

    # Create assignment-specific transcript directory
    hw_transcripts = TRANSCRIPTS_DIR / hw_name
    hw_transcripts.mkdir(parents=True, exist_ok=True)

    # Convert current session
    result = subprocess.run(
        [sys.executable, SCRIPTS_DIR / "session_to_markdown.py"],
        capture_output=True,
        text=True,
        cwd=REPO_PATH
    )

    if result.returncode != 0:
        print(f"Error converting session: {result.stderr}")
        return None

    # Find the generated file (most recent in transcripts/)
    transcript_files = sorted(TRANSCRIPTS_DIR.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not transcript_files:
        print("No transcript file generated")
        return None

    latest_transcript = transcript_files[0]

    # Generate new filename
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    suffix = "_FINAL" if is_final else ""
    new_name = f"{timestamp}{suffix}.md"
    dest_path = hw_transcripts / new_name

    # Move to assignment folder
    shutil.move(latest_transcript, dest_path)
    print(f"Session cached: {dest_path}")

    # Update attribution file if it exists
    attr_file = ATTRIBUTION_DIR / f"{hw_name}_ATTRIBUTION.md"
    if attr_file.exists():
        with open(attr_file, 'r') as f:
            content = f.read()

        # Add session link if placeholder exists
        if "[Link to transcript file]" in content:
            rel_path = dest_path.relative_to(REPO_PATH)
            content = content.replace(
                "[Link to transcript file]",
                f"[{new_name}]({rel_path})"
            )
            with open(attr_file, 'w') as f:
                f.write(content)
            print(f"Attribution file updated: {attr_file}")

    return dest_path


def init_assignment(hw_name):
    """Initialize files for a new assignment."""

    # Create directories
    hw_dir = REPO_PATH / hw_name
    hw_dir.mkdir(exist_ok=True)

    hw_transcripts = TRANSCRIPTS_DIR / hw_name
    hw_transcripts.mkdir(parents=True, exist_ok=True)

    # Copy templates
    attr_template = REPO_PATH / "templates" / "ATTRIBUTION_TEMPLATE.md"
    attr_dest = ATTRIBUTION_DIR / f"{hw_name}_ATTRIBUTION.md"

    if attr_template.exists() and not attr_dest.exists():
        content = attr_template.read_text()
        content = content.replace("[XX]", hw_name.replace("HW", ""))
        attr_dest.write_text(content)
        print(f"Created: {attr_dest}")

    sub_template = REPO_PATH / "templates" / "SUBMISSION_TEMPLATE.md"
    sub_dest = REPO_PATH / "submissions" / f"{hw_name}_submission.md"

    if sub_template.exists() and not sub_dest.exists():
        content = sub_template.read_text()
        content = content.replace("[XX]", hw_name.replace("HW", ""))
        sub_dest.write_text(content)
        print(f"Created: {sub_dest}")

    # Create Euler working directory (requires active SSH ControlMaster)
    euler_result = subprocess.run(
        ["ssh", "-O", "check", "euler"],
        capture_output=True, text=True
    )
    if euler_result.returncode == 0:
        euler_mkdir = subprocess.run(
            ["ssh", "euler", f"mkdir -p ~/{hw_name}"],
            capture_output=True, text=True
        )
        if euler_mkdir.returncode == 0:
            print(f"Created Euler directory: ~/{hw_name}")
        else:
            print(f"Warning: Could not create Euler directory: {euler_mkdir.stderr.strip()}")
    else:
        print(f"  Euler not connected — run 'ssh euler' first, then create ~/{hw_name} manually")

    print(f"\nAssignment {hw_name} initialized!")
    print(f"  Code directory: {hw_dir}")
    print(f"  Attribution: {attr_dest}")
    print(f"  Submission draft: {sub_dest}")
    print(f"  Transcripts: {hw_transcripts}")
    print(f"  Euler: ~/{hw_name}/")


def main():
    parser = argparse.ArgumentParser(description='Cache AI assistant session for assignment')
    parser.add_argument('hw_name', help='Assignment name (e.g., HW01)')
    parser.add_argument('--final', '-f', action='store_true', help='Mark as final submission')
    parser.add_argument('--init', '-i', action='store_true', help='Initialize new assignment')

    args = parser.parse_args()

    # Normalize HW name
    hw_name = args.hw_name.upper()
    if not hw_name.startswith("HW"):
        hw_name = f"HW{hw_name}"

    if args.init:
        init_assignment(hw_name)
    else:
        cache_session(hw_name, args.final)


if __name__ == '__main__':
    main()
