#!/usr/bin/env python3
"""
Convert Claude Code session JSONL files to readable Markdown transcripts.

Usage:
    python session_to_markdown.py                    # Convert current/latest session
    python session_to_markdown.py <session_id>       # Convert specific session
    python session_to_markdown.py --list             # List available sessions
    python session_to_markdown.py --all              # Convert all sessions
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
import argparse
import re

REPO_PATH = Path(__file__).parent.parent
TRANSCRIPTS_DIR = REPO_PATH / "transcripts"
# Configuration. Claude Code stores project sessions under a path-derived key;
# allow an override so the public workflow is not tied to one local checkout.
CLAUDE_PROJECTS_DIR = Path(os.environ.get(
    "CLAUDE_PROJECTS_DIR",
    Path.home() / ".claude" / "projects",
))
PROJECT_KEY = os.environ.get(
    "CLAUDE_PROJECT_KEY",
    "-" + str(REPO_PATH.resolve()).strip("/").replace("/", "-"),
)


def get_project_sessions_dir():
    """Get the directory containing session files for this project."""
    return CLAUDE_PROJECTS_DIR / PROJECT_KEY


def list_sessions():
    """List all available sessions for this project."""
    sessions_dir = get_project_sessions_dir()
    if not sessions_dir.exists():
        print(f"No sessions directory found: {sessions_dir}")
        return []

    sessions = []
    for f in sessions_dir.glob("*.jsonl"):
        # Skip agent files
        if f.name.startswith("agent-"):
            continue

        # Get first and last timestamps
        first_ts = None
        last_ts = None
        message_count = 0

        with open(f, 'r') as file:
            for line in file:
                try:
                    data = json.loads(line)
                    if 'timestamp' in data:
                        ts = data['timestamp']
                        if first_ts is None:
                            first_ts = ts
                        last_ts = ts
                    if data.get('type') in ['user', 'assistant']:
                        message_count += 1
                except json.JSONDecodeError:
                    continue

        sessions.append({
            'id': f.stem,
            'path': f,
            'first_ts': first_ts,
            'last_ts': last_ts,
            'messages': message_count
        })

    # Sort by last timestamp (most recent first)
    sessions.sort(key=lambda x: x['last_ts'] or '', reverse=True)
    return sessions


def parse_session(session_path):
    """Parse a JSONL session file and extract messages."""
    messages = []

    with open(session_path, 'r') as f:
        for line in f:
            try:
                data = json.loads(line)

                # Skip non-message entries
                if data.get('type') not in ['user', 'assistant']:
                    continue

                msg = data.get('message', {})
                content = msg.get('content', [])
                role = msg.get('role', data.get('type'))
                timestamp = data.get('timestamp', '')

                # Extract text content
                text_parts = []
                tool_calls = []
                thinking = []

                # content can be a plain string in some user messages
                if isinstance(content, str):
                    text_parts.append(content)
                    content = []

                for item in content:
                    if isinstance(item, dict):
                        if item.get('type') == 'text':
                            text_parts.append(item.get('text', ''))
                        elif item.get('type') == 'tool_use':
                            tool_calls.append({
                                'name': item.get('name'),
                                'input': item.get('input', {})
                            })
                        elif item.get('type') == 'thinking':
                            thinking.append(item.get('thinking', ''))
                        elif item.get('type') == 'tool_result':
                            # Tool results - could include but often verbose
                            pass
                    elif isinstance(item, str):
                        text_parts.append(item)

                if text_parts or tool_calls or thinking:
                    messages.append({
                        'role': role,
                        'timestamp': timestamp,
                        'text': '\n'.join(text_parts),
                        'tool_calls': tool_calls,
                        'thinking': thinking
                    })

            except json.JSONDecodeError:
                continue

    return messages


def format_timestamp(ts_str):
    """Format ISO timestamp to readable format."""
    if not ts_str:
        return ""
    try:
        dt = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
        return dt.strftime('%Y-%m-%d %H:%M:%S UTC')
    except:
        return ts_str


def messages_to_markdown(messages, session_id, include_thinking=False, include_tools=True):
    """Convert parsed messages to markdown format."""
    lines = []

    # Header
    if messages:
        first_ts = messages[0].get('timestamp', '')
        last_ts = messages[-1].get('timestamp', '')
        lines.append(f"# Claude Code Session Transcript")
        lines.append(f"")
        lines.append(f"**Session ID:** `{session_id}`")
        lines.append(f"**Started:** {format_timestamp(first_ts)}")
        lines.append(f"**Ended:** {format_timestamp(last_ts)}")
        lines.append(f"**Messages:** {len(messages)}")
        lines.append(f"")
        lines.append(f"---")
        lines.append(f"")

    # Messages
    for i, msg in enumerate(messages):
        role = msg['role']
        timestamp = format_timestamp(msg['timestamp'])
        text = msg['text']
        tool_calls = msg.get('tool_calls', [])
        thinking = msg.get('thinking', [])

        # Role header
        if role == 'user':
            lines.append(f"## User [{timestamp}]")
        else:
            lines.append(f"## Assistant [{timestamp}]")
        lines.append(f"")

        # Thinking (optional)
        if include_thinking and thinking:
            lines.append(f"<details>")
            lines.append(f"<summary>Internal Thinking</summary>")
            lines.append(f"")
            for t in thinking:
                lines.append(t)
            lines.append(f"")
            lines.append(f"</details>")
            lines.append(f"")

        # Main text
        if text:
            # Clean up system reminders for readability
            text = re.sub(r'<system-reminder>.*?</system-reminder>', '[system reminder removed]', text, flags=re.DOTALL)
            text = re.sub(r'<ide_opened_file>.*?</ide_opened_file>', lambda m: f"*[IDE: {m.group(0)}]*", text)
            lines.append(text)
            lines.append(f"")

        # Tool calls (optional)
        if include_tools and tool_calls:
            lines.append(f"**Tool Calls:**")
            for tc in tool_calls:
                name = tc.get('name', 'unknown')
                inp = tc.get('input', {})
                # Summarize input
                if name == 'Read':
                    lines.append(f"- `Read`: {inp.get('file_path', 'unknown')}")
                elif name == 'Write':
                    lines.append(f"- `Write`: {inp.get('file_path', 'unknown')}")
                elif name == 'Edit':
                    lines.append(f"- `Edit`: {inp.get('file_path', 'unknown')}")
                elif name == 'Bash':
                    cmd = inp.get('command', '')[:80]
                    lines.append(f"- `Bash`: `{cmd}`...")
                elif name == 'Glob':
                    lines.append(f"- `Glob`: {inp.get('pattern', 'unknown')}")
                elif name == 'Grep':
                    lines.append(f"- `Grep`: {inp.get('pattern', 'unknown')}")
                else:
                    lines.append(f"- `{name}`")
            lines.append(f"")

        lines.append(f"---")
        lines.append(f"")

    return '\n'.join(lines)


def convert_session(session_id=None, output_path=None, include_thinking=False):
    """Convert a session to markdown."""
    sessions = list_sessions()

    if not sessions:
        print("No sessions found.")
        return None

    # Find the session
    if session_id:
        session = next((s for s in sessions if s['id'] == session_id), None)
        if not session:
            print(f"Session {session_id} not found.")
            return None
    else:
        # Use most recent
        session = sessions[0]

    print(f"Converting session: {session['id']}")
    print(f"  Messages: {session['messages']}")
    print(f"  Time range: {format_timestamp(session['first_ts'])} to {format_timestamp(session['last_ts'])}")

    # Parse and convert
    messages = parse_session(session['path'])
    markdown = messages_to_markdown(messages, session['id'], include_thinking=include_thinking)

    # Output path
    if not output_path:
        # Create date-based filename
        if session['first_ts']:
            try:
                dt = datetime.fromisoformat(session['first_ts'].replace('Z', '+00:00'))
                date_str = dt.strftime('%Y-%m-%d')
            except:
                date_str = 'unknown'
        else:
            date_str = 'unknown'

        TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        output_path = TRANSCRIPTS_DIR / f"{date_str}_{session['id'][:8]}.md"

    # Write output
    with open(output_path, 'w') as f:
        f.write(markdown)

    print(f"  Output: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description='Convert Claude Code sessions to Markdown')
    parser.add_argument('session_id', nargs='?', help='Session ID to convert')
    parser.add_argument('--list', '-l', action='store_true', help='List available sessions')
    parser.add_argument('--all', '-a', action='store_true', help='Convert all sessions')
    parser.add_argument('--output', '-o', help='Output file path')
    parser.add_argument('--thinking', '-t', action='store_true', help='Include internal thinking')

    args = parser.parse_args()

    if args.list:
        sessions = list_sessions()
        print(f"Available sessions for {PROJECT_KEY}:")
        print(f"{'ID':<40} {'Messages':<10} {'Last Activity':<25}")
        print("-" * 75)
        for s in sessions:
            print(f"{s['id']:<40} {s['messages']:<10} {format_timestamp(s['last_ts']):<25}")
        return

    if args.all:
        sessions = list_sessions()
        for s in sessions:
            convert_session(s['id'], include_thinking=args.thinking)
        return

    convert_session(args.session_id, args.output, include_thinking=args.thinking)


if __name__ == '__main__':
    main()
