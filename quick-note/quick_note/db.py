"""Penyimpanan SQLite lokal untuk catatan Quick Note."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import get_db_path
from .time_utils import format_timestamp, now_iso, parse_iso

VALID_COLORS = ("slate", "blue", "green", "amber", "purple", "rose")
VALID_TYPES = ("text", "checklist")


@dataclass
class ChecklistItem:
    text: str
    done: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "done": bool(self.done)}


@dataclass
class Note:
    id: int | None = None
    title: str = ""
    content: str = ""
    note_type: str = "text"  # "text" | "checklist"
    category: str = "Umum"
    tags: list[str] = field(default_factory=list)
    color: str = "slate"
    pinned: bool = False
    archived: bool = False
    reminder_at: str | None = None
    reminder_notified: bool = False
    created_at: str = ""
    updated_at: str = ""

    def checklist_items(self) -> list[ChecklistItem]:
        if self.note_type != "checklist":
            return []
        try:
            raw = json.loads(self.content)
            if isinstance(raw, list):
                items: list[ChecklistItem] = []
                for entry in raw:
                    if isinstance(entry, dict) and "text" in entry:
                        items.append(
                            ChecklistItem(text=str(entry["text"]), done=bool(entry.get("done", False)))
                        )
                return items
        except (ValueError, TypeError):
            pass
        # Fallback: parse plain lines
        items = []
        for line in self.content.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith(("- [x] ", "- [X] ", "[x] ", "[X] ")):
                items.append(ChecklistItem(text=stripped.split("] ", 1)[1], done=True))
            elif stripped.startswith(("- [ ] ", "[ ] ")):
                items.append(ChecklistItem(text=stripped.split("] ", 1)[1], done=False))
            else:
                items.append(ChecklistItem(text=stripped.lstrip("-* "), done=False))
        return items

    def set_checklist_items(self, items: list[ChecklistItem]) -> None:
        self.note_type = "checklist"
        self.content = json.dumps([item.to_dict() for item in items], ensure_ascii=False)

    def checklist_progress(self) -> tuple[int, int]:
        items = self.checklist_items()
        done = sum(1 for item in items if item.done)
        return done, len(items)

    def display_title(self) -> str:
        if self.title.strip():
            return self.title.strip()
        if self.note_type == "checklist":
            items = self.checklist_items()
            if items:
                return items[0].text[:60]
            return "Checklist tanpa judul"
        for line in self.content.splitlines():
            clean = line.strip()
            if clean:
                return clean[:60]
        return "Catatan kosong"

    def plain_text(self) -> str:
        parts: list[str] = []
        if self.title.strip():
            parts.append(self.title.strip())
        if self.note_type == "checklist":
            for item in self.checklist_items():
                mark = "x" if item.done else " "
                parts.append(f"- [{mark}] {item.text}")
        elif self.content.strip():
            parts.append(self.content.strip())
        return "\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "note_type": self.note_type,
            "category": self.category,
            "tags": list(self.tags),
            "color": self.color,
            "pinned": bool(self.pinned),
            "archived": bool(self.archived),
            "reminder_at": self.reminder_at,
            "reminder_notified": bool(self.reminder_notified),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


def parse_tags(raw: str | list[str] | None) -> list[str]:
    if not raw:
        return []
    tokens = raw if isinstance(raw, list) else raw.replace(",", " ").split()
    seen: set[str] = set()
    result: list[str] = []
    for token in tokens:
        clean = str(token).strip().lstrip("#")
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            result.append(clean)
    return result


class NoteStore:
    """Wrapper SQLite thread-safe sederhana untuk mengelola catatan."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL DEFAULT '',
                note_type TEXT NOT NULL DEFAULT 'text',
                category TEXT NOT NULL DEFAULT 'Umum',
                tags TEXT NOT NULL DEFAULT '[]',
                color TEXT NOT NULL DEFAULT 'slate',
                pinned INTEGER NOT NULL DEFAULT 0,
                archived INTEGER NOT NULL DEFAULT 0,
                reminder_at TEXT,
                reminder_notified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_notes_created ON notes(created_at DESC)"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_notes_pinned ON notes(pinned DESC, updated_at DESC)"
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    @staticmethod
    def _row_to_note(row: sqlite3.Row) -> Note:
        try:
            tags = json.loads(row["tags"]) if row["tags"] else []
            if not isinstance(tags, list):
                tags = []
        except ValueError:
            tags = []
        return Note(
            id=int(row["id"]),
            title=row["title"] or "",
            content=row["content"] or "",
            note_type=row["note_type"] if row["note_type"] in VALID_TYPES else "text",
            category=row["category"] or "Umum",
            tags=[str(t) for t in tags],
            color=row["color"] if row["color"] in VALID_COLORS else "slate",
            pinned=bool(row["pinned"]),
            archived=bool(row["archived"]),
            reminder_at=row["reminder_at"],
            reminder_notified=bool(row["reminder_notified"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(
        self,
        title: str = "",
        content: str = "",
        note_type: str = "text",
        category: str = "Umum",
        tags: list[str] | str | None = None,
        color: str = "slate",
        pinned: bool = False,
        archived: bool = False,
        reminder_at: str | None = None,
        created_at: str | None = None,
    ) -> Note:
        ts = created_at or now_iso()
        clean_type = note_type if note_type in VALID_TYPES else "text"
        clean_color = color if color in VALID_COLORS else "slate"
        clean_tags = parse_tags(tags)
        clean_title = title.strip()
        if not clean_title and clean_type == "text":
            # Ambil baris pertama hanya jika cukup pendek & bukan seluruh isi
            lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
            if len(lines) > 1 and len(lines[0]) <= 70:
                clean_title = lines[0]

        cur = self._conn.execute(
            """
            INSERT INTO notes (
                title, content, note_type, category, tags, color,
                pinned, archived, reminder_at, reminder_notified,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                clean_title,
                content,
                clean_type,
                category.strip() or "Umum",
                json.dumps(clean_tags, ensure_ascii=False),
                clean_color,
                int(bool(pinned)),
                int(bool(archived)),
                reminder_at,
                ts,
                ts,
            ),
        )
        self._conn.commit()
        note = self.get(int(cur.lastrowid))
        assert note is not None
        return note

    def get(self, note_id: int) -> Note | None:
        row = self._conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        return self._row_to_note(row) if row else None

    def update(self, note: Note, touch_updated: bool = True) -> Note:
        if note.id is None:
            raise ValueError("Cannot update note without id")
        updated_at = now_iso() if touch_updated else (note.updated_at or now_iso())
        clean_type = note.note_type if note.note_type in VALID_TYPES else "text"
        clean_color = note.color if note.color in VALID_COLORS else "slate"
        clean_tags = parse_tags(note.tags)
        self._conn.execute(
            """
            UPDATE notes SET
                title = ?,
                content = ?,
                note_type = ?,
                category = ?,
                tags = ?,
                color = ?,
                pinned = ?,
                archived = ?,
                reminder_at = ?,
                reminder_notified = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                note.title.strip(),
                note.content,
                clean_type,
                note.category.strip() or "Umum",
                json.dumps(clean_tags, ensure_ascii=False),
                clean_color,
                int(bool(note.pinned)),
                int(bool(note.archived)),
                note.reminder_at,
                int(bool(note.reminder_notified)),
                updated_at,
                note.id,
            ),
        )
        self._conn.commit()
        note.updated_at = updated_at
        note.tags = clean_tags
        return note

    def delete(self, note_id: int) -> Note | None:
        existing = self.get(note_id)
        if existing is None:
            return None
        self._conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        self._conn.commit()
        return existing

    def restore(self, note: Note) -> Note:
        """Pulihkan catatan yang baru dihapus (untuk fitur Undo)."""
        ts = now_iso()
        cur = self._conn.execute(
            """
            INSERT INTO notes (
                title, content, note_type, category, tags, color,
                pinned, archived, reminder_at, reminder_notified,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                note.title,
                note.content,
                note.note_type,
                note.category,
                json.dumps(note.tags, ensure_ascii=False),
                note.color,
                int(note.pinned),
                int(note.archived),
                note.reminder_at,
                int(note.reminder_notified),
                note.created_at or ts,
                note.updated_at or ts,
            ),
        )
        self._conn.commit()
        restored = self.get(int(cur.lastrowid))
        assert restored is not None
        return restored

    def list_notes(
        self,
        *,
        search: str = "",
        scope: str = "all",  # "all" | "today" | "pinned" | "reminders" | "archived"
        category: str = "",
        color: str = "",
    ) -> list[Note]:
        clauses: list[str] = []
        params: list[Any] = []

        if scope == "archived":
            clauses.append("archived = 1")
        else:
            clauses.append("archived = 0")

        if scope == "pinned":
            clauses.append("pinned = 1")
        elif scope == "reminders":
            clauses.append("reminder_at IS NOT NULL AND reminder_at != ''")

        if category and category != "Semua":
            clauses.append("category = ?")
            params.append(category)

        if color and color != "all":
            clauses.append("color = ?")
            params.append(color)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM notes {where} ORDER BY pinned DESC, created_at DESC, id DESC"
        rows = self._conn.execute(sql, params).fetchall()
        notes = [self._row_to_note(r) for r in rows]

        if scope == "today":
            today = datetime.now().date()
            notes = [
                n for n in notes
                if (dt := parse_iso(n.created_at)) is not None and dt.date() == today
            ]

        query = search.strip().lower()
        if query:
            filtered: list[Note] = []
            for note in notes:
                haystack = " ".join(
                    [
                        note.title,
                        note.plain_text(),
                        note.category,
                        " ".join(note.tags),
                        format_timestamp(note.created_at, "id"),
                        format_timestamp(note.created_at, "iso"),
                    ]
                ).lower()
                if query in haystack:
                    filtered.append(note)
            notes = filtered

        return notes

    def get_due_reminders(self, now: datetime | None = None) -> list[Note]:
        ref = now or datetime.now()
        rows = self._conn.execute(
            """
            SELECT * FROM notes
            WHERE archived = 0
              AND reminder_at IS NOT NULL
              AND reminder_at != ''
              AND reminder_notified = 0
            ORDER BY reminder_at ASC
            """
        ).fetchall()
        due: list[Note] = []
        for row in rows:
            note = self._row_to_note(row)
            rem_dt = parse_iso(note.reminder_at)
            if rem_dt is not None and rem_dt <= ref:
                due.append(note)
        return due

    def mark_reminder_notified(self, note_id: int) -> None:
        self._conn.execute(
            "UPDATE notes SET reminder_notified = 1 WHERE id = ?",
            (note_id,),
        )
        self._conn.commit()

    def stats(self) -> dict[str, int]:
        rows = self._conn.execute("SELECT * FROM notes").fetchall()
        today = datetime.now().date()
        total = 0
        today_count = 0
        pinned_count = 0
        archived_count = 0
        active_reminders = 0
        tasks_done = 0
        tasks_total = 0
        for row in rows:
            note = self._row_to_note(row)
            if note.archived:
                archived_count += 1
                continue
            total += 1
            dt = parse_iso(note.created_at)
            if dt and dt.date() == today:
                today_count += 1
            if note.pinned:
                pinned_count += 1
            if note.reminder_at and not note.reminder_notified:
                active_reminders += 1
            if note.note_type == "checklist":
                d, t = note.checklist_progress()
                tasks_done += d
                tasks_total += t
        return {
            "total": total,
            "today": today_count,
            "pinned": pinned_count,
            "archived": archived_count,
            "reminders": active_reminders,
            "tasks_done": tasks_done,
            "tasks_total": tasks_total,
        }

    def export_markdown(self, notes: list[Note] | None = None, date_fmt: str = "id") -> str:
        items = notes if notes is not None else self.list_notes(scope="all")
        lines = [
            "# Ekspor Quick Note",
            f"_Diekspor pada {format_timestamp(now_iso(), date_fmt, with_seconds=True)}_",
            "",
        ]
        for note in items:
            pin = "📌 " if note.pinned else ""
            lines.append(f"## {pin}{note.display_title()}")
            meta = [
                f"**Dicatat:** {format_timestamp(note.created_at, date_fmt, with_seconds=True)}",
                f"**Kategori:** {note.category}",
            ]
            if note.tags:
                meta.append(f"**Tag:** {' '.join('#' + t for t in note.tags)}")
            if note.reminder_at:
                meta.append(f"**Pengingat:** {format_timestamp(note.reminder_at, date_fmt)}")
            lines.append(" • ".join(meta))
            lines.append("")
            if note.note_type == "checklist":
                for ci in note.checklist_items():
                    mark = "x" if ci.done else " "
                    lines.append(f"- [{mark}] {ci.text}")
            else:
                lines.append(note.content.rstrip())
            lines.append("")
            lines.append("---")
            lines.append("")
        return "\n".join(lines)

    def export_text(self, notes: list[Note] | None = None, date_fmt: str = "id") -> str:
        items = notes if notes is not None else self.list_notes(scope="all")
        blocks: list[str] = []
        for note in items:
            header = f"[{format_timestamp(note.created_at, date_fmt)}] [{note.category}] {note.display_title()}"
            body = note.plain_text()
            blocks.append(f"{header}\n{body}")
        return "\n\n" + ("\n\n" + "=" * 48 + "\n\n").join(blocks) + "\n"

    def export_json(self) -> str:
        rows = self._conn.execute("SELECT * FROM notes ORDER BY id ASC").fetchall()
        data = {
            "app": "Quick Note",
            "version": 1,
            "exported_at": now_iso(),
            "notes": [self._row_to_note(r).to_dict() for r in rows],
        }
        return json.dumps(data, indent=2, ensure_ascii=False)

    def import_json(self, raw_json: str) -> int:
        payload = json.loads(raw_json)
        items = payload.get("notes", payload) if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            raise ValueError("Format JSON backup tidak valid.")
        count = 0
        for entry in items:
            if not isinstance(entry, dict):
                continue
            ts = str(entry.get("created_at") or now_iso())
            self.create(
                title=str(entry.get("title", "")),
                content=str(entry.get("content", "")),
                note_type=str(entry.get("note_type", "text")),
                category=str(entry.get("category", "Umum")),
                tags=entry.get("tags", []),
                color=str(entry.get("color", "slate")),
                pinned=bool(entry.get("pinned", False)),
                archived=bool(entry.get("archived", False)),
                reminder_at=entry.get("reminder_at") or None,
                created_at=ts,
            )
            count += 1
        return count

    def seed_welcome_notes_if_empty(self) -> None:
        count = self._conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        if count > 0:
            return
        self.create(
            title="Selamat datang di Quick Note!",
            content=(
                "Aplikasi catatan cepat yang muncul sebagai pop-up di sisi layar.\n"
                "• Klik tab pegangan di tepi layar atau tekan Ctrl+Enter untuk simpan cepat.\n"
                "• Setiap catatan otomatis menyimpan tanggal & jam pembuatan.\n"
                "• Gunakan filter, tag #contoh, warna, pin, dan pengingat sesuai kebutuhan."
            ),
            category="Umum",
            tags=["panduan", "quicknote"],
            color="blue",
            pinned=True,
        )
        checklist = [
            ChecklistItem("Coba tambah catatan baru dengan Ctrl+Enter", False),
            ChecklistItem("Klik tombol Jam untuk atur pengingat", False),
            ChecklistItem("Atur sisi layar (Kanan/Kiri) di Pengaturan", False),
        ]
        note = self.create(
            title="Checklist mulai cepat",
            content="",
            note_type="checklist",
            category="Tugas",
            tags=["mulai"],
            color="green",
        )
        note.set_checklist_items(checklist)
        self.update(note, touch_updated=False)
