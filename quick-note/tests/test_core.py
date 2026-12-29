"""Pengujian unit untuk core logic dan smoke test GUI Quick Note (headless)."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from quick_note.config import AppConfig, load_config, save_config
from quick_note.db import ChecklistItem, NoteStore, parse_tags
from quick_note.time_utils import (
    format_group_header,
    format_live_date,
    format_relative,
    format_timestamp,
)


class TestTimeUtils(unittest.TestCase):
    def test_format_live_date_id_and_iso(self) -> None:
        dt = datetime(2026, 12, 29, 23, 1, 21)
        self.assertEqual(format_live_date(dt, "id"), "Selasa, 29 Desember 2026")
        self.assertEqual(format_live_date(dt, "iso"), "2026-12-29")

    def test_format_timestamp(self) -> None:
        ts = "2026-12-29T23:01:21+07:00"
        self.assertIn("29 Des 2026", format_timestamp(ts, "id"))
        self.assertIn("23:01", format_timestamp(ts, "id"))
        self.assertIn("23:01:21", format_timestamp(ts, "id", with_seconds=True))
        self.assertIn("2026-12-29", format_timestamp(ts, "iso"))

    def test_format_relative(self) -> None:
        now = datetime(2026, 12, 29, 23, 10, 0)
        self.assertEqual(format_relative("2026-12-29T23:09:45", now=now), "Baru saja")
        self.assertEqual(format_relative("2026-12-29T23:05:00", now=now), "5 mnt lalu")
        self.assertEqual(format_relative("2026-12-29T21:00:00", now=now), "2 jam lalu")
        self.assertEqual(format_relative("2026-12-28T15:30:00", now=now), "Kemarin 15:30")

    def test_format_group_header(self) -> None:
        now = datetime(2026, 12, 29, 23, 10, 0)
        self.assertTrue(format_group_header("2026-12-29T08:00:00", now=now).startswith("Hari Ini"))
        self.assertTrue(format_group_header("2026-12-28T08:00:00", now=now).startswith("Kemarin"))


class TestConfig(unittest.TestCase):
    def test_save_load_and_sanitize(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            cfg = AppConfig(side="invalid", theme="light", panel_width=9999, opacity=0.1)
            save_config(cfg, path)
            loaded = load_config(path)
            self.assertEqual(loaded.side, "right")
            self.assertEqual(loaded.theme, "light")
            self.assertEqual(loaded.panel_width, 680)
            self.assertEqual(loaded.opacity, 0.65)


class TestNoteStore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.store = NoteStore(Path(self._tmp.name) / "test.db")

    def tearDown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    def test_parse_tags(self) -> None:
        self.assertEqual(parse_tags("#Kerja, penting #kerja  ide"), ["Kerja", "penting", "ide"])

    def test_crud_and_undo_restore(self) -> None:
        note = self.store.create(
            title="Ide Aplikasi",
            content="Buat aplikasi quick note di sisi layar.",
            category="Ide",
            tags=["app", "python"],
            color="blue",
            pinned=True,
        )
        self.assertIsNotNone(note.id)
        self.assertTrue(bool(note.created_at))
        self.assertEqual(note.tags, ["app", "python"])

        note.title = "Ide Aplikasi v2"
        self.store.update(note)
        fetched = self.store.get(note.id or 0)
        self.assertEqual(fetched.title, "Ide Aplikasi v2")

        removed = self.store.delete(note.id or 0)
        self.assertIsNotNone(removed)
        self.assertIsNone(self.store.get(note.id or 0))

        restored = self.store.restore(removed)
        self.assertEqual(restored.title, "Ide Aplikasi v2")
        self.assertEqual(restored.created_at, removed.created_at)

    def test_checklist_and_stats(self) -> None:
        note = self.store.create(title="Tugas Hari Ini", note_type="checklist", category="Tugas")
        note.set_checklist_items([
            ChecklistItem("Satu", True),
            ChecklistItem("Dua", False),
        ])
        self.store.update(note)
        reloaded = self.store.get(note.id or 0)
        self.assertEqual(reloaded.checklist_progress(), (1, 2))
        st = self.store.stats()
        self.assertEqual(st["tasks_done"], 1)
        self.assertEqual(st["tasks_total"], 2)

    def test_search_filter_and_reminders(self) -> None:
        past = (datetime.now() - timedelta(minutes=5)).astimezone().isoformat(timespec="seconds")
        future = (datetime.now() + timedelta(hours=2)).astimezone().isoformat(timespec="seconds")
        self.store.create(title="Rapat", content="Bahas proyek alpha", category="Penting", reminder_at=past)
        self.store.create(title="Belajar", content="Baca bab 3", category="Belajar", reminder_at=future)

        res = self.store.list_notes(search="alpha")
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0].title, "Rapat")

        due = self.store.get_due_reminders()
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0].title, "Rapat")
        self.store.mark_reminder_notified(due[0].id or 0)
        self.assertEqual(len(self.store.get_due_reminders()), 0)

    def test_export_and_import_json(self) -> None:
        self.store.create(title="Catatan Backup", content="Isi backup #test", tags=["test"], color="amber")
        raw = self.store.export_json()
        md = self.store.export_markdown()
        txt = self.store.export_text()
        self.assertIn("Catatan Backup", md)
        self.assertIn("Catatan Backup", txt)

        other_db = NoteStore(Path(self._tmp.name) / "other.db")
        try:
            count = other_db.import_json(raw)
            self.assertEqual(count, 1)
            self.assertEqual(other_db.list_notes()[0].title, "Catatan Backup")
        finally:
            other_db.close()


class TestGuiSmoke(unittest.TestCase):
    def test_window_instantiates_and_saves_note(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from quick_note.app_window import QuickNoteWindow

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = NoteStore(Path(tmp) / "gui.db")
            cfg = AppConfig(side="right", theme="dark", show_edge_handle=True)
            win = QuickNoteWindow(store=store, config=cfg)
            win.show_popup(animate=False)
            win._title_input.setText("Tes GUI")
            win._content_input.setPlainText("Isi catatan uji coba")
            win._tags_input.setText("#uji #cepat")
            saved = win.save_new_note()
            self.assertIsNotNone(saved)
            self.assertEqual(saved.title, "Tes GUI")
            self.assertEqual(saved.tags, ["uji", "cepat"])
            win.hide_popup(animate=False)
            self.assertFalse(win.isVisible())
            win.quit_app()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
