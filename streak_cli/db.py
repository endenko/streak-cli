"""Storage layer: SQLite. Pure functions, no CLI concerns."""
import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_DEFAULT = Path.home() / ".streak_cli" / "streaks.db"

HABITS_SQL = """
CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
"""
ENTRIES_SQL = """
CREATE TABLE IF NOT EXISTS entries (
    habit_id INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    entry_date TEXT NOT NULL,
    note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (habit_id, entry_date)
)
"""

def get_connection(db_path=None):
    path = Path(db_path) if db_path else DB_DEFAULT
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(HABITS_SQL)
    conn.execute(ENTRIES_SQL)
    conn.commit()
    return conn

def get_habit(name, db_path=None):
    conn = get_connection(db_path)
    row = conn.execute("SELECT id, name FROM habits WHERE name = ?", (name,)).fetchone()
    conn.close()
    return {"id": row[0], "name": row[1]} if row else None

def list_habits(db_path=None):
    conn = get_connection(db_path)
    rows = conn.execute(
        "SELECT h.name, COUNT(e.entry_date) AS days FROM habits h LEFT JOIN entries e ON e.habit_id = h.id GROUP BY h.id ORDER BY h.name"
    ).fetchall()
    conn.close()
    return [{"name": r[0], "days": r[1] or 0} for r in rows]

def add_habit(name, db_path=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("Tên thói quen không được để trống")
    if len(name) > 60:
        raise ValueError("Tên quá dài (tối đa 60 ký tự)")
    conn = get_connection(db_path)
    try:
        cur = conn.execute("INSERT INTO habits (name) VALUES (?)", (name,))
        conn.commit()
        new_id = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        raise ValueError(f"Thói quen '{name}' đã tồn tại")
    conn.close()
    return {"id": new_id, "name": name}

def mark_done(habit_name, entry_date=None, note="", db_path=None):
    """Mark habit done on date (default today). Idempotent."""
    habit_name = (habit_name or "").strip()
    entry_date = entry_date or date.today().isoformat()
    try:
        date.fromisoformat(entry_date)
    except ValueError:
        raise ValueError(f"Ngày không hợp lệ: {entry_date} (dùng YYYY-MM-DD)")
    conn = get_connection(db_path)
    row = conn.execute("SELECT id FROM habits WHERE name = ?", (habit_name,)).fetchone()
    if not row:
        conn.close()
        raise ValueError(f"Thói quen '{habit_name}' chưa tồn tại — hãy thêm trước: streak-cli add <tên>")
    conn.execute(
        "INSERT INTO entries (habit_id, entry_date, note) VALUES (?, ?, ?) ON CONFLICT(habit_id, entry_date) DO UPDATE SET note = excluded.note",
        (row[0], entry_date, note or ""),
    )
    conn.commit()
    conn.close()
    return entry_date

def unmark_done(habit_name, entry_date=None, db_path=None):
    entry_date = entry_date or date.today().isoformat()
    conn = get_connection(db_path)
    row = conn.execute("SELECT id FROM habits WHERE name = ?", (habit_name,)).fetchone()
    if not row:
        conn.close()
        return False
    cur = conn.execute(
        "DELETE FROM entries WHERE habit_id = ? AND entry_date = ?",
        (row[0], entry_date),
    )
    conn.commit()
    affected = cur.rowcount
    conn.close()
    return affected > 0

def list_done(habit_name, limit=30, db_path=None):
    conn = get_connection(db_path)
    row = conn.execute("SELECT id FROM habits WHERE name = ?", (habit_name,)).fetchone()
    if not row:
        conn.close()
        return []
    rows = conn.execute(
        "SELECT entry_date, note FROM entries WHERE habit_id = ? ORDER BY entry_date DESC LIMIT ?",
        (row[0], limit),
    ).fetchall()
    conn.close()
    return [{"date": r[0], "note": r[1] or ""} for r in rows]

def _done_set(habit_name, db_path=None):
    conn = get_connection(db_path)
    row = conn.execute("SELECT id FROM habits WHERE name = ?", (habit_name,)).fetchone()
    if not row:
        conn.close()
        return None
    rows = conn.execute(
        "SELECT entry_date FROM entries WHERE habit_id = ? ORDER BY entry_date",
        (row[0],),
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]

def streak(habit_name, db_path=None):
    dates = _done_set(habit_name, db_path)
    if dates is None:
        return None
    unique = sorted(set(dates))
    if not unique:
        return {"current": 0, "best": 0, "total": 0}
    days = [date.fromisoformat(d) for d in unique]
    # current streak: walk back from today
    cur = 0
    today = date.today()
    # allow today or yesterday as the anchor (not done today doesn't kill streak yet)
    if days[-1] < today:
        anchor = days[-1]
    else:
        anchor = today
    current = 0
    cursor = anchor
    day_set = set(days)
    while cursor in day_set:
        current += 1
        cursor -= timedelta(days=1)
    # best streak
    best = 0
    span = 1
    last = days[0]
    for d in days[1:]:
        if d == last + timedelta(days=1):
            span += 1
            last = d
        else:
            best = max(best, span)
            span = 1
            last = d
    best = max(best, span)
    return {"current": current, "best": best, "total": len(unique)}

def month_heatmap(habit_name, year_month, db_path=None):
    """Return grid: list of rows, each row is 7 days (Mon..Sun) for the given YYYY-MM."""
    dates = _done_set(habit_name, db_path)
    done = set(dates or [])
    y, m = map(int, year_month.split("-"))
    first = date(y, m, 1)
    # days in month
    if m == 12:
        last = date(y + 1, 1, 1) - timedelta(days=1)
    else:
        last = date(y, m + 1, 1) - timedelta(days=1)
    # Monday-first grid
    offset = first.weekday()  # Mon=0
    grid = []
    d = first - timedelta(days=offset)
    while d <= last:
        week = []
        for _ in range(7):
            dd = d if d >= first and d <= last else None
            week.append({
                "date": d.isoformat() if dd else None,
                "month": d.month == m,
                "done": (d.isoformat() in done) if dd else False,
                "is_today": (d == date.today()),
            })
            d += timedelta(days=1)
        grid.append(week)
    done_count = sum(1 for d in done if d.startswith(year_month))
    return {
        "year_month": year_month,
        "grid": grid,
        "done": done_count,
        "total_days": (last - first).days + 1,
        "habit": habit_name,
    }

def export_csv(filename, habits=None, db_path=None):
    import csv
    habits = habits or [h["name"] for h in list_habits(db_path)]
    rows = []
    for h in habits:
        for d in list_done(h, limit=9999, db_path=db_path):
            rows.append((h, d["date"], d["note"]))
    rows.sort(key=lambda r: r[1])
    with Path(filename).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["habit", "date", "note"])
        w.writerows(rows)
    return len(rows)

def export_json(filename, habits=None, db_path=None):
    habits = habits or [h["name"] for h in list_habits(db_path)]
    data = {h: [d["date"] for d in list_done(h, limit=9999, db_path=db_path)] for h in habits}
    Path(filename).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return sum(len(v) for v in data.values())

def seed_demo(db_path=None):
    """Add demo habits and 40 days of entries."""
    added = 0
    habits = ["Học từ mới", "Uống nước", "Chơi cờ"]
    for name in habits:
        try:
            add_habit(name, db_path=db_path)
            added += 1
        except ValueError:
            pass
    import random
    today = date.today()
    rng = random.Random(42)
    for name in habits:
        for i in range(40):
            if rng.random() < 0.72:
                d = (today - timedelta(days=i)).isoformat()
                mark_done(name, d, db_path=db_path)
    return added

def ymd_today():
    return date.today().isoformat()
