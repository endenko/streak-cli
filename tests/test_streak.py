import os
import random
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from streak_cli import db

def tmp_db():
    f = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    f.close()
    return f.name

class StreakBase(unittest.TestCase):
    def setUp(self):
        self.path = tmp_db()
        self.addCleanup(os.unlink, self.path)

    def add(self, habit, *days):
        db.add_habit(habit, self.path)
        for d in days:
            db.mark_done(habit, d, db_path=self.path)


class TestHabits(StreakBase):
    def test_add_and_list(self):
        db.add_habit("Học từ mới", self.path)
        db.add_habit("Uống nước", self.path)
        rows = db.list_habits(self.path)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["name"], "Học từ mới")

    def test_add_duplicate_rejected(self):
        db.add_habit("Học từ mới", self.path)
        with self.assertRaises(ValueError):
            db.add_habit("Học từ mới", self.path)

    def test_add_empty_name_rejected(self):
        with self.assertRaises(ValueError):
            db.add_habit("   ", self.path)

    def test_add_too_long_rejected(self):
        with self.assertRaises(ValueError):
            db.add_habit("x" * 61, self.path)


class TestMark(StreakBase):
    def test_mark_creates_entries(self):
        db.add_habit("Học từ mới", self.path)
        db.mark_done("Học từ mới", "2026-12-15", db_path=self.path)
        rows = db.list_done("Học từ mới", db_path=self.path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["date"], "2026-12-15")

    def test_mark_idempotent(self):
        db.add_habit("Học từ mới", self.path)
        db.mark_done("Học từ mới", "2026-12-15", db_path=self.path)
        db.mark_done("Học từ mới", "2026-12-15", note="note", db_path=self.path)
        rows = db.list_done("Học từ mới", db_path=self.path)
        self.assertEqual(len(rows), 1)

    def test_mark_unknown_habit_rejected(self):
        with self.assertRaises(ValueError):
            db.mark_done("Không tồn tại", "2026-12-15", db_path=self.path)

    def test_mark_bad_date_rejected(self):
        db.add_habit("Học từ mới", self.path)
        with self.assertRaises(ValueError):
            db.mark_done("Học từ mới", "15/12/2026", db_path=self.path)

    def test_unmark(self):
        db.add_habit("Học từ mới", self.path)
        db.mark_done("Học từ mới", "2026-12-15", db_path=self.path)
        self.assertTrue(db.unmark_done("Học từ mới", "2026-12-15", self.path))
        self.assertFalse(db.unmark_done("Học từ mới", "2026-12-15", self.path))

    def test_unmark_unknown_habit_returns_false(self):
        self.assertFalse(db.unmark_done("Không có", "2026-12-15", self.path))


class TestStreak(StreakBase):
    def test_empty(self):
        db.add_habit("Học từ mới", self.path)
        s = db.streak("Học từ mới", self.path)
        self.assertEqual(s, {"current": 0, "best": 0, "total": 0})

    def test_consecutive(self):
        today = date.today()
        self.add("Học từ mới", (today - timedelta(days=2)).isoformat(), (today - timedelta(days=1)).isoformat(), today.isoformat())
        s = db.streak("Học từ mới", self.path)
        self.assertEqual(s["current"], 3)
        self.assertEqual(s["best"], 3)
        self.assertEqual(s["total"], 3)

    def test_gap_resets_current(self):
        today = date.today()
        self.add("Học từ mới", (today - timedelta(days=6)).isoformat(), (today - timedelta(days=5)).isoformat(), (today - timedelta(days=1)).isoformat())
        s = db.streak("Học từ mới", self.path)
        self.assertEqual(s["best"], 2)
        self.assertEqual(s["current"], 1)  # gap yesterday -> only yesterday counts

    def test_streak_not_broken_by_missing_today(self):
        yesterday = date.today() - timedelta(days=1)
        two_days_ago = date.today() - timedelta(days=2)
        self.add("Học từ mới", yesterday.isoformat(), two_days_ago.isoformat())
        s = db.streak("Học từ mới", self.path)
        self.assertEqual(s["current"], 2)


class TestHeatmap(StreakBase):
    def test_basic_month(self):
        today = date.today()
        self.add("Học từ mới", today.isoformat())
        heat = db.month_heatmap("Học từ mới", today.strftime("%Y-%m"), self.path)
        self.assertEqual(heat["done"], 1)
        self.assertTrue(any(day["done"] and day["is_today"] for week in heat["grid"] for day in week))

    def test_done_count_only_this_month(self):
        today = date.today()
        prev = (today.replace(day=1) - timedelta(days=1)).isoformat()
        self.add("Học từ mới", prev, today.isoformat())
        heat = db.month_heatmap("Học từ mới", today.strftime("%Y-%m"), self.path)
        self.assertEqual(heat["done"], 1)


class TestExport(StreakBase):
    def test_export_csv_and_json(self):
        self.add("Học từ mới", "2026-12-01", "2026-12-02")
        tmp = tmp_db()
        self.addCleanup(os.unlink, tmp)
        n = db.export_csv(tmp, db_path=self.path)
        self.assertEqual(n, 2)
        tmp2 = tmp_db()
        self.addCleanup(os.unlink, tmp2)
        n = db.export_json(tmp2, db_path=self.path)
        self.assertEqual(n, 2)


if __name__ == "__main__":
    unittest.main()
