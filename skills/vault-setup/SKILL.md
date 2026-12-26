---
name: vault-setup
description: >-
  Interactive setup wizard for a Knowledge Vault workspace. Use when the user asks
  to initialize, configure, or customize a learning vault / data bank ("بانک دیتا"),
  or when vault-config.json and db.py do not yet exist in the workspace root.
  Checks Python and ffmpeg across Windows, macOS, and Linux, interviews the user
  about vault preferences, and generates directories, db.py, GEMINI.md, AGENTS.md,
  and vault-handoff.md.
---

# Knowledge Vault Setup Wizard

Run this interactive onboarding flow to configure an isolated, searchable Knowledge Vault in the current workspace.

## Step 1: Cross-Platform Environment Preflight

Detect the operating system and check both **Python (>= 3.8)** and **`ffmpeg` / `ffprobe`** before creating anything.

### Windows (PowerShell 5.1+ — never use `&&` or `||`)
```powershell
$pyCmd = $null
foreach ($cand in @('py -3', 'python', 'python3')) {
  $exe = ($cand -split ' ')[0]
  $cmdInfo = Get-Command $exe -ErrorAction SilentlyContinue
  if ($cmdInfo -and $cmdInfo.Source -notlike '*\WindowsApps\*') {
    $ver = Invoke-Expression "$cand --version 2>&1"
    if ($LASTEXITCODE -eq 0) { $pyCmd = $cand; Write-Output "Python OK ($cand): $ver"; break }
  }
}
if (-not $pyCmd) { Write-Output "MISSING: Real Python 3.8+ (install via: winget install Python.Python.3.12)" }

if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
  ffmpeg -version | Select-Object -First 1
} else {
  Write-Output "MISSING: ffmpeg (install via: winget install Gyan.FFmpeg)"
}
```

### macOS / Linux (`bash` / `zsh`)
```bash
PY_CMD=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c "import sys; assert sys.version_info >= (3, 8)" 2>/dev/null; then
      PY_CMD="$cand"
      echo "Python OK ($cand): $("$cand" --version)"
      break
    fi
  fi
done
[ -z "$PY_CMD" ] && echo "MISSING: Python 3.8+ (macOS: brew install python | Debian/Ubuntu: sudo apt install -y python3)"

if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  ffmpeg -version | head -n 1
else
  echo "MISSING: ffmpeg/ffprobe (macOS: brew install ffmpeg | Debian/Ubuntu: sudo apt install -y ffmpeg)"
fi
```

- If **Python** is missing, stop and give the user the exact OS install command (remember `sqlite3` ships inside Python's standard library — no `pip install` needed).
- If only **`ffmpeg`** is missing, note clearly that DB indexing works right now, and show the exact OS install command for `ffmpeg` before processing video/audio files later.

## Step 2: Interactive User Interview

Use `ask_question` (or concise plain text for free-form vault name) to gather the user's preferences before generating files:

1. **Folder Layout (`sub_areas`):**
   - `(Recommended)` Standard Learning Vault (`courses`, `notes`, `inbox`, `_raw-notes`)
   - Extended Research Vault (`courses`, `books`, `podcasts`, `articles`, `notes`, `inbox`, `_raw-notes`)
   - Minimal Notes + Inbox (`notes`, `inbox`, `_raw-notes`)
2. **Note Rigor & Style:**
   - `(Recommended)` Full Archive Style (thematic sections, preserve stories/examples/quotes/jokes, `ادعا:`/`Claim:` markers, `؟`/`?` uncertainty markers, `[[#N. ...]]` clickable TOC, raw notes preserved)
   - Concise Practical Style (key concepts, formulas, checklists, action items)
3. **Output Language:**
   - `(Recommended)` Bilingual Persian (Persian prose + keep original English terms/titles)
   - Persian only
   - English
4. **Inbox / Raw Media Policy (`inbox/`):**
   - `(Recommended)` Keep originals until user reviews, then remind user they can delete heavy files
   - Keep everything untouched automatically
5. **Project Name / ID:** Ask in short follow-up or derive a clean ASCII snake_case `project_id` (e.g., `learning_vault` or `<topic>_vault`) and a human-readable vault title (e.g., «مخزن یادگیری شخصی»).

## Step 3: Scaffold the Workspace

Once answered:

1. Create all chosen subdirectories (ensuring `inbox` and `_raw-notes` exist).
2. Read [db_template.py](./scripts/db_template.py) and write `<workspace_root>/db.py` with `{{PROJECT_ID}}` replaced by the chosen `project_id`.
3. Choose the matching handoff template ([handoff-strict.md](./resources/handoff-strict.md) or [handoff-concise.md](./resources/handoff-concise.md)) and write `<workspace_root>/vault-handoff.md`, adjusting language notes if the user chose English.
4. Write `<workspace_root>/vault-config.json`:
   ```json
   {
     "project_id": "<project_id>",
     "vault_title": "<human title>",
     "python_cmd": "<detected python command>",
     "sub_areas": ["courses", "notes", "inbox", "_raw-notes"],
     "style": "strict",
     "language": "fa+en",
     "inbox_policy": "remind_cleanup"
   }
   ```
5. Read [GEMINI-template.md](./resources/GEMINI-template.md) and [AGENTS-template.md](./resources/AGENTS-template.md), substitute `{{VAULT_TITLE}}`, `{{PROJECT_ID}}`, `{{WORKSPACE_ROOT}}`, and `{{PYTHON_CMD}}`, and write `<workspace_root>/GEMINI.md` and `<workspace_root>/AGENTS.md`.
6. Optionally create/append `<workspace_root>/.gitignore` so heavy binaries and temp files (`_temp-*/`, `*.mp4`, `*.m4a`, `*.mkv`, `*.wav`, `vault.db*`) stay out of git if the user uses git.
7. Run `<python_cmd> db.py sync --project=<project_id>` and `<python_cmd> db.py stats --project=<project_id>` to verify the database builds cleanly with zero errors.

## Step 4: Hand Back

Summarize in the user's chosen language:
- Created folders and files (with clickable links)
- Exact database `sync` & `query` commands ready to use
- How to add new material (drop video, audio, or PDFs into `inbox/` and ask the agent to process them).
