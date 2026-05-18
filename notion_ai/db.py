from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(slots=True)
class Note:
    id: int
    title: str
    content: str
    tags: str
    created_at: str
    updated_at: str


class NoteStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self.conn:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL DEFAULT 'Untitled',
                    content TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self.conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_notes_updated_at
                ON notes(updated_at DESC)
                """
            )

    def close(self) -> None:
        self.conn.close()

    def create_note(
        self,
        title: str = "Untitled",
        content: str = "",
        tags: str = "",
    ) -> Note:
        now = utc_now()
        clean_title = title.strip() or "Untitled"
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO notes(title, content, tags, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_title, content, tags.strip(), now, now),
            )
        note = self.get_note(int(cur.lastrowid))
        if note is None:
            raise RuntimeError("Created note could not be reloaded.")
        return note

    def update_note(self, note_id: int, title: str, content: str, tags: str) -> Note:
        now = utc_now()
        clean_title = title.strip() or "Untitled"
        with self.conn:
            self.conn.execute(
                """
                UPDATE notes
                SET title = ?, content = ?, tags = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_title, content, tags.strip(), now, note_id),
            )
        note = self.get_note(note_id)
        if note is None:
            raise ValueError(f"No note exists with id {note_id}.")
        return note

    def delete_note(self, note_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))

    def get_note(self, note_id: int) -> Note | None:
        row = self.conn.execute(
            """
            SELECT id, title, content, tags, created_at, updated_at
            FROM notes
            WHERE id = ?
            """,
            (note_id,),
        ).fetchone()
        return self._row_to_note(row) if row else None

    def list_notes(self, search: str = "") -> list[Note]:
        query = search.strip()
        if query:
            like = f"%{query}%"
            rows = self.conn.execute(
                """
                SELECT id, title, content, tags, created_at, updated_at
                FROM notes
                WHERE title LIKE ? OR content LIKE ? OR tags LIKE ?
                ORDER BY updated_at DESC, id DESC
                """,
                (like, like, like),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """
                SELECT id, title, content, tags, created_at, updated_at
                FROM notes
                ORDER BY updated_at DESC, id DESC
                """
            ).fetchall()
        return [self._row_to_note(row) for row in rows]

    def all_notes(self) -> list[Note]:
        return self.list_notes()

    @staticmethod
    def _row_to_note(row: sqlite3.Row) -> Note:
        return Note(
            id=int(row["id"]),
            title=str(row["title"]),
            content=str(row["content"]),
            tags=str(row["tags"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )


def seed_notes(store: NoteStore, notes: Iterable[tuple[str, str, str]]) -> list[Note]:
    return [store.create_note(title, content, tags) for title, content, tags in notes]
