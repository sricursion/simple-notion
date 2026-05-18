from __future__ import annotations

import re

from notion_ai.db import Note


STOPWORDS = {
    "a",
    "about",
    "an",
    "and",
    "are",
    "can",
    "did",
    "do",
    "explain",
    "for",
    "i",
    "in",
    "is",
    "it",
    "me",
    "my",
    "note",
    "notes",
    "of",
    "on",
    "simple",
    "summarize",
    "terms",
    "the",
    "this",
    "to",
    "what",
    "write",
    "wrote",
}


def tokenize(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9][a-z0-9+#._-]*", text.lower())
        if token not in STOPWORDS and len(token) > 1
    ]


def score_note(query: str, note: Note) -> float:
    query_tokens = tokenize(query)
    if not query_tokens:
        return 0

    title_tokens = set(tokenize(note.title))
    tag_tokens = set(tokenize(note.tags))
    content_tokens = set(tokenize(note.content))
    content_lower = note.content.lower()
    title_lower = note.title.lower()
    tags_lower = note.tags.lower()

    score = 0.0
    for token in query_tokens:
        if token in title_tokens:
            score += 5
        if token in tag_tokens:
            score += 4
        if token in content_tokens:
            score += 1.5
        if token in title_lower:
            score += 1
        if token in tags_lower:
            score += 0.8
        if token in content_lower:
            score += 0.25

    query_phrase = " ".join(query_tokens)
    if len(query_phrase) > 3:
        combined = f"{note.title}\n{note.tags}\n{note.content}".lower()
        if query_phrase in combined:
            score += 8

    return score


def top_relevant_notes(
    query: str,
    notes: list[Note],
    current_note: Note | None = None,
    limit: int = 5,
) -> list[Note]:
    seen: set[int] = set()
    selected: list[Note] = []

    if current_note is not None:
        selected.append(current_note)
        seen.add(current_note.id)

    ranked = sorted(
        ((score_note(query, note), note) for note in notes if note.id not in seen),
        key=lambda item: item[0],
        reverse=True,
    )

    positive_matches = [note for score, note in ranked if score > 0]
    fallback = [note for _score, note in ranked if note not in positive_matches]
    for note in [*positive_matches, *fallback]:
        if note.id in seen:
            continue
        selected.append(note)
        seen.add(note.id)
        if len(selected) >= limit:
            break

    return selected[:limit]


def format_note_context(notes: list[Note], max_chars: int = 12000) -> str:
    if not notes:
        return "No saved notes are available."

    chunks: list[str] = []
    used = 0
    for note in notes:
        tags = note.tags or "none"
        chunk = (
            f"Note {note.id}: {note.title}\n"
            f"Tags: {tags}\n"
            f"Updated: {note.updated_at}\n"
            f"Content:\n{note.content.strip() or '(empty note)'}\n"
        )
        remaining = max_chars - used
        if remaining <= 0:
            break
        if len(chunk) > remaining:
            chunk = chunk[: max(0, remaining - 40)].rstrip() + "\n[truncated]\n"
        chunks.append(chunk)
        used += len(chunk)

    return "\n---\n".join(chunks)
