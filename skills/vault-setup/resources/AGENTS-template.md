# AGENTS — {{VAULT_TITLE}}

<!-- DB-ISOLATION-RULE -->
## Project Isolation & Database Rules (`{{PROJECT_ID}}`)
- **Active Project:** {{VAULT_TITLE}} (`project_id = {{PROJECT_ID}}`)
- **Access Boundary:** Limit file access in this session to `{{WORKSPACE_ROOT}}` and query only `--project={{PROJECT_ID}}`. Do not read or modify unrelated projects outside this folder.
- **Conventions:** Read `vault-config.json` and `vault-handoff.md` before drafting or updating notes.
- **Search DB:** `{{PYTHON_CMD}} db.py query --project={{PROJECT_ID}} "<query>"`
- **List / Sync DB (mandatory after any `.md` create/edit):**
  `{{PYTHON_CMD}} db.py list --project={{PROJECT_ID}}` | `{{PYTHON_CMD}} db.py sync --project={{PROJECT_ID}}`
<!-- /DB-ISOLATION-RULE -->
