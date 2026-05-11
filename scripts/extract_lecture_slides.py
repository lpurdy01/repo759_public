#!/usr/bin/env python3
"""
Stage 1 of the lecture slide pipeline: extract text content from .pptx files
and write structured knowledge .md files.

Slides containing images/diagrams are flagged with a placeholder comment so
Stage 2 (vision API) knows which slides still need visual description.

Usage:
    python scripts/extract_lecture_slides.py              # process all, skip existing
    python scripts/extract_lecture_slides.py --force      # re-process all
    python scripts/extract_lecture_slides.py lecture05    # process one lecture
    python scripts/extract_lecture_slides.py --status     # show what's been extracted

Output:
    context_submodules/Lecture_context/knowledge/<name>.md
    context_submodules/Lecture_context/knowledge/<name>.meta.json  (for stage 2)
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
except ImportError:
    print("ERROR: python-pptx not installed. Run: pip install python-pptx")
    sys.exit(1)

REPO_ROOT = Path(__file__).parent.parent
SLIDES_DIR = REPO_ROOT / "context_submodules" / "Lecture_context" / "raw_slides" / "Lectures"
OUTPUT_DIR = REPO_ROOT / "context_submodules" / "Lecture_context" / "knowledge"

# Shape types that indicate visual content requiring stage 2 vision
VISUAL_SHAPE_TYPES = {
    13: "picture",   # MSO_SHAPE_TYPE.PICTURE
    6:  "group",     # MSO_SHAPE_TYPE.GROUP (often diagrams)
}

# Placeholder names to skip (boilerplate, not content)
SKIP_PLACEHOLDER_PATTERNS = [
    re.compile(r"slide number", re.IGNORECASE),
    re.compile(r"date placeholder", re.IGNORECASE),
    re.compile(r"footer placeholder", re.IGNORECASE),
]

# Text patterns that are boilerplate to skip
SKIP_TEXT_PATTERNS = [
    re.compile(r"^©", re.IGNORECASE),   # copyright lines
    re.compile(r"^ME759 UW"),
    re.compile(r"^Dan Negrut,?\s*20\d\d"),
]


def is_boilerplate_shape(shape):
    """Return True if the shape is known boilerplate (slide number, copyright, etc.)."""
    for pat in SKIP_PLACEHOLDER_PATTERNS:
        if pat.search(shape.name):
            return True
    return False


def is_boilerplate_text(text):
    """Return True if a text line is boilerplate to skip."""
    text = text.strip()
    if not text:
        return True
    # Bare slide number
    if re.fullmatch(r'\d{1,3}', text):
        return True
    for pat in SKIP_TEXT_PATTERNS:
        if pat.search(text):
            return True
    return False


def clean_pptx_text(raw):
    """Normalize PPTX text: replace vertical tabs, strip excess whitespace."""
    # \x0b is PowerPoint's line break within a paragraph
    text = raw.replace('\x0b', '\n').replace('\r', '\n')
    # Collapse multiple blank lines to one
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def extract_text_from_shape(shape):
    """Extract all paragraph texts from a shape's text frame. Returns list of strings."""
    if not shape.has_text_frame:
        return []
    lines = []
    for para in shape.text_frame.paragraphs:
        text = clean_pptx_text(para.text)
        if text and not is_boilerplate_text(text):
            lines.append(text)
    return lines


def detect_visual_content(slide):
    """
    Return a list of visual content descriptors for shapes that need vision API.
    Each entry: {'type': 'picture'|'group', 'name': str, 'shape_index': int}
    """
    visuals = []
    for idx, shape in enumerate(slide.shapes):
        stype = int(shape.shape_type)
        if stype in VISUAL_SHAPE_TYPES:
            visuals.append({
                'type': VISUAL_SHAPE_TYPES[stype],
                'name': shape.name,
                'shape_index': idx,
            })
    return visuals


def extract_slide(slide, slide_number):
    """
    Extract structured content from a single slide.
    Returns a dict with: number, title, body_lines, notes_lines, visuals
    """
    title_text = None
    body_lines = []

    for shape in slide.shapes:
        if is_boilerplate_shape(shape):
            continue

        # Title placeholder gets special treatment
        is_title = (shape.name.lower().startswith('title') or
                    'ctrTitle' in shape.name or
                    shape.name.lower().startswith('subtitle'))

        lines = extract_text_from_shape(shape)
        if not lines:
            continue

        if is_title and title_text is None:
            # Flatten multi-line titles to one line
            title_text = ' — '.join(l for l in lines if l)
        else:
            body_lines.extend(lines)

    # Speaker notes
    notes_lines = []
    try:
        notes_tf = slide.notes_slide.notes_text_frame
        for para in notes_tf.paragraphs:
            text = clean_pptx_text(para.text)
            if text and not is_boilerplate_text(text):
                notes_lines.append(text)
    except Exception:
        pass

    visuals = detect_visual_content(slide)

    return {
        'number': slide_number,
        'title': title_text,
        'body_lines': body_lines,
        'notes_lines': notes_lines,
        'visuals': visuals,
    }


def render_slide_markdown(slide_data):
    """Render a single slide's extracted data to markdown lines."""
    n = slide_data['number']
    title = slide_data['title']
    body = slide_data['body_lines']
    notes = slide_data['notes_lines']
    visuals = slide_data['visuals']

    lines = []

    # Slide heading
    if title:
        lines.append(f"## Slide {n}: {title}")
    else:
        lines.append(f"## Slide {n}")
    lines.append("")

    # Body text
    if body:
        for item in body:
            # Multi-line items (contain \n) get rendered as paragraphs
            if '\n' in item:
                for sub in item.split('\n'):
                    sub = sub.strip()
                    if sub:
                        lines.append(f"- {sub}")
            else:
                lines.append(f"- {item}")
        lines.append("")

    # Visual content placeholder for stage 2
    if visuals:
        pic_count = sum(1 for v in visuals if v['type'] == 'picture')
        grp_count = sum(1 for v in visuals if v['type'] == 'group')
        parts = []
        if pic_count:
            parts.append(f"{pic_count} image{'s' if pic_count > 1 else ''}")
        if grp_count:
            parts.append(f"{grp_count} diagram group{'s' if grp_count > 1 else ''}")
        lines.append(f"> **[VISUAL CONTENT — Stage 2 pending]** "
                     f"This slide contains {', '.join(parts)}. "
                     f"Run stage 2 (vision API) to add descriptions.")
        lines.append("")

    # Speaker notes
    if notes:
        lines.append("**Notes:**")
        for note in notes:
            if '\n' in note:
                lines.append(note)
            else:
                lines.append(f"> {note}")
        lines.append("")

    lines.append("---")
    lines.append("")
    return lines


def slides_to_markdown(all_slides, lecture_name, pptx_path):
    """Render all extracted slide data to a full markdown document."""
    lines = [
        f"# {lecture_name}",
        "",
        f"*Source: `{pptx_path.name}` — Stage 1 text extraction (images not yet described)*",
        "",
        "---",
        "",
    ]

    # Summary: slides with visual content
    visual_slides = [s for s in all_slides if s['visuals']]
    if visual_slides:
        lines.append(f"**Note:** {len(visual_slides)} slide(s) contain images/diagrams "
                     f"(slides {', '.join(str(s['number']) for s in visual_slides)}) "
                     f"— marked below for Stage 2 vision extraction.")
        lines.append("")
        lines.append("---")
        lines.append("")

    for slide_data in all_slides:
        lines.extend(render_slide_markdown(slide_data))

    return '\n'.join(lines)


def build_meta(all_slides, pptx_path, output_md):
    """Build the JSON metadata sidecar for stage 2 processing."""
    visual_slides = [
        {
            'slide_number': s['number'],
            'title': s['title'],
            'visuals': s['visuals'],
        }
        for s in all_slides if s['visuals']
    ]
    return {
        'source_pptx': str(pptx_path),
        'output_md': str(output_md),
        'total_slides': len(all_slides),
        'stage1_complete': True,
        'stage2_complete': False,
        'slides_needing_vision': visual_slides,
    }


def infer_lecture_name(pptx_path):
    """Turn 'lecture05-20260130.pptx' into 'Lecture 05 — 2026-01-30'."""
    stem = pptx_path.stem
    m = re.match(r'lecture(\d+)-(\d{4})(\d{2})(\d{2})', stem)
    if m:
        num = int(m.group(1))
        date = f"{m.group(2)}-{m.group(3)}-{m.group(4)}"
        return f"Lecture {num:02d} — {date}"
    return stem


def process_pptx(pptx_path, force=False):
    """Process one PPTX file. Returns True if extraction was performed."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    stem = pptx_path.stem
    output_md = OUTPUT_DIR / f"{stem}.md"
    output_meta = OUTPUT_DIR / f"{stem}.meta.json"

    if output_md.exists() and not force:
        print(f"  skip  {stem} (already extracted; use --force to redo)")
        return False

    lecture_name = infer_lecture_name(pptx_path)
    print(f"  extracting  {stem}...", end=' ', flush=True)

    prs = Presentation(str(pptx_path))
    all_slides = [extract_slide(slide, i + 1) for i, slide in enumerate(prs.slides)]

    md_content = slides_to_markdown(all_slides, lecture_name, pptx_path)
    output_md.write_text(md_content, encoding='utf-8')

    meta = build_meta(all_slides, pptx_path, output_md)
    output_meta.write_text(json.dumps(meta, indent=2), encoding='utf-8')

    visual_count = len(meta['slides_needing_vision'])
    print(f"{len(all_slides)} slides ({visual_count} need vision) → {output_md.name}")
    return True


def show_status():
    """Print extraction status for all lecture files."""
    pptx_files = sorted(SLIDES_DIR.glob('*.pptx'))
    if not pptx_files:
        print("No PPTX files found in", SLIDES_DIR)
        return

    print(f"{'Lecture':<35} {'MD':>5} {'Slides':>7} {'Needs vision':>13} {'Stage2':>7}")
    print("-" * 70)
    for pptx in pptx_files:
        stem = pptx.stem
        md = OUTPUT_DIR / f"{stem}.md"
        meta_path = OUTPUT_DIR / f"{stem}.meta.json"

        if not md.exists():
            print(f"{stem:<35} {'no':>5}")
            continue

        meta = {}
        if meta_path.exists():
            meta = json.loads(meta_path.read_text())

        n_slides = meta.get('total_slides', '?')
        n_vision = len(meta.get('slides_needing_vision', []))
        stage2 = 'done' if meta.get('stage2_complete') else 'pending'
        print(f"{stem:<35} {'yes':>5} {n_slides:>7} {n_vision:>13} {stage2:>7}")


def main():
    parser = argparse.ArgumentParser(
        description='Stage 1: Extract text from lecture PPTX slides to markdown.')
    parser.add_argument('filter', nargs='?',
                        help='Filter by lecture name substring (e.g., "lecture05")')
    parser.add_argument('--force', '-f', action='store_true',
                        help='Re-extract even if output already exists')
    parser.add_argument('--status', action='store_true',
                        help='Show extraction status and exit')
    args = parser.parse_args()

    if args.status:
        show_status()
        return

    pptx_files = sorted(SLIDES_DIR.glob('*.pptx'))

    if args.filter:
        pptx_files = [f for f in pptx_files if args.filter in f.name]

    if not pptx_files:
        print(f"No PPTX files found (filter={args.filter!r})")
        sys.exit(1)

    print(f"Processing {len(pptx_files)} file(s) → {OUTPUT_DIR.relative_to(REPO_ROOT)}")
    processed = sum(1 for f in pptx_files if process_pptx(f, force=args.force))
    print(f"\n{processed} file(s) extracted.")
    if processed:
        print(f"Run with --status to see which slides still need vision extraction.")


if __name__ == '__main__':
    main()
