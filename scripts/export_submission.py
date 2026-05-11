#!/usr/bin/env python3
"""
Export submission and attribution markdown files to PDF for Canvas upload.

Requires: pandoc, wkhtmltopdf

Usage:
    python export_submission.py HW01              # Export both submission and attribution
    python export_submission.py HW01 --submission # Export only submission
    python export_submission.py HW01 --attribution # Export only attribution
    python export_submission.py HW01 --no-clean   # Keep comment tags in output
"""

import argparse
import subprocess
import re
from pathlib import Path

REPO_PATH = Path(__file__).parent.parent
SUBMISSIONS_DIR = REPO_PATH / "submissions"
ATTRIBUTION_DIR = REPO_PATH / "attribution"


def fix_image_paths(content, base_dir):
    """Convert relative image paths to absolute paths for PDF rendering."""
    def replace_path(match):
        alt_text = match.group(1)
        rel_path = match.group(2)
        # Convert relative path to absolute
        abs_path = (base_dir / rel_path).resolve()
        if abs_path.exists():
            return f'![{alt_text}]({abs_path})'
        return match.group(0)  # Keep original if file not found

    return re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', replace_path, content)


def simplify_latex(content):
    """Convert LaTeX math to plain text for wkhtmltopdf compatibility."""
    # Convert display math blocks to readable text
    def simplify_math(match):
        math = match.group(1).strip()
        # Simple substitutions for common LaTeX
        math = re.sub(r'\\sum_\{([^}]+)\}\^\{([^}]+)\}', r'Σ(\1 to \2)', math)
        math = re.sub(r'\\frac\{([^}]+)\}\{([^}]+)\}', r'(\1)/(\2)', math)
        math = re.sub(r'\\omega', 'ω', math)
        math = re.sub(r'\\cdot', '·', math)
        math = re.sub(r'\\left\(', '(', math)
        math = re.sub(r'\\right\)', ')', math)
        math = re.sub(r'\\;', ' ', math)
        math = re.sub(r'\s+', ' ', math)
        return f'\n`{math.strip()}`\n'

    content = re.sub(r'\$\$\s*(.+?)\s*\$\$', simplify_math, content, flags=re.DOTALL)
    return content


def clean_submission(content, base_dir=None):
    """Remove HTML comment tags used for collaboration tagging in submission files."""
    # Remove tag comments like <!-- LEVI: --> and <!-- CLAUDE: -->
    content = re.sub(r'<!--\s*(LEVI|CLAUDE|COLLAB|Note):.*?-->\n?', '', content, flags=re.DOTALL)
    # Remove the tagging guide section at the end
    content = re.sub(r'<!--\s*\nTAGGING GUIDE:.*?-->\s*$', '', content, flags=re.DOTALL)
    # Fix image paths if base_dir provided
    if base_dir:
        content = fix_image_paths(content, base_dir)
    # Simplify LaTeX for wkhtmltopdf
    content = simplify_latex(content)
    return content.strip() + '\n'


def clean_attribution(content):
    """Remove internal guidance sections from attribution files."""
    # Remove the Attribution Categories Guide section
    content = re.sub(r'## Attribution Categories Guide.*?(?=##|$)', '', content, flags=re.DOTALL)
    return content.strip() + '\n'


def export_to_pdf(input_path, output_path, title, clean_func=None, clean=True):
    """Export markdown to PDF using pandoc + wkhtmltopdf."""

    if not input_path.exists():
        print(f"File not found: {input_path}")
        return None

    # Read and optionally clean content
    content = input_path.read_text()
    if clean and clean_func:
        # Pass base_dir for image path resolution
        if clean_func == clean_submission:
            content = clean_func(content, input_path.parent)
        else:
            content = clean_func(content)

    # Create temp file with cleaned content
    temp_md = input_path.with_suffix('.tmp.md')
    temp_md.write_text(content)

    # Run pandoc with wkhtmltopdf
    try:
        header_file = Path(__file__).parent / 'export_header.html'
        result = subprocess.run([
            'pandoc',
            str(temp_md),
            '-o', str(output_path),
            '--standalone',
            '--pdf-engine=wkhtmltopdf',
            '--metadata', f'title={title}',
            '--include-in-header', str(header_file),
            '--pdf-engine-opt=-T', '--pdf-engine-opt=5mm',
            '--pdf-engine-opt=-B', '--pdf-engine-opt=5mm',
            '--pdf-engine-opt=-L', '--pdf-engine-opt=5mm',
            '--pdf-engine-opt=-R', '--pdf-engine-opt=5mm',
        ], capture_output=True, text=True)

        if result.returncode != 0:
            print(f"Error exporting {input_path.name}:")
            print(result.stderr)
            temp_md.unlink()
            return None

        print(f"Exported: {output_path}")
        temp_md.unlink()
        return output_path

    except FileNotFoundError as e:
        print(f"Missing dependency: {e}")
        print("Install with: sudo apt-get install pandoc wkhtmltopdf")
        if temp_md.exists():
            temp_md.unlink()
        return None


def main():
    parser = argparse.ArgumentParser(description='Export submission/attribution to PDF')
    parser.add_argument('hw_name', help='Assignment name (e.g., HW01)')
    parser.add_argument('--no-clean', action='store_true', help='Keep comment tags')
    parser.add_argument('--submission', action='store_true', help='Export only submission')
    parser.add_argument('--attribution', action='store_true', help='Export only attribution')

    args = parser.parse_args()

    hw_name = args.hw_name.upper()
    if not hw_name.startswith("HW"):
        hw_name = f"HW{hw_name}"

    clean = not args.no_clean
    export_both = not args.submission and not args.attribution

    results = []

    # Export submission
    if args.submission or export_both:
        submission_md = SUBMISSIONS_DIR / f"{hw_name}_submission.md"
        submission_pdf = SUBMISSIONS_DIR / f"{hw_name}_submission.pdf"
        result = export_to_pdf(
            submission_md, submission_pdf,
            f"{hw_name} Submission",
            clean_submission, clean
        )
        if result:
            results.append(result)

    # Export attribution
    if args.attribution or export_both:
        attribution_md = ATTRIBUTION_DIR / f"{hw_name}_ATTRIBUTION.md"
        attribution_pdf = ATTRIBUTION_DIR / f"{hw_name}_ATTRIBUTION.pdf"
        result = export_to_pdf(
            attribution_md, attribution_pdf,
            f"{hw_name} Attribution",
            clean_attribution, clean
        )
        if result:
            results.append(result)

    if results:
        print(f"\nReady for Canvas upload:")
        for r in results:
            print(f"  {r}")


if __name__ == '__main__':
    main()
