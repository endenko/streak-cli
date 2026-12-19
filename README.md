# 📅 StreakCLI — Quản lý thói quen & Streak

CLI miễn phí, 0 dependency, lưu SQLite — theo dõi thói quen + streak + calendar heatmap like GitHub contributions.

```bash
python3 streak.py add "Học từ mới"
python3 streak.py done "Học từ mới"
python3 streak.py streak "Học từ mới"
python3 streak.py report "Học từ mới"
python3 streak.py habits
python3 streak.py export csv
```

## 🚀 Chạy

```bash
python3 streak.py <command>        # hoặc: pip install -e . && streak_cli <command>
python3 -m streak_cli <command>    # chạy qua package
```

## 🧪 Test

```bash
python3 -m unittest discover tests -v
```

## 📁 Cấu trúc

```
streak-cli/
├── streak.py          — entry point (wrapper)
├── streak_cli/
│   ├── cli.py         — argparse + handlers
│   ├── db.py          — SQLite + pure functions (mark/unmark/list/streak/heatmap/export)
│   └── __main__.py    — python -m streak_cli
├── tests/test_streak.py
├── pyproject.toml
└── README.md
```

## 📝 Ghi chú
- DB mặc định: `~/.streak_cli/streaks.db` (có thể override `--db PATH`).
- Streak hiện tại: anchor ngày hôm nay nếu có, không có → anchor ngày gần nhất → không được chặn khi hôm nay chưa ghi.
- Heatmap: grid 7 cột (M T W T F S S) theo tháng Việt Nam.
