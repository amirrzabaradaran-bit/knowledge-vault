#!/usr/bin/env python3
"""Lightweight cross-platform SQLite FTS5 indexer & search CLI for a Knowledge Vault.

Zero third-party dependencies (uses Python 3.8+ standard library sqlite3).
Supports Persian/Arabic/English text normalization for reliable full-text search.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Default project ID configured during vault setup; overridden by vault-config.json if present.
DEFAULT_PROJECT_ID = "{{PROJECT_ID}}"
SUPPORTED_EXTENSIONS = {".md", ".txt"}
IGNORED_DIRS = {
    ".agents",
    ".agent",
    "_agents",
    "_agent",
    ".git",
    ".obsidian",
    ".vscode",
    "__pycache__",
    "node_modules",
    "_plugin-export",
}
IGNORED_DIR_PREFIXES = ("_temp",)
IGNORED_ROOT_FILES = {"GEMINI.md", "AGENTS.md", "README.md", "vault-handoff.md"}

PERSIAN_DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
ARABIC_CHAR_MAP = str.maketrans({
    "\u0643": "\u06a9",  # Arabic Kaf -> Persian Kaf
    "\u064a": "\u06cc",  # Arabic Yeh -> Persian Yeh
    "\u0649": "\u06cc",  # Alef Maksura -> Persian Yeh
    "\u0629": "\u0647",  # Teh Marbuta -> Heh
    "\u0623": "\u0627",  # Alef with Hamza above -> Alef
    "\u0625": "\u0627",  # Alef with Hamza below -> Alef
    "\u0622": "\u0627",  # Alef Madda -> Alef
    "\u0624": "\u0648",  # Waw with Hamza -> Waw
    "\u0626": "\u06cc",  # Yeh with Hamza -> Persian Yeh
})
DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")


def ensure_utf8_stdio() -> None:
    """Force UTF-8 stdout/stderr on Windows consoles."""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def normalize_text(text: str) -> str:
    """Normalize Persian/Arabic variants, digits, ZWNJ, and diacritics for indexing & queries."""
    if not text:
        return ""
    cleaned = DIACRITICS_RE.sub("", text)
    cleaned = cleaned.translate(ARABIC_CHAR_MAP).translate(PERSIAN_DIGIT_MAP)
    cleaned = cleaned.replace("\u200c", " ")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def load_config(vault_root: Path) -> dict[str, Any]:
    """Load vault-config.json if available, else return safe defaults."""
    cfg_path = vault_root / "vault-config.json"
    if cfg_path.is_file():
        try:
            return json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"project_id": DEFAULT_PROJECT_ID}


def get_connection(db_path: Path) -> sqlite3.Connection:
    """Open SQLite connection and ensure schema exists."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            sub_area TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'doc',
            rel_path TEXT NOT NULL,
            abs_path TEXT NOT NULL,
            title TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            content_hash TEXT NOT NULL,
            mtime REAL NOT NULL,
            raw_text TEXT NOT NULL,
            norm_text TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(project_id, rel_path)
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
            title,
            norm_text,
            content='documents',
            content_rowid='id',
            tokenize='unicode61 remove_diacritics 2'
        );

        CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
            INSERT INTO documents_fts(rowid, title, norm_text)
            VALUES (new.id, new.title, new.norm_text);
        END;

        CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
            INSERT INTO documents_fts(documents_fts, rowid, title, norm_text)
            VALUES ('delete', old.id, old.title, old.norm_text);
        END;

        CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
            INSERT INTO documents_fts(documents_fts, rowid, title, norm_text)
            VALUES ('delete', old.id, old.title, old.norm_text);
            INSERT INTO documents_fts(rowid, title, norm_text)
            VALUES (new.id, new.title, new.norm_text);
        END;
        """
    )
    return conn


def extract_title(path: Path, text: str) -> str:
    """Extract first Markdown H1 or topic line, falling back to file stem."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
        if stripped.startswith("موضوع:"):
            return stripped.split(":", 1)[1].strip()
    return path.stem


def infer_sub_area(rel_path: Path) -> str:
    """Return top-level directory as sub_area, or 'root' for top-level files."""
    parts = rel_path.parts
    return parts[0] if len(parts) > 1 else "root"


def should_skip_dir(dirname: str) -> bool:
    """Skip internal, git, temp, and plugin directories."""
    if dirname in IGNORED_DIRS or dirname.startswith("."):
        return True
    return any(dirname.startswith(prefix) for prefix in IGNORED_DIR_PREFIXES)


def iter_vault_files(vault_root: Path) -> list[Path]:
    """Walk vault_root collecting supported Markdown/text files."""
    found: list[Path] = []
    for root, dirs, files in os.walk(vault_root):
        dirs[:] = sorted(d for d in dirs if not should_skip_dir(d))
        root_path = Path(root)
        is_root = root_path == vault_root
        for fname in sorted(files):
            if is_root and fname in IGNORED_ROOT_FILES:
                continue
            fpath = root_path / fname
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS:
                found.append(fpath)
    return found


def build_snippet(raw_text: str, terms: list[str], window: int = 160) -> str:
    """Return a readable excerpt around the first matching normalized term."""
    norm_raw = normalize_text(raw_text)
    if not norm_raw:
        return ""
    pos = -1
    for term in terms:
        if not term:
            continue
        idx = norm_raw.lower().find(term.lower())
        if idx != -1:
            pos = idx
            break
    if pos == -1:
        snippet = norm_raw[:window]
        return snippet + ("..." if len(norm_raw) > window else "")
    start = max(0, pos - window // 2)
    end = min(len(norm_raw), pos + window // 2)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(norm_raw) else ""
    return f"{prefix}{norm_raw[start:end].strip()}{suffix}"


def cmd_sync(vault_root: Path, project_id: str) -> dict[str, Any]:
    """Synchronize filesystem markdown/text notes into SQLite FTS5."""
    db_path = vault_root / "vault.db"
    conn = get_connection(db_path)
    files = iter_vault_files(vault_root)

    existing_rows = conn.execute(
        "SELECT id, rel_path, content_hash, mtime FROM documents WHERE project_id = ?",
        (project_id,),
    ).fetchall()
    existing_by_rel = {row["rel_path"]: row for row in existing_rows}

    seen_rels: set[str] = set()
    hash_counts: dict[str, int] = {}
    scanned = 0
    inserted = 0
    updated = 0
    removed = 0
    errors = 0

    now_iso = datetime.now(timezone.utc).isoformat()

    for fpath in files:
        scanned += 1
        rel_str = fpath.relative_to(vault_root).as_posix()
        seen_rels.add(rel_str)
        try:
            raw_text = fpath.read_text(encoding="utf-8", errors="replace")
            mtime = fpath.stat().st_mtime
            content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
            hash_counts[content_hash] = hash_counts.get(content_hash, 0) + 1

            prev = existing_by_rel.get(rel_str)
            if prev is not None and prev["content_hash"] == content_hash and abs(prev["mtime"] - mtime) < 1e-6:
                continue

            title = normalize_text(extract_title(fpath, raw_text))
            norm_text = normalize_text(raw_text)
            word_count = len(raw_text.split())
            sub_area = infer_sub_area(fpath.relative_to(vault_root))

            if prev is None:
                conn.execute(
                    """
                    INSERT INTO documents (
                        project_id, sub_area, source_type, rel_path, abs_path,
                        title, word_count, content_hash, mtime, raw_text, norm_text, updated_at
                    ) VALUES (?, ?, 'doc', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        project_id,
                        sub_area,
                        rel_str,
                        str(fpath.resolve()),
                        title,
                        word_count,
                        content_hash,
                        mtime,
                        raw_text,
                        norm_text,
                        now_iso,
                    ),
                )
                inserted += 1
            else:
                conn.execute(
                    """
                    UPDATE documents SET
                        sub_area = ?, abs_path = ?, title = ?, word_count = ?,
                        content_hash = ?, mtime = ?, raw_text = ?, norm_text = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        sub_area,
                        str(fpath.resolve()),
                        title,
                        word_count,
                        content_hash,
                        mtime,
                        raw_text,
                        norm_text,
                        now_iso,
                        prev["id"],
                    ),
                )
                updated += 1
        except Exception:
            errors += 1

    for rel_str, prev in existing_by_rel.items():
        if rel_str not in seen_rels:
            conn.execute("DELETE FROM documents WHERE id = ?", (prev["id"],))
            removed += 1

    conn.commit()
    conn.close()

    duplicates = sum(1 for count in hash_counts.values() if count > 1)
    return {
        "project_id": project_id,
        "db_path": str(db_path),
        "scanned": scanned,
        "inserted": inserted,
        "updated": updated,
        "removed": removed,
        "duplicates": duplicates,
        "errors": errors,
    }


def make_fts_query(raw_query: str) -> tuple[str, list[str]]:
    """Convert free-text query into safe FTS5 match expression + term list."""
    norm = normalize_text(raw_query)
    tokens = [re.sub(r'["*:\(\)]', "", tok) for tok in norm.split()]
    tokens = [tok for tok in tokens if tok]
    if not tokens:
        return "", []
    # Quote every token safely to avoid FTS5 syntax errors on hyphens or punctuation.
    fts_expr = " AND ".join(f'"{tok}"*' for tok in tokens)
    return fts_expr, tokens


def cmd_query(vault_root: Path, project_id: str, query_text: str, limit: int) -> list[dict[str, Any]]:
    """Run normalized full-text search filtered strictly by project_id."""
    db_path = vault_root / "vault.db"
    if not db_path.is_file():
        cmd_sync(vault_root, project_id)
    conn = get_connection(db_path)

    fts_expr, terms = make_fts_query(query_text)
    if not fts_expr:
        conn.close()
        return []

    rows = conn.execute(
        """
        SELECT d.id, d.project_id, d.sub_area, d.source_type, d.rel_path, d.abs_path,
               d.title, d.word_count, d.raw_text, bm25(documents_fts) AS rank
        FROM documents_fts
        JOIN documents d ON d.id = documents_fts.rowid
        WHERE documents_fts MATCH ? AND d.project_id = ?
        ORDER BY rank
        LIMIT ?
        """,
        (fts_expr, project_id, limit),
    ).fetchall()
    conn.close()

    results = []
    for r in rows:
        results.append(
            {
                "id": r["id"],
                "project_id": r["project_id"],
                "sub_area": r["sub_area"],
                "source_type": r["source_type"],
                "rel_path": r["rel_path"],
                "abs_path": r["abs_path"],
                "title": r["title"],
                "word_count": r["word_count"],
                "match_snippet": build_snippet(r["raw_text"], terms),
            }
        )
    return results


def cmd_list(vault_root: Path, project_id: str, sub_area: str | None) -> list[dict[str, Any]]:
    """List indexed documents filtered by project_id and optional sub_area."""
    db_path = vault_root / "vault.db"
    if not db_path.is_file():
        cmd_sync(vault_root, project_id)
    conn = get_connection(db_path)
    if sub_area:
        rows = conn.execute(
            """
            SELECT id, project_id, sub_area, rel_path, abs_path, title, word_count, updated_at
            FROM documents WHERE project_id = ? AND sub_area = ?
            ORDER BY rel_path
            """,
            (project_id, sub_area),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT id, project_id, sub_area, rel_path, abs_path, title, word_count, updated_at
            FROM documents WHERE project_id = ?
            ORDER BY rel_path
            """,
            (project_id,),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def cmd_stats(vault_root: Path, project_id: str) -> dict[str, Any]:
    """Return summary counts per sub_area."""
    db_path = vault_root / "vault.db"
    if not db_path.is_file():
        cmd_sync(vault_root, project_id)
    conn = get_connection(db_path)
    rows = conn.execute(
        """
        SELECT sub_area, COUNT(*) AS doc_count, COALESCE(SUM(word_count), 0) AS total_words
        FROM documents WHERE project_id = ?
        GROUP BY sub_area ORDER BY sub_area
        """,
        (project_id,),
    ).fetchall()
    conn.close()
    return {
        "project_id": project_id,
        "sub_areas": [dict(r) for r in rows],
        "total_docs": sum(r["doc_count"] for r in rows),
        "total_words": sum(r["total_words"] for r in rows),
    }


def main() -> int:
    ensure_utf8_stdio()
    vault_root = Path(__file__).resolve().parent
    config = load_config(vault_root)
    default_project = config.get("project_id") or DEFAULT_PROJECT_ID

    parser = argparse.ArgumentParser(description="Knowledge Vault SQLite FTS5 CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_sync = subparsers.add_parser("sync", help="Scan workspace markdown/text files and update index")
    p_sync.add_argument("--project", default=default_project)

    p_query = subparsers.add_parser("query", help="Search indexed notes")
    p_query.add_argument("term", help="Search phrase")
    p_query.add_argument("--project", default=default_project)
    p_query.add_argument("--limit", type=int, default=10)

    p_list = subparsers.add_parser("list", help="List indexed documents")
    p_list.add_argument("--project", default=default_project)
    p_list.add_argument("--sub-area", default=None)

    p_stats = subparsers.add_parser("stats", help="Show document counts by sub-area")
    p_stats.add_argument("--project", default=default_project)

    args = parser.parse_args()
    project_id = args.project

    if args.command == "sync":
        out = cmd_sync(vault_root, project_id)
    elif args.command == "query":
        out = cmd_query(vault_root, project_id, args.term, args.limit)
    elif args.command == "list":
        out = cmd_list(vault_root, project_id, args.sub_area)
    elif args.command == "stats":
        out = cmd_stats(vault_root, project_id)
    else:
        return 1

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
