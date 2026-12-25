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

    def test_concurrent_child_row_blocks_parent_delete(self):
        with db.connect() as conn:
            conn.execute("INSERT INTO education (education_id, employee_id) VALUES ('E','A')")
        with self.assertRaises(RuntimeError):
            db.save_diff("employee", self.old, {"deleted_rows": [0]})
        self.assertEqual(len(db.fetch_all("education")), 1)
        self.assertEqual(len(db.fetch_all("employee")), 1)

    def test_checkpoint_without_a_data_change_is_safe(self):
        with db.connect() as conn:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.save(edited_rows={0: {"name": "ok"}})
        self.assertEqual(db.fetch_all("employee").iloc[0]["name"], "ok")

    def test_matrix_rejects_stale_original_without_explicit_version(self):
        with db.connect() as conn:
            conn.execute("INSERT INTO cert_master(cert_code, cert_name, l1_category) VALUES ('C','Demo','X')")
            conn.execute("INSERT INTO employee_cert(employee_id,cert_code) VALUES ('A','C')")
            conn.execute("INSERT INTO work_code_master(work_code,l1,l2,l3,task_type) VALUES ('W','a','b','c','산정')")
        matrix = db.fetch_mapping_matrix(["X"])
        edit = matrix.copy()
        edit.at[0, "C"] = 3
        db.save_mapping_matrix_diff(matrix, edit, row_axis="work_code")
        with self.assertRaises(RuntimeError):
            db.save_mapping_matrix_diff(matrix, edit, row_axis="work_code")
        self.assertEqual(db.fetch_mapping_matrix(["X"]).at[0, "C"], 3)

    def test_reload_rolls_back_and_keeps_backup_when_csv_missing(self):
        with patch.object(db, "CSV_DIR", self.root / "missing"):
            with self.assertRaises(FileNotFoundError):
                db.seed_from_csv()
        self.assertEqual(len(list((self.root / ".backup").glob("*.db"))), 1)
        self.assertEqual(len(db.fetch_all("employee")), 1)

    def test_existing_schema_migration_keeps_original_copy(self):
        with db.connect() as conn:
            conn.execute("ALTER TABLE education DROP COLUMN keco_major")
        db.init_db()
        with sqlite3.connect(next((self.root / ".backup").glob("*.db"))) as backup:
            cols = {row[1] for row in backup.execute("PRAGMA table_info(education)")}
        self.assertNotIn("keco_major", cols)
        self.assertIn("keco_major", db.fetch_all("education"))
