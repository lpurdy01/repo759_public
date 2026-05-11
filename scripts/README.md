# Workflow Scripts

These scripts are public copies of the private repo's workflow machinery. They
are included because they show how the repo turned repeatable academic workflow
steps into agent-callable processes.

| Script | Purpose |
|---|---|
| `cache_session.py` | Initialize `HWXX/` structure and cache the current agent transcript. |
| `session_to_markdown.py` | Convert Claude Code JSONL sessions into readable Markdown traces. |
| `export_submission.py` | Export Markdown submission and attribution files to PDF. |
| `extract_lecture_slides.py` | Extract text from private lecture slide decks into agent-readable notes. |
| `export.css` / `export_header.html` | Styling support for PDF export. |

The scripts are useful as workflow examples, but the public repo intentionally
does not include homework solutions, private lecture decks, assignment specs, or
generated private transcripts.

The final-project build and benchmark scripts live in `../FinalProject/scripts/`.
