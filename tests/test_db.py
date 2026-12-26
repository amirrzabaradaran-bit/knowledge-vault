#!/usr/bin/env python3
"""Automated tests for skills/vault-setup/scripts/db_template.py.

Run from the repository root:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = REPO_ROOT / "skills" / "vault-setup" / "scripts" / "db_template.py"


class TestDbTemplate(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.vault_root = Path(self.tmp.name)
        self.project_id = "test_vault"

        # Copy template with placeholder substituted, mirroring vault-setup behavior.
        db_src = TEMPLATE_PATH.read_text(encoding="utf-8").replace(
            "{{PROJECT_ID}}", self.project_id
        )
        self.db_script = self.vault_root / "db.py"
        self.db_script.write_text(db_src, encoding="utf-8")

        (self.vault_root / "vault-config.json").write_text(
            json.dumps({"project_id": self.project_id}, ensure_ascii=False),
            encoding="utf-8",
        )

        # Create sample folders & files.
        courses = self.vault_root / "courses"
        notes = self.vault_root / "notes"
        ignored = self.vault_root / "_temp-audio"
        courses.mkdir()
        notes.mkdir()
        ignored.mkdir()

        # Ignored root files and temp directories must not be indexed.
        (self.vault_root / "README.md").write_text("# Root readme\nignored", encoding="utf-8")
        (ignored / "scratch.md").write_text("# Scratch\nignored", encoding="utf-8")

        # Persian + Arabic variants + ZWNJ + Persian digits + English term.
        (courses / "01-timeboxing.md").write_text(
            "# برنامه‌ریزی روزانه\n"
            "روش Timeboxing و باكس‌بندی برای ساعت ۱۰ صبح عالی است.\n"
            "استفاده از تکنیک پومودورو در دورهای ۲۵ دقیقه‌ای.\n",
            encoding="utf-8",
        )
        (notes / "02-habits.md").write_text(
            "# عادت‌سازی پایدار\n"
            "سیستم ثبت و بازبینی شبانه و ایجاد روتین ساده.\n"
            "Atomic Habits helps build steady daily routines.\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_cli(self, *args: str) -> object:
        proc = subprocess.run(
            [sys.executable, str(self.db_script), *args],
            cwd=str(self.vault_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        return json.loads(proc.stdout)

    def test_sync_query_list_stats(self) -> None:
        # 1. Sync
        sync_out = self.run_cli("sync", f"--project={self.project_id}")
        self.assertEqual(sync_out["project_id"], self.project_id)
        self.assertEqual(sync_out["scanned"], 2)
        self.assertEqual(sync_out["inserted"], 2)
        self.assertEqual(sync_out["updated"], 0)
        self.assertEqual(sync_out["removed"], 0)
        self.assertEqual(sync_out["errors"], 0)

        # Second sync should be a no-op
        sync_again = self.run_cli("sync", f"--project={self.project_id}")
        self.assertEqual(sync_again["inserted"], 0)
        self.assertEqual(sync_again["updated"], 0)

        # 2. Persian query (normalizes ZWNJ, Arabic kaf/yeh, Persian digits)
        res_fa = self.run_cli("query", "باکس بندی 10", f"--project={self.project_id}")
        self.assertEqual(len(res_fa), 1)
        self.assertEqual(res_fa[0]["rel_path"], "courses/01-timeboxing.md")

        # 3. English query (case-insensitive)
        res_en = self.run_cli("query", "atomic habits", f"--project={self.project_id}")
        self.assertEqual(len(res_en), 1)
        self.assertEqual(res_en[0]["rel_path"], "notes/02-habits.md")

        # 4. List (all and filtered by sub-area)
        listed_all = self.run_cli("list", f"--project={self.project_id}")
        self.assertEqual(len(listed_all), 2)
        listed_courses = self.run_cli(
            "list", f"--project={self.project_id}", "--sub-area=courses"
        )
        self.assertEqual(len(listed_courses), 1)
        self.assertEqual(listed_courses[0]["sub_area"], "courses")

        # 5. Stats
        stats = self.run_cli("stats", f"--project={self.project_id}")
        self.assertEqual(stats["total_docs"], 2)
        self.assertEqual(len(stats["sub_areas"]), 2)
        self.assertGreater(stats["total_words"], 0)

        # 6. Project isolation: querying another project_id returns empty
        other = self.run_cli("query", "timeboxing", "--project=other_project")
        self.assertEqual(other, [])


if __name__ == "__main__":
    unittest.main()
