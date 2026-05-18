from __future__ import annotations

import unittest

from notion_ai.db import Note
from notion_ai.search import format_note_context, top_relevant_notes


def note(note_id: int, title: str, content: str, tags: str = "") -> Note:
    return Note(
        id=note_id,
        title=title,
        content=content,
        tags=tags,
        created_at="2026-05-18T00:00:00+00:00",
        updated_at="2026-05-18T00:00:00+00:00",
    )


class SearchTests(unittest.TestCase):
    def test_top_relevant_notes_prefers_title_tag_and_content_matches(self) -> None:
        notes = [
            note(1, "Grocery list", "Milk and coffee"),
            note(2, "Docker deployment", "Compose starts the web and database services.", "devops"),
            note(3, "Machine learning", "Embeddings help retrieve similar notes.", "ai"),
        ]

        matches = top_relevant_notes("What did I write about Docker?", notes, limit=2)

        self.assertEqual(matches[0].id, 2)
        self.assertEqual(len(matches), 2)

    def test_format_note_context_includes_titles_and_truncates(self) -> None:
        notes = [note(1, "Long", "x" * 200, "test")]

        context = format_note_context(notes, max_chars=120)

        self.assertIn("Note 1: Long", context)
        self.assertIn("[truncated]", context)


if __name__ == "__main__":
    unittest.main()
