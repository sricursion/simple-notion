from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from notion_ai.db import NoteStore


class NoteStoreTests(unittest.TestCase):
    def test_create_update_search_and_delete_note(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = NoteStore(Path(temp_dir) / "notes.db")
            note = store.create_note("Docker notes", "Use Compose for services.", "devops")

            self.assertEqual(note.title, "Docker notes")
            self.assertEqual(len(store.list_notes("Compose")), 1)

            updated = store.update_note(note.id, "Containers", "Dockerfile layers", "infra")
            self.assertEqual(updated.title, "Containers")
            self.assertEqual(store.list_notes("devops"), [])
            self.assertEqual(len(store.list_notes("infra")), 1)

            store.delete_note(note.id)
            self.assertEqual(store.all_notes(), [])
            store.close()


if __name__ == "__main__":
    unittest.main()
