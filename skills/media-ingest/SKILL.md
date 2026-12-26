---
name: media-ingest
description: >-
  Extract full transcripts from audio/video files and verify details from slide PDFs
  or Excel spreadsheets placed in the vault inbox. Use when the user adds .mp4, .mkv,
  .m4a, .mp3, .wav, .pdf, or .xlsx files to extract text, prepare raw notes, or
  resolve uncertain names, links, formulas, and tables.
---

# Media & Slide Ingestion Workflow

Use this workflow to extract accurate text from multimedia courses, podcasts, and slide decks while keeping token usage low and disk clutter temporary.

## Preflight

1. Read `<workspace_root>/vault-config.json` (if missing, run the `vault-setup` skill first).
2. Inspect the target folder (typically `inbox/`) and list file names, sizes, and extensions.
3. Verify `ffmpeg` / `ffprobe` availability before processing audio or video.

## Part A: Audio & Video Extraction (`ffmpeg` + Parallel `Flash` Subagents)

Never pass raw video files or large `.m4a` / `.wav` files (> 10 MB or > 15 min) directly into `read_file` (large `.m4a` attachments often fail or get omitted as unavailable). Always convert to compact mono MP3 chunks first.

### 1. Check duration and split into 13-minute mono MP3 chunks (`64k`, `16kHz`)

Create a temporary directory `<workspace_root>/_temp-audio/` and extract segments cleanly:

- **Windows (PowerShell 5.1+):**
  ```powershell
  $src = '<full_path_to_media_file>'
  $tmp = '<workspace_root>\_temp-audio'
  New-Item -ItemType Directory -Force -Path $tmp | Out-Null
  ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 $src
  ffmpeg -y -v error -i $src -vn -ac 1 -ar 16000 -c:a libmp3lame -b:a 64k -f segment -segment_time 780 -reset_timestamps 1 "$tmp\part_%02d.mp3"
  Get-ChildItem -LiteralPath $tmp | Select-Object Name, Length | Format-Table -AutoSize
  ```

- **macOS / Linux (`bash`):**
  ```bash
  SRC="<full_path_to_media_file>"
  TMP="<workspace_root>/_temp-audio"
  mkdir -p "$TMP"
  ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$SRC"
  ffmpeg -y -v error -i "$SRC" -vn -ac 1 -ar 16000 -c:a libmp3lame -b:a 64k -f segment -segment_time 780 -reset_timestamps 1 "$TMP/part_%02d.mp3"
  ls -lh "$TMP"
  ```

### 2. Define and Launch `audio-transcriber` Subagents in Parallel

1. Define a read-only `audio-transcriber` subagent via `define_subagent` (`EnableWriteTools: false`):
   - Instruct it to call `read_file` with `AudioOptions: { StartTime: 0, EndTime: 785000 }` on its assigned `.mp3` chunk (splitting in half `0..400000` and `400000..785000` if needed).
   - Instruct it to transcribe ALL spoken words faithfully without summarizing, omitting stories/examples, or inventing unclear names (mark genuinely unclear names/terms with `؟` / `?`), and report exact last spoken timestamp if audio ends early.
2. Launch all chunk subagents in parallel with `Model: "flash"`.
3. **Fallback on `INVALID_ARGUMENT` / malformed segment:** If any chunk returns a media error, re-encode that specific time window directly from `$src` into two clean 3–6 minute halves using `-ss <start_sec> -t <dur_sec> -c:a libmp3lame` and transcribe those halves.

### 3. Save Raw Notes & Clean Up `_temp-audio/` Immediately

1. Stitch segments seamlessly across split boundaries without dropping any word.
2. Write the faithful raw transcript(s) into `<workspace_root>/_raw-notes/<slug>/` (e.g., `part-01.md` or `<filename>-raw.md`).
3. Delete `<workspace_root>/_temp-audio/` immediately after verifying all raw note files exist and are complete.

## Part B: Slide PDFs & Spreadsheets

1. **Slide PDFs:**
   - Define a read-only `slide-inspector` subagent via `define_subagent` (`EnableWriteTools: false`).
   - Invoke `slide-inspector` in parallel with `Model: "flash"` on each slide PDF.
   - Give each subagent an explicit checklist:
     1) Exact page count and whether `read_file` returned all pages cleanly without truncation;
     2) Exact English/Persian spellings for every `?`-marked name, brand, or term;
     3) Exact URLs, coupon codes, formulas, numeric tables, and checklists;
     4) Visual-only slide content or slides skipped during spoken lectures.
2. **Spreadsheets (`.xlsx` / `.csv`):**
   - Inspect via `read_file` (`SpreadsheetOptions: { ContentLayers: ["data", "formulas"] }`), or parse `.xlsx` directly via Python's built-in `zipfile` + `xml.etree.ElementTree` if summary structure is needed.

## Cleanup Rule

Never delete the user's original source files in `inbox/` automatically unless the user explicitly asks you to delete them.
