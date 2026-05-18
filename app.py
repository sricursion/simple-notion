from __future__ import annotations

import argparse
from pathlib import Path

from notion_ai.db import NoteStore
from notion_ai.ui import NoteTakingApp


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "notes.db"


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple Notion-style AI notes app")
    parser.add_argument(
        "--db",
        default=str(DEFAULT_DB_PATH),
        help="Path to the SQLite database file.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Initialize the database and exit without opening the GUI.",
    )
    args = parser.parse_args()

    store = NoteStore(Path(args.db))
    if args.check:
        print(f"Database ready: {store.db_path}")
        return

    app = NoteTakingApp(store)
    app.mainloop()


if __name__ == "__main__":
    main()
