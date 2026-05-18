from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from notion_ai.db import Note, NoteStore
from notion_ai.llm import DigitalOceanClient, DigitalOceanLLMError
from notion_ai.search import format_note_context, top_relevant_notes


class NoteTakingApp(tk.Tk):
    def __init__(self, store: NoteStore) -> None:
        super().__init__()
        self.store = store
        self.llm = DigitalOceanClient.from_environment()
        self.note_ids: list[int] = []
        self.selected_note_id: int | None = None
        self.dirty = False
        self.ai_queue: queue.Queue[tuple[str, str]] = queue.Queue()

        self.title("Simple Notion AI Notes")
        self.geometry("1280x780")
        self.minsize(980, 620)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self._setup_styles()
        self._build_layout()
        self._bind_shortcuts()
        self.refresh_notes()
        self.after(150, self._drain_ai_queue)

    def _setup_styles(self) -> None:
        self.configure(bg="#f7f7f5")
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TFrame", background="#f7f7f5")
        style.configure("Panel.TFrame", background="#fbfbfa")
        style.configure("TLabel", background="#f7f7f5", foreground="#2f3437")
        style.configure("Muted.TLabel", background="#f7f7f5", foreground="#6b6f72")
        style.configure("Panel.TLabel", background="#fbfbfa", foreground="#2f3437")
        style.configure("TButton", padding=(10, 6), background="#efefed")
        style.configure("Primary.TButton", padding=(12, 7), background="#2f3437")
        style.configure("TEntry", fieldbackground="#ffffff")
        style.configure("TCombobox", fieldbackground="#ffffff")

    def _build_layout(self) -> None:
        root = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        root.pack(fill=tk.BOTH, expand=True)

        sidebar = ttk.Frame(root, style="Panel.TFrame", width=270)
        editor = ttk.Frame(root, padding=(24, 18))
        assistant = ttk.Frame(root, style="Panel.TFrame", padding=(16, 18), width=360)
        root.add(sidebar, weight=0)
        root.add(editor, weight=3)
        root.add(assistant, weight=1)

        self._build_sidebar(sidebar)
        self._build_editor(editor)
        self._build_assistant(assistant)

    def _build_sidebar(self, parent: ttk.Frame) -> None:
        header = ttk.Frame(parent, style="Panel.TFrame", padding=(14, 14, 14, 8))
        header.pack(fill=tk.X)
        ttk.Label(header, text="Notes", style="Panel.TLabel", font=("Segoe UI", 15, "bold")).pack(
            side=tk.LEFT
        )
        ttk.Button(header, text="+", width=3, command=self.new_note).pack(side=tk.RIGHT)

        search_frame = ttk.Frame(parent, style="Panel.TFrame", padding=(14, 4, 14, 10))
        search_frame.pack(fill=tk.X)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_notes())
        search = ttk.Entry(search_frame, textvariable=self.search_var)
        search.insert(0, "")
        search.pack(fill=tk.X)

        list_frame = ttk.Frame(parent, style="Panel.TFrame", padding=(10, 0, 10, 8))
        list_frame.pack(fill=tk.BOTH, expand=True)
        self.note_list = tk.Listbox(
            list_frame,
            activestyle="none",
            bd=0,
            bg="#fbfbfa",
            fg="#2f3437",
            highlightthickness=0,
            selectbackground="#e8e8e5",
            selectforeground="#111111",
            font=("Segoe UI", 10),
        )
        self.note_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.note_list.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.note_list.configure(yscrollcommand=scrollbar.set)
        self.note_list.bind("<<ListboxSelect>>", self.on_note_selected)

        actions = ttk.Frame(parent, style="Panel.TFrame", padding=(14, 4, 14, 14))
        actions.pack(fill=tk.X)
        ttk.Button(actions, text="Delete", command=self.delete_current_note).pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )
        ttk.Button(actions, text="Save", command=self.save_current_note).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0)
        )

    def _build_editor(self, parent: ttk.Frame) -> None:
        self.title_var = tk.StringVar()
        self.tags_var = tk.StringVar()
        self.title_var.trace_add("write", self.mark_dirty)
        self.tags_var.trace_add("write", self.mark_dirty)

        self.title_entry = tk.Entry(
            parent,
            textvariable=self.title_var,
            bd=0,
            bg="#f7f7f5",
            fg="#202124",
            insertbackground="#202124",
            font=("Segoe UI", 24, "bold"),
        )
        self.title_entry.pack(fill=tk.X, pady=(0, 10))

        tag_row = ttk.Frame(parent)
        tag_row.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(tag_row, text="Tags", style="Muted.TLabel").pack(side=tk.LEFT)
        self.tags_entry = ttk.Entry(tag_row, textvariable=self.tags_var)
        self.tags_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 0))

        text_frame = ttk.Frame(parent)
        text_frame.pack(fill=tk.BOTH, expand=True)
        self.content_text = tk.Text(
            text_frame,
            wrap=tk.WORD,
            undo=True,
            bd=0,
            padx=8,
            pady=8,
            bg="#ffffff",
            fg="#202124",
            insertbackground="#202124",
            selectbackground="#d8e7ff",
            font=("Segoe UI", 11),
            relief=tk.FLAT,
        )
        self.content_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.content_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.content_text.configure(yscrollcommand=scrollbar.set)
        self.content_text.bind("<<Modified>>", self.on_content_modified)

        footer = ttk.Frame(parent, padding=(0, 10, 0, 0))
        footer.pack(fill=tk.X)
        self.editor_status = ttk.Label(footer, text="Create a note to begin.", style="Muted.TLabel")
        self.editor_status.pack(side=tk.LEFT)
        ttk.Button(footer, text="Save note", style="Primary.TButton", command=self.save_current_note).pack(
            side=tk.RIGHT
        )

    def _build_assistant(self, parent: ttk.Frame) -> None:
        ttk.Label(
            parent,
            text="AI Assistant",
            style="Panel.TLabel",
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor=tk.W)

        model = self.llm.model or "not configured"
        endpoint = self.llm.endpoint or "not configured"
        config_text = f"Model: {model}\nEndpoint: {endpoint}"
        if not self.llm.is_configured:
            config_text += "\nSet DIGITALOCEAN_LLM_API_KEY to ask questions."
        ttk.Label(
            parent,
            text=config_text,
            style="Panel.TLabel",
            font=("Segoe UI", 8),
            justify=tk.LEFT,
            wraplength=320,
        ).pack(anchor=tk.W, pady=(4, 12))

        self.scope_var = tk.StringVar(value="Relevant saved notes")
        scope = ttk.Combobox(
            parent,
            textvariable=self.scope_var,
            state="readonly",
            values=("Relevant saved notes", "Current note", "All notes"),
        )
        scope.pack(fill=tk.X, pady=(0, 10))

        answer_frame = ttk.Frame(parent, style="Panel.TFrame")
        answer_frame.pack(fill=tk.BOTH, expand=True)
        self.answer_text = tk.Text(
            answer_frame,
            wrap=tk.WORD,
            bd=0,
            padx=10,
            pady=10,
            bg="#ffffff",
            fg="#202124",
            font=("Segoe UI", 10),
            height=18,
            relief=tk.FLAT,
        )
        self.answer_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        answer_scroll = ttk.Scrollbar(answer_frame, orient=tk.VERTICAL, command=self.answer_text.yview)
        answer_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.answer_text.configure(yscrollcommand=answer_scroll.set, state=tk.DISABLED)

        ttk.Label(parent, text="Ask your notes", style="Panel.TLabel").pack(
            anchor=tk.W, pady=(12, 4)
        )
        self.question_text = tk.Text(
            parent,
            wrap=tk.WORD,
            height=4,
            bd=0,
            padx=8,
            pady=8,
            bg="#ffffff",
            fg="#202124",
            font=("Segoe UI", 10),
            relief=tk.FLAT,
        )
        self.question_text.pack(fill=tk.X)
        self.question_text.insert("1.0", "Summarize my notes on machine learning")

        self.ask_button = ttk.Button(
            parent,
            text="Ask DigitalOcean",
            style="Primary.TButton",
            command=self.ask_ai,
        )
        self.ask_button.pack(fill=tk.X, pady=(10, 0))

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-s>", lambda _event: self.save_current_note())
        self.bind("<Control-n>", lambda _event: self.new_note())
        self.bind("<Control-Return>", lambda _event: self.ask_ai())

    def refresh_notes(self) -> None:
        current_id = self.selected_note_id
        notes = self.store.list_notes(self.search_var.get() if hasattr(self, "search_var") else "")
        self.note_ids = [note.id for note in notes]
        self.note_list.delete(0, tk.END)
        for note in notes:
            tag_hint = f"  #{note.tags}" if note.tags else ""
            self.note_list.insert(tk.END, f"{note.title}{tag_hint}")

        if current_id in self.note_ids:
            index = self.note_ids.index(current_id)
            self.note_list.selection_set(index)
            self.note_list.see(index)
        elif notes and self.selected_note_id is None:
            self._load_note(notes[0])
            self.note_list.selection_set(0)

    def on_note_selected(self, _event: tk.Event) -> None:
        selection = self.note_list.curselection()
        if not selection:
            return
        note_id = self.note_ids[selection[0]]
        if note_id == self.selected_note_id:
            return
        if not self._confirm_discard_or_save():
            self._restore_selection()
            return
        note = self.store.get_note(note_id)
        if note is not None:
            self._load_note(note)

    def _restore_selection(self) -> None:
        self.note_list.selection_clear(0, tk.END)
        if self.selected_note_id in self.note_ids:
            self.note_list.selection_set(self.note_ids.index(self.selected_note_id))

    def _load_note(self, note: Note) -> None:
        self.selected_note_id = note.id
        self.title_var.set(note.title)
        self.tags_var.set(note.tags)
        self.content_text.delete("1.0", tk.END)
        self.content_text.insert("1.0", note.content)
        self.content_text.edit_modified(False)
        self.dirty = False
        self.editor_status.configure(text=f"Saved. Updated {note.updated_at}")

    def mark_dirty(self, *_args: object) -> None:
        if self.selected_note_id is None:
            return
        self.dirty = True
        self.editor_status.configure(text="Unsaved changes")

    def on_content_modified(self, _event: tk.Event) -> None:
        if self.content_text.edit_modified():
            self.mark_dirty()
            self.content_text.edit_modified(False)

    def new_note(self) -> None:
        if not self._confirm_discard_or_save():
            return
        note = self.store.create_note()
        self.selected_note_id = note.id
        self.refresh_notes()
        self._load_note(note)
        self.title_entry.focus_set()
        self.title_entry.select_range(0, tk.END)

    def save_current_note(self) -> None:
        if self.selected_note_id is None:
            note = self.store.create_note(
                title=self.title_var.get(),
                content=self._editor_content(),
                tags=self.tags_var.get(),
            )
            self.selected_note_id = note.id
        else:
            note = self.store.update_note(
                self.selected_note_id,
                self.title_var.get(),
                self._editor_content(),
                self.tags_var.get(),
            )
        self.dirty = False
        self.editor_status.configure(text=f"Saved. Updated {note.updated_at}")
        self.refresh_notes()

    def delete_current_note(self) -> None:
        if self.selected_note_id is None:
            return
        title = self.title_var.get().strip() or "Untitled"
        if not messagebox.askyesno("Delete note", f"Delete '{title}'?"):
            return
        self.store.delete_note(self.selected_note_id)
        self.selected_note_id = None
        self.title_var.set("")
        self.tags_var.set("")
        self.content_text.delete("1.0", tk.END)
        self.dirty = False
        self.editor_status.configure(text="Note deleted.")
        self.refresh_notes()

    def ask_ai(self) -> None:
        question = self.question_text.get("1.0", tk.END).strip()
        if not question:
            messagebox.showinfo("Ask your notes", "Enter a question first.")
            return
        if self.dirty:
            self.save_current_note()

        notes = self._notes_for_question(question)
        context = format_note_context(notes)
        messages = [
            {
                "role": "system",
                "content": (
                    "You are an AI note-taking assistant. Answer using only the "
                    "provided saved notes. If the notes do not contain enough "
                    "information, say what is missing. Be concise and mention note "
                    "titles when they help the user trace the answer."
                ),
            },
            {
                "role": "user",
                "content": f"Question: {question}\n\nSaved notes:\n{context}",
            },
        ]

        self._set_answer("Thinking with your saved notes...")
        self.ask_button.configure(state=tk.DISABLED)
        worker = threading.Thread(
            target=self._ask_ai_worker,
            args=(messages,),
            daemon=True,
        )
        worker.start()

    def _notes_for_question(self, question: str) -> list[Note]:
        all_notes = self.store.all_notes()
        current = self.store.get_note(self.selected_note_id) if self.selected_note_id else None
        scope = self.scope_var.get()
        if scope == "Current note":
            return [current] if current else []
        if scope == "All notes":
            return all_notes
        return top_relevant_notes(question, all_notes, current_note=current)

    def _ask_ai_worker(self, messages: list[dict[str, str]]) -> None:
        try:
            answer = self.llm.chat(messages)
            self.ai_queue.put(("ok", answer))
        except DigitalOceanLLMError as exc:
            self.ai_queue.put(("error", str(exc)))
        except Exception as exc:
            self.ai_queue.put(("error", f"Unexpected AI error: {exc}"))

    def _drain_ai_queue(self) -> None:
        try:
            kind, text = self.ai_queue.get_nowait()
        except queue.Empty:
            self.after(150, self._drain_ai_queue)
            return

        prefix = "" if kind == "ok" else "AI request failed:\n\n"
        self._set_answer(prefix + text)
        self.ask_button.configure(state=tk.NORMAL)
        self.after(150, self._drain_ai_queue)

    def _set_answer(self, text: str) -> None:
        self.answer_text.configure(state=tk.NORMAL)
        self.answer_text.delete("1.0", tk.END)
        self.answer_text.insert("1.0", text)
        self.answer_text.configure(state=tk.DISABLED)

    def _editor_content(self) -> str:
        return self.content_text.get("1.0", tk.END).rstrip()

    def _confirm_discard_or_save(self) -> bool:
        if not self.dirty:
            return True
        response = messagebox.askyesnocancel(
            "Unsaved changes",
            "Save changes before switching notes?",
        )
        if response is None:
            return False
        if response:
            self.save_current_note()
        return True

    def on_close(self) -> None:
        if not self._confirm_discard_or_save():
            return
        self.store.close()
        self.destroy()
