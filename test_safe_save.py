import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import db


class SaveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        override = patch.multiple(db, DATA_DIR=self.root, DB_PATH=self.root / "app.db")
        override.start()
        self.addCleanup(override.stop)
        db.init_db()
        with db.connect() as conn:
            conn.execute("INSERT INTO employee VALUES ('A', 'old', 'test', 'test')")
        self.old = db.fetch_all("employee")

    def save(self, **changes):
        db.save_diff("employee", self.old, changes, expected=self.old.attrs["revision"])

    def test_backup_and_conflict(self):
        self.save(edited_rows={0: {"name": "new"}})
        with sqlite3.connect(next((self.root / ".backup").glob("*.db"))) as copy:
            self.assertEqual(copy.execute("SELECT name FROM employee").fetchone()[0], "old")
        with self.assertRaises(RuntimeError):
            self.save(deleted_rows=[0])
        self.assertEqual(db.fetch_all("employee").iloc[0]["name"], "new")

    def test_rollback(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.save(deleted_rows=[0], added_rows=[{"name": None}])
        self.assertEqual(len(db.fetch_all("employee")), 1)

    def test_failed_backup(self):
        (self.root / ".backup").touch()
        with self.assertRaises(OSError):
            self.save(deleted_rows=[0])
        self.assertEqual(len(db.fetch_all("employee")), 1)
