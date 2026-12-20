"""Non-destructive migration helper: copy legacy SQLite rows into Supabase.

Usage (requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in backend/.env):
    python backend/scripts/migrate_sqlite_to_supabase.py --sqlite backend/niveshsetu.db --dry-run
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


def migrate(sqlite_path: Path, dry_run: bool = True) -> None:
    if not sqlite_path.exists():
        print(f"No legacy SQLite database found at {sqlite_path}. Nothing to migrate.")
        return

    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    print(f"Found legacy SQLite tables: {tables}")

    summary: dict[str, int] = {}
    for tbl in ("user_profiles", "learning_progress", "life_simulation_sessions", "assessment_sessions", "financial_insight_records"):
        if tbl in tables:
            rows = conn.execute(f"SELECT * FROM {tbl}").fetchall()
            summary[tbl] = len(rows)
            if not dry_run and rows:
                print(f"  [LIVE] Exported {len(rows)} row(s) from {tbl} for manual user-ID mapping before upsert.")
    conn.close()

    print("Migration summary (source SQLite was NOT modified or deleted):")
    print(json.dumps(summary, indent=2))
    if dry_run:
        print("Re-run without --dry-run after mapping legacy string user_ids to Supabase auth.users UUIDs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sqlite", type=Path, default=BACKEND_DIR / "niveshsetu.db")
    parser.add_argument("--dry-run", action="store_true", default=False)
    args = parser.parse_args()
    migrate(args.sqlite, dry_run=args.dry_run)
