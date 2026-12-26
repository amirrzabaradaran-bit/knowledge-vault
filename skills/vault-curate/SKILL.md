---
name: vault-curate
description: >-
  Synthesize raw transcripts, slide extractions, and notes into clean, indexed
  Markdown knowledge notes, verify links and quality rules, and sync the SQLite
  FTS5 database. Use after media-ingest or whenever creating, updating, or
  finalizing a course or topic note in the vault.
---

# Vault Note Curation & Indexing

Use this skill to turn raw transcripts (`_raw-notes/`) and verified slide/PDF data into clean, reliable, searchable notes inside your vault.

## Step 1: Load Workspace Rules & Style

Read:
1. `<workspace_root>/vault-config.json` (for `project_id`, `python_cmd`, `sub_areas`, `style`, `language`, `inbox_policy`).
2. `<workspace_root>/vault-handoff.md` (for formatting, header, and marker conventions).

## Step 2: Synthesize and Cross-Verify

1. **Read all relevant raw notes** from `_raw-notes/<slug>/` completely before drafting consolidated sections.
2. **Organize thematically, not chronologically** (group concepts logically across sessions while tagging source references such as `(ج۱-۲)` or `(Part 2)`).
3. **Apply fidelity & anti-hallucination rules:**
   - Never invent numbers, citations, URLs, or missing steps from memory.
   - If the user chose `strict` style, include dedicated trailing sections for stories/case studies, jokes/asides, referenced books/people/statistics, announcements/promotions, and technical reconciliation notes.
   - Mark unverified personal claims or quoted statistics with `ادعا:` (or `Claim:`).
   - Reconcile audio transcripts against extracted PDF slides/handouts: remove `؟` / `?` once confirmed verbatim on a slide, record explicit discrepancies when slides differ from audio, and keep `؟` / `?` only on spoken-only uncertain terms.
4. **Target folder & naming:**
   - Save finished notes in the appropriate `sub_area` (`courses/YYYY-MM-DD-<title>.md` or `notes/...`).

## Step 3: Structural & Link Verification

Before running DB sync, verify that every clickable TOC entry `[[#N. ...]]` matches a `## N. ...` heading 1:1 with zero mismatches:

### Cross-Platform Check (Python one-liner)
```bash
python3 -c "
import pathlib, re
p = pathlib.Path('<full_path_to_note.md>')
lines = p.read_text(encoding='utf-8').splitlines()
tocs = [m.group(1) for l in lines if (m := re.match(r'^\d+\.\s+\[\[#(.+)\]\]$', l))]
heads = [m.group(1) for l in lines if (m := re.match(r'^##\s+(\d+\..+)$', l))]
mismatches = [(i, t, h) for i, (t, h) in enumerate(zip(tocs, heads)) if t != h]
print(f'TOC={len(tocs)} HEAD={len(heads)} MISMATCHES={len(mismatches)} WORDS={sum(len(l.split()) for l in lines)}')
"
```
*(Use `python` on Windows if `python3` is not the active alias in `vault-config.json`.)*

Fix any mismatch immediately before proceeding.

## Step 4: Sync & Verify Database

Run using the exact `python_cmd` and `project_id` from `vault-config.json`:

```bash
<python_cmd> db.py sync --project=<project_id>
<python_cmd> db.py query --project=<project_id> "<distinct_verified_term>"
```

Confirm:
- `errors == 0` in the `sync` JSON output.
- The test `query` returns the newly written or updated file with accurate snippets.

## Step 5: Deliver Summary

Give a concise reply in the vault's configured language with:
- Clickable `file:///` links to the created/updated note and `_raw-notes/` folder.
- What was added or resolved (e.g., key sections, verified links/names/formulas from slides).
- Verification status (`TOC/Heading mismatches: 0`, `db.py sync` counts).
- Next-step reminder per `inbox_policy` (let the user know they can keep worksheets/templates or safely delete heavy media files in `inbox/`).
