"""CLI entry point: python -m streak_cli (or python streak.py)"""
import argparse
import sys
from datetime import date

from . import __version__
from .db import (
    list_habits, add_habit, mark_done, unmark_done, list_done,
    streak, month_heatmap, export_csv, export_json, seed_demo,
)

def cmd_add(args):
    try:
        h = add_habit(args.name, db_path=args.db)
        print(f"✅ Thêm thói quen '{h['name']}' (#{h['id']})")
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(2)

def cmd_done(args):
    try:
        mark_done(args.name, args.date, args.note or "", db_path=args.db)
        print(f"✅ Đã ghi '{args.name}' cho {args.date or date.today().isoformat()}")
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(2)

def cmd_unmark(args):
    if unmark_done(args.name, args.date, args.db):
        print(f"✅ Đã bỏ ghi '{args.name}' ({args.date or date.today().isoformat()})")
    else:
        print("⚠️ Không có ghi nào để bỏ ghi")

def cmd_list(args):
    rows = list_done(args.name, args.limit, args.db)
    if not rows:
        print("Chưa có dữ liệu cho thói quen này.")
        return
    print(f"\n{'Ngày':<14} {'Ghi chú'}")
    print("-" * 60)
    for r in rows:
        print(f"{r['date']:<14} {r['note']}")

def cmd_habits(args):
    rows = list_habits(args.db)
    if not rows:
        print("Chưa có thói quen nào. Thêm trước: streak-cli add <tên>")
        return
    print(f"\n{'Thói quen':<30} {'Số ngày':>8}")
    print("-" * 40)
    for r in rows:
        print(f"{r['name']:<30} {r['days']:>8}")

def cmd_streak(args):
    s = streak(args.name, args.db)
    if s is None:
        print(f"❌ Thói quen '{args.name}' chưa tồn tại", file=sys.stderr)
        sys.exit(2)
    print(f"\n🔥 Streak của '{args.name}'")
    print(f"  Hiện tại: {s['current']} ngày")
    print(f"  Kỷ lục  : {s['best']} ngày")
    print(f"  Tổng    : {s['total']} ngày")

def _cell(done, is_today, month):
    if not month:
        return "·"
    if done:
        return "🟩"
    if is_today:
        return "🟥"  # today but not marked yet — highlight
    return "▫️"

def cmd_report(args):
    rows = [args.name] if args.name else [h["name"] for h in list_habits(args.db)]
    if not rows:
        print("Chưa có thói quen nào. Thêm trước: streak-cli add <tên>")
        return
    month = args.month or date.today().strftime("%Y-%m")
    for name in rows:
        heat = month_heatmap(name, month, args.db)
        print(f"\n🗓  {name} — {month} ({heat['done']}/{heat['total_days']} ngày)")
        print("    " + "M  T  W  T  F  S  S")
        for week in heat["grid"]:
            line = "    "
            for day in week:
                line += _cell(day["done"], day["is_today"], day["month"]) + " "
            print(line)
        days_done = heat["done"]
        pct = days_done / heat["total_days"] * 100 if heat["total_days"] else 0
        print(f"    → {days_done} ngày hoàn thành ({pct:.0f}%)")

def cmd_export(args):
    if args.format == "csv":
        n = export_csv(args.output or "streaks.csv", args.habit, args.db)
    else:
        n = export_json(args.output or "streaks.json", args.habit, args.db)
    print(f"✅ Đã xuất {n} dòng ra {args.output or ('streaks.' + args.format)}")

def cmd_seed(args):
    n = seed_demo(args.db)
    print(f"✅ Đã nạp {n} thói quen mẫu + 40 ngày ghi")

def build_parser():
    p = argparse.ArgumentParser(
        prog="streak_cli",
        description="📅 StreakCLI — quản lý thói quen + streak (calendar heatmap)",
    )
    p.add_argument("--version", action="version", version=f"StreakCLI v{__version__}")
    p.add_argument("--db", metavar="PATH", default=None, help="đường dẫn file SQLite")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("add", help="thêm 1 thói quen")
    sp.add_argument("name", help="tên thói quen")
    sp.set_defaults(func=cmd_add)

    sp = sub.add_parser("done", help="ghi 1 thói quen hôm nay/ngày")
    sp.add_argument("name", help="tên thói quen")
    sp.add_argument("--date", default=None, metavar="YYYY-MM-DD", help="mặc định hôm nay")
    sp.add_argument("--note", "-n", default="", help="ghi chú")
    sp.set_defaults(func=cmd_done)

    sp = sub.add_parser("unmark", help="bỏ ghi 1 thói quen")
    sp.add_argument("name", help="tên thói quen")
    sp.add_argument("--date", default=None, metavar="YYYY-MM-DD", help="mặc định hôm nay")
    sp.set_defaults(func=cmd_unmark)

    sp = sub.add_parser("list", help="xem các ngày đã ghi")
    sp.add_argument("name", help="tên thói quen")
    sp.add_argument("--limit", "-n", type=int, default=30)
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("habits", help="danh sách thói quen")
    sp.set_defaults(func=cmd_habits)

    sp = sub.add_parser("streak", help="xem streak hiện tại + kỷ lục")
    sp.add_argument("name", help="tên thói quen")
    sp.set_defaults(func=cmd_streak)

    sp = sub.add_parser("report", help="heatmap theo tháng")
    sp.add_argument("name", nargs="?", default=None, help="thói quen (mặc định: tất cả)")
    sp.add_argument("--month", "-m", default=None, metavar="YYYY-MM", help="mặc định: tháng này")
    sp.set_defaults(func=cmd_report)

    sp = sub.add_parser("export", help="xuất CSV/JSON")
    sp.add_argument("format", choices=["csv", "json"])
    sp.add_argument("--output", "-o", default=None)
    sp.add_argument("--habit", "-H", action="append", default=None, help="chỉ xuất thói quen này (có thể lặp)")
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("seed", help="nạp dữ liệu mẫu")
    sp.set_defaults(func=cmd_seed)

    return p

def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
