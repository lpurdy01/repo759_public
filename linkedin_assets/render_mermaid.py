"""
Render mermaid diagrams to PNG using mermaid.ink API.

Usage:
  # Render all mermaid blocks from a markdown file:
  python3 render_mermaid.py docs/homework-workflow.md

  # Render a single .mmd file:
  python3 render_mermaid.py diagram.mmd out.png

The script:
1. Extracts ```mermaid ... ``` code blocks from the source file
2. POSTs each to https://mermaid.ink/img/<base64> and saves as PNG
3. Names outputs after the source file + block index, or a custom name

Note: mermaid.ink is a free public service. Since the repo is public,
sending diagram code to it is fine. Diagrams are not stored persistently.
"""

import base64
import re
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path


def mermaid_to_png(diagram_code: str, out_path: str, retries: int = 3, delay: float = 4.0):
    """Render a single mermaid diagram to a PNG file via mermaid.ink.

    Retries on 503 (rate-limit) with exponential backoff.
    The free mermaid.ink service occasionally returns 503 under load.
    """
    encoded = base64.urlsafe_b64encode(diagram_code.encode("utf-8")).decode("ascii")
    url = f"https://mermaid.ink/img/{encoded}?type=png"

    print(f"  Fetching from mermaid.ink → {out_path}")
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "render_mermaid/1.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = resp.read()
            Path(out_path).write_bytes(data)
            size_kb = len(data) // 1024
            print(f"  Saved {out_path} ({size_kb} KB)")
            return True
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:200]
            print(f"  Attempt {attempt}/{retries}: HTTP {e.code} — {body}")
            if e.code == 503 and attempt < retries:
                wait = delay * attempt
                print(f"  Waiting {wait}s before retry…")
                time.sleep(wait)
            else:
                return False
        except Exception as e:
            print(f"  ERROR: {e}")
            return False
    return False


def extract_mermaid_blocks(md_path: str):
    """Extract all ```mermaid ... ``` blocks from a markdown file.
    Returns list of (block_index, diagram_code) tuples.
    """
    text = Path(md_path).read_text()
    pattern = re.compile(r'```mermaid\s*\n(.*?)```', re.DOTALL)
    blocks = pattern.findall(text)
    return [(i, block.strip()) for i, block in enumerate(blocks)]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    src = sys.argv[1]
    src_path = Path(src)

    if src_path.suffix == ".mmd":
        # Single diagram file
        out = sys.argv[2] if len(sys.argv) > 2 else src_path.stem + ".png"
        diagram_code = src_path.read_text()
        mermaid_to_png(diagram_code, out)

    elif src_path.suffix == ".md":
        # Extract all mermaid blocks
        blocks = extract_mermaid_blocks(src)
        if not blocks:
            print(f"No ```mermaid blocks found in {src}")
            sys.exit(1)
        print(f"Found {len(blocks)} mermaid diagram(s) in {src}")
        stem = src_path.stem
        for idx, (i, code) in enumerate(blocks):
            out = f"{stem}_mermaid_{i}.png"
            print(f"\nBlock {i}:")
            print(f"  {code[:80].strip()}...")
            if idx > 0:
                time.sleep(3)   # pace requests to avoid 503 rate-limiting
            mermaid_to_png(code, out)
    else:
        print(f"Unknown file type: {src_path.suffix}. Expected .md or .mmd")
        sys.exit(1)


if __name__ == "__main__":
    main()
