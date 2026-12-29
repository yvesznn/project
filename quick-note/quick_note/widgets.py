"""Komponen UI modular untuk Quick Note."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QDateTime, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .config import AppConfig
from .db import VALID_COLORS, ChecklistItem, Note, parse_tags
from .theme import get_all_note_colors, get_note_color, get_palette
from .time_utils import format_relative, format_timestamp, parse_iso


class CtrlEnterTextEdit(QPlainTextEdit):
    """Editor teks multi-baris yang memicu simpan cepat dengan Ctrl+Enter."""

    submitted = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (
            event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier)
        ):
            self.submitted.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class ColorDotPicker(QWidget):
    """Pemilih 6 warna aksen kartu catatan."""

    color_changed = Signal(str)

    def __init__(self, theme: str = "dark", selected: str = "slate", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._selected = selected if selected in VALID_COLORS else "slate"
        self._buttons: dict[str, QPushButton] = {}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        for key in VALID_COLORS:
            btn = QPushButton()
            btn.setFixedSize(20, 20)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self.set_color(k))
            self._buttons[key] = btn
            layout.addWidget(btn)
        self._refresh()

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self._refresh()

    def set_color(self, color: str) -> None:
        if color not in VALID_COLORS:
            color = "slate"
        if color != self._selected:
            self._selected = color
            self.color_changed.emit(color)
        self._refresh()

    def color(self) -> str:
        return self._selected

    def _refresh(self) -> None:
        colors = get_all_note_colors(self._theme)
        p = get_palette(self._theme)
        for key, btn in self._buttons.items():
            _bg, accent, label = colors[key]
            btn.setToolTip(f"Warna: {label}")
            border = f"2px solid {p.text}" if key == self._selected else "1px solid transparent"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {accent}; border-radius: 10px; border: {border}; padding: 0; }}"
            )


class ChecklistEditor(QWidget):
    """Editor daftar checklist interaktif."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items: list[ChecklistItem] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        add_row = QHBoxLayout()
        add_row.setSpacing(6)
        self._input = QLineEdit()
        self._input.setPlaceholderText("Tulis item lalu tekan Enter...")
        self._input.returnPressed.connect(self._add_from_input)
        add_btn = QPushButton("+ Tambah")
        add_btn.clicked.connect(self._add_from_input)
        add_row.addWidget(self._input, 1)
        add_row.addWidget(add_btn)
        root.addLayout(add_row)

        self._rows_container = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_container)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(4)
        root.addWidget(self._rows_container)

    def set_items(self, items: list[ChecklistItem]) -> None:
        self._items = [ChecklistItem(i.text, i.done) for i in items]
        self._rebuild()

    def get_items(self) -> list[ChecklistItem]:
        pending = self._input.text().strip()
        result = [ChecklistItem(i.text, i.done) for i in self._items]
        if pending:
            result.append(ChecklistItem(pending, False))
        return result

    def clear(self) -> None:
        self._input.clear()
        self._items.clear()
        self._rebuild()

    def _add_from_input(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._items.append(ChecklistItem(text, False))
        self._input.clear()
        self._rebuild()

    def _toggle(self, index: int, checked: bool) -> None:
        if 0 <= index < len(self._items):
            self._items[index].done = checked

    def _remove(self, index: int) -> None:
        if 0 <= index < len(self._items):
            self._items.pop(index)
            self._rebuild()

    def _rebuild(self) -> None:
        while self._rows_layout.count():
            child = self._rows_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        for idx, item in enumerate(self._items):
            row = QHBoxLayout()
            row.setContentsMargins(2, 0, 2, 0)
            row.setSpacing(6)
            cb = QCheckBox(item.text)
            cb.setChecked(item.done)
            cb.toggled.connect(lambda checked, i=idx: self._toggle(i, checked))
            rm = QPushButton("×")
            rm.setObjectName("CardDangerBtn")
            rm.setFixedSize(22, 22)
            rm.setToolTip("Hapus item")
            rm.clicked.connect(lambda _c=False, i=idx: self._remove(i))
            row.addWidget(cb, 1)
            row.addWidget(rm)
            wrap = QWidget()
            wrap.setLayout(row)
            self._rows_layout.addWidget(wrap)


class NoteCard(QFrame):
    """Kartu catatan dengan tanggal & jam, warna aksen, checklist interaktif, dan tombol aksi."""

    pin_clicked = Signal(int)
    edit_clicked = Signal(int)
    delete_clicked = Signal(int)
    copy_clicked = Signal(int)
    archive_clicked = Signal(int)
    reminder_clicked = Signal(int)
    checklist_toggled = Signal(int, int, bool)  # note_id, item_idx, done

    def __init__(
        self,
        note: Note,
        config: AppConfig,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.note = note
        self._config = config
        self._build_ui()

    def _build_ui(self) -> None:
        p = get_palette(self._config.theme)
        bg_hex, accent_hex, _label = get_note_color(self.note.color, self._config.theme)

        self.setObjectName("NoteCard")
        self.setStyleSheet(
            f"""
            QFrame#NoteCard {{
                background-color: {bg_hex};
                border: 1px solid {p.border};
                border-left: 4px solid {accent_hex};
                border-radius: 10px;
            }}
            """
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(11, 9, 9, 8)
        outer.setSpacing(6)

        # Baris atas: Judul + kategori + tombol aksi
        header = QHBoxLayout()
        header.setSpacing(4)

        title_text = self.note.display_title()
        title_lbl = QLabel(title_text)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {p.text}; background: transparent;"
        )
        header.addWidget(title_lbl, 1)

        def mk_btn(text: str, tip: str, danger: bool = False) -> QPushButton:
            b = QPushButton(text)
            b.setObjectName("CardDangerBtn" if danger else "CardIconBtn")
            b.setFixedSize(23, 23)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            return b

        pin_btn = mk_btn("●" if self.note.pinned else "○", "Lepas sematan" if self.note.pinned else "Sematkan")
        if self.note.pinned:
            pin_btn.setStyleSheet(f"QPushButton {{ color: {p.warning}; background: transparent; border: none; }}")
        pin_btn.clicked.connect(lambda: self.pin_clicked.emit(self.note.id or 0))

        rem_btn = mk_btn("⏰", "Atur pengingat")
        rem_btn.clicked.connect(lambda: self.reminder_clicked.emit(self.note.id or 0))

        copy_btn = mk_btn("⧉", "Salin catatan")
        copy_btn.clicked.connect(lambda: self.copy_clicked.emit(self.note.id or 0))

        edit_btn = mk_btn("✎", "Edit catatan")
        edit_btn.clicked.connect(lambda: self.edit_clicked.emit(self.note.id or 0))

        arch_btn = mk_btn("↺" if self.note.archived else "✓", "Pulihkan" if self.note.archived else "Arsipkan")
        arch_btn.clicked.connect(lambda: self.archive_clicked.emit(self.note.id or 0))

        del_btn = mk_btn("🗑", "Hapus catatan", danger=True)
        del_btn.clicked.connect(lambda: self.delete_clicked.emit(self.note.id or 0))

        for b in (pin_btn, rem_btn, copy_btn, edit_btn, arch_btn, del_btn):
            header.addWidget(b)
        outer.addLayout(header)

        # Isi catatan (teks atau checklist)
        if self.note.note_type == "checklist":
            items = self.note.checklist_items()
            done, total = self.note.checklist_progress()
            if total > 0:
                prog_row = QHBoxLayout()
                prog_row.setSpacing(8)
                bar = QProgressBar()
                bar.setMaximum(total)
                bar.setValue(done)
                bar.setTextVisible(False)
                bar.setFixedHeight(5)
                prog_lbl = QLabel(f"{done}/{total}")
                prog_lbl.setStyleSheet(f"font-size: 11px; color: {p.text_muted}; background: transparent;")
                prog_row.addWidget(bar, 1)
                prog_row.addWidget(prog_lbl)
                outer.addLayout(prog_row)

            for idx, item in enumerate(items[:8]):
                cb = QCheckBox(item.text)
                cb.setChecked(item.done)
                style = (
                    f"color: {p.text_muted}; text-decoration: line-through; background: transparent;"
                    if item.done
                    else f"color: {p.text_secondary}; background: transparent;"
                )
                cb.setStyleSheet(f"QCheckBox {{ {style} font-size: 12px; }}")
                cb.toggled.connect(
                    lambda checked, nid=(self.note.id or 0), i=idx: self.checklist_toggled.emit(nid, i, checked)
                )
                outer.addWidget(cb)
            if len(items) > 8:
                more = QLabel(f"+ {len(items) - 8} item lainnya (klik Edit untuk lihat semua)")
                more.setStyleSheet(f"font-size: 11px; color: {p.text_muted}; background: transparent;")
                outer.addWidget(more)
        else:
            body_text = self.note.content.strip()
            # Hindari duplikasi jika baris pertama persis sama dengan judul
            if self.note.title.strip() and body_text.startswith(self.note.title.strip()):
                remainder = body_text[len(self.note.title.strip()):].lstrip("\n ").strip()
                if remainder:
                    body_text = remainder
            if body_text:
                preview = body_text if len(body_text) <= 280 else body_text[:280].rstrip() + "…"
                body_lbl = QLabel(preview)
                body_lbl.setWordWrap(True)
                body_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                body_lbl.setStyleSheet(
                    f"font-size: 12px; color: {p.text_secondary}; background: transparent;"
                )
                outer.addWidget(body_lbl)

        # Badges: Kategori, Tags, Pengingat
        badges = QHBoxLayout()
        badges.setSpacing(5)
        cat_lbl = QLabel(self.note.category)
        cat_lbl.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {accent_hex}; "
            f"background-color: {p.surface_alt}; border-radius: 6px; padding: 2px 7px;"
        )
        badges.addWidget(cat_lbl)

        for tag in self.note.tags[:4]:
            tl = QLabel(f"#{tag}")
            tl.setStyleSheet(
                f"font-size: 10px; color: {p.text_muted}; "
                f"background-color: {p.surface_alt}; border-radius: 6px; padding: 2px 6px;"
            )
            badges.addWidget(tl)

        if self.note.reminder_at:
            rem_dt = parse_iso(self.note.reminder_at)
            overdue = rem_dt is not None and rem_dt <= datetime.now() and not self.note.reminder_notified
            badge_color = p.danger if overdue else (p.text_muted if self.note.reminder_notified else p.warning)
            rem_text = format_timestamp(self.note.reminder_at, self._config.date_format)
            rl = QLabel(f"⏰ {rem_text}")
            rl.setStyleSheet(
                f"font-size: 10px; font-weight: 600; color: {badge_color}; "
                f"background-color: {p.surface_alt}; border-radius: 6px; padding: 2px 6px;"
            )
            badges.addWidget(rl)

        badges.addStretch(1)
        outer.addLayout(badges)

        # Footer: Tanggal & jam pencatatan yang jelas
        ts_str = format_timestamp(self.note.created_at, self._config.date_format, with_seconds=True)
        meta_parts = [f"🕒 {ts_str}"]
        if self._config.show_relative_time:
            rel = format_relative(self.note.created_at)
            if rel:
                meta_parts.append(rel)
        if self.note.updated_at and self.note.updated_at != self.note.created_at:
            meta_parts.append(f"diubah {format_timestamp(self.note.updated_at, self._config.date_format)}")

        meta_lbl = QLabel("  •  ".join(meta_parts))
        meta_lbl.setStyleSheet(f"font-size: 10px; color: {p.text_muted}; background: transparent;")
        meta_lbl.setToolTip(
            f"Dicatat: {format_timestamp(self.note.created_at, self._config.date_format, with_seconds=True)}\n"
            f"Diubah: {format_timestamp(self.note.updated_at, self._config.date_format, with_seconds=True)}"
        )
        outer.addWidget(meta_lbl)


class ToastBar(QFrame):
    """Notifikasi mini di dalam panel dengan opsi Undo."""

    action_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ToastBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 8, 6)
        layout.setSpacing(8)

        self._label = QLabel("")
        self._label.setObjectName("ToastLabel")
        self._label.setWordWrap(True)
        self._action_btn = QPushButton("Urungkan")
        self._action_btn.setObjectName("PrimaryBtn")
        self._action_btn.setFixedHeight(26)
        self._action_btn.clicked.connect(self.action_clicked.emit)

        layout.addWidget(self._label, 1)
        layout.addWidget(self._action_btn)
        self.hide()

    def show_message(self, text: str, action_text: str | None = None) -> None:
        self._label.setText(text)
        if action_text:
            self._action_btn.setText(action_text)
            self._action_btn.show()
        else:
            self._action_btn.hide()
        self.show()


class ReminderDialog(QDialog):
    """Dialog atur pengingat untuk catatan."""

    def __init__(self, note: Note, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Atur Pengingat")
        self.setModal(True)
        self.setMinimumWidth(320)
        self.selected_reminder: str | None = note.reminder_at
        self.cleared = False

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        info = QLabel(f"Pengingat untuk:\n<b>{note.display_title()}</b>")
        info.setWordWrap(True)
        layout.addWidget(info)

        presets = QHBoxLayout()
        presets.setSpacing(6)
        for label, delta in (("+10 mnt", timedelta(minutes=10)), ("+30 mnt", timedelta(minutes=30)), ("+1 jam", timedelta(hours=1))):
            btn = QPushButton(label)
            btn.clicked.connect(lambda _c=False, d=delta: self._apply_preset(d))
            presets.addWidget(btn)
        tomorrow_btn = QPushButton("Besok 08:00")
        tomorrow_btn.clicked.connect(self._apply_tomorrow)
        presets.addWidget(tomorrow_btn)
        layout.addLayout(presets)

        self._dt_edit = QDateTimeEdit()
        self._dt_edit.setCalendarPopup(True)
        self._dt_edit.setDisplayFormat("dd MMM yyyy, HH:mm")
        existing = parse_iso(note.reminder_at)
        initial = existing if existing and existing > datetime.now() else datetime.now() + timedelta(minutes=30)
        self._dt_edit.setDateTime(QDateTime(initial.year, initial.month, initial.day, initial.hour, initial.minute))
        layout.addWidget(self._dt_edit)

        btns = QHBoxLayout()
        clear_btn = QPushButton("Hapus Pengingat")
        clear_btn.setObjectName("DangerBtn")
        clear_btn.clicked.connect(self._clear)
        if not note.reminder_at:
            clear_btn.setEnabled(False)

        cancel_btn = QPushButton("Batal")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Simpan")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._save)

        btns.addWidget(clear_btn)
        btns.addStretch(1)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def _apply_preset(self, delta: timedelta) -> None:
        target = datetime.now() + delta
        self._dt_edit.setDateTime(QDateTime(target.year, target.month, target.day, target.hour, target.minute))

    def _apply_tomorrow(self) -> None:
        target = (datetime.now() + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
        self._dt_edit.setDateTime(QDateTime(target.year, target.month, target.day, target.hour, target.minute))

    def _clear(self) -> None:
        self.selected_reminder = None
        self.cleared = True
        self.accept()

    def _save(self) -> None:
        qdt = self._dt_edit.dateTime()
        py_dt = datetime(qdt.date().year(), qdt.date().month(), qdt.date().day(), qdt.time().hour(), qdt.time().minute())
        self.selected_reminder = py_dt.astimezone().isoformat(timespec="seconds")
        self.cleared = False
        self.accept()


class EditNoteDialog(QDialog):
    """Dialog lengkap untuk mengedit catatan beserta metadata & timestamp."""

    def __init__(self, note: Note, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.note = note
        self._config = config
        self.setWindowTitle("Edit Catatan")
        self.setModal(True)
        self.setMinimumSize(400, 460)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        ts_info = QLabel(
            f"🕒 Dicatat: <b>{format_timestamp(note.created_at, config.date_format, with_seconds=True)}</b>"
            f"  •  Diubah: {format_timestamp(note.updated_at, config.date_format, with_seconds=True)}"
        )
        ts_info.setWordWrap(True)
        ts_info.setStyleSheet(f"font-size: 11px; color: {get_palette(config.theme).text_muted};")
        layout.addWidget(ts_info)

        self._title = QLineEdit(note.title)
        self._title.setPlaceholderText("Judul catatan (opsional)")
        layout.addWidget(self._title)

        if note.note_type == "checklist":
            self._text_editor = None
            self._checklist_editor = ChecklistEditor()
            self._checklist_editor.set_items(note.checklist_items())
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(self._checklist_editor)
            layout.addWidget(scroll, 1)
        else:
            self._checklist_editor = None
            self._text_editor = CtrlEnterTextEdit()
            self._text_editor.setPlainText(note.content)
            self._text_editor.submitted.connect(self._save)
            layout.addWidget(self._text_editor, 1)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self._category = QComboBox()
        self._category.addItems(config.categories)
        if note.category in config.categories:
            self._category.setCurrentText(note.category)
        else:
            self._category.addItem(note.category)
            self._category.setCurrentText(note.category)

        self._tags = QLineEdit(" ".join(f"#{t}" for t in note.tags))
        self._tags.setPlaceholderText("#tag1 #tag2")
        meta_row.addWidget(self._category)
        meta_row.addWidget(self._tags, 1)
        layout.addLayout(meta_row)

        color_row = QHBoxLayout()
        color_row.addWidget(QLabel("Warna:"))
        self._color_picker = ColorDotPicker(theme=config.theme, selected=note.color)
        color_row.addWidget(self._color_picker)
        color_row.addStretch(1)
        self._pinned = QCheckBox("Sematkan")
        self._pinned.setChecked(note.pinned)
        color_row.addWidget(self._pinned)
        layout.addLayout(color_row)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Batal")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Simpan Perubahan")
        save.setObjectName("PrimaryBtn")
        save.clicked.connect(self._save)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _save(self) -> None:
        self.note.title = self._title.text().strip()
        if self._checklist_editor is not None:
            self.note.set_checklist_items(self._checklist_editor.get_items())
        elif self._text_editor is not None:
            self.note.content = self._text_editor.toPlainText()
        self.note.category = self._category.currentText().strip() or "Umum"
        self.note.tags = parse_tags(self._tags.text())
        self.note.color = self._color_picker.color()
        self.note.pinned = self._pinned.isChecked()
        self.accept()


def get_autostart_desktop_path() -> Path:
    return Path.home() / ".config" / "autostart" / "quick-note.desktop"


class SettingsDialog(QDialog):
    """Dialog pengaturan lengkap aplikasi Quick Note."""

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._original = config
        self.updated_config = AppConfig(**config.__dict__)
        self.setWindowTitle("Pengaturan Quick Note")
        self.setModal(True)
        self.setMinimumWidth(390)

        root = QVBoxLayout(self)
        root.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self._side = QComboBox()
        self._side.addItem("Sisi Kanan Layar", "right")
        self._side.addItem("Sisi Kiri Layar", "left")
        self._side.setCurrentIndex(0 if config.side == "right" else 1)
        form.addRow("Posisi Pop-up:", self._side)

        self._theme = QComboBox()
        self._theme.addItem("Gelap (Dark)", "dark")
        self._theme.addItem("Terang (Light)", "light")
        self._theme.setCurrentIndex(0 if config.theme == "dark" else 1)
        form.addRow("Tema Tampilan:", self._theme)

        self._width = QSpinBox()
        self._width.setRange(320, 680)
        self._width.setSingleStep(10)
        self._width.setSuffix(" px")
        self._width.setValue(config.panel_width)
        form.addRow("Lebar Panel:", self._width)

        self._height_ratio = QDoubleSpinBox()
        self._height_ratio.setRange(0.55, 0.98)
        self._height_ratio.setSingleStep(0.05)
        self._height_ratio.setValue(config.panel_height_ratio)
        form.addRow("Rasio Tinggi Layar:", self._height_ratio)

        op_wrap = QHBoxLayout()
        self._opacity = QSlider(Qt.Orientation.Horizontal)
        self._opacity.setRange(65, 100)
        self._opacity.setValue(int(config.opacity * 100))
        self._opacity_lbl = QLabel(f"{int(config.opacity * 100)}%")
        self._opacity_lbl.setMinimumWidth(38)
        self._opacity.valueChanged.connect(lambda v: self._opacity_lbl.setText(f"{v}%"))
        op_wrap.addWidget(self._opacity, 1)
        op_wrap.addWidget(self._opacity_lbl)
        form.addRow("Transparansi:", op_wrap)

        self._date_fmt = QComboBox()
        self._date_fmt.addItem("Indonesia (29 Des 2026, 23:01)", "id")
        self._date_fmt.addItem("ISO (2026-12-29 23:01)", "iso")
        self._date_fmt.setCurrentIndex(0 if config.date_format == "id" else 1)
        form.addRow("Format Tanggal:", self._date_fmt)

        self._categories = QLineEdit(", ".join(config.categories))
        form.addRow("Kategori:", self._categories)

        root.addLayout(form)

        self._always_on_top = QCheckBox("Selalu di atas jendela lain (Always on Top)")
        self._always_on_top.setChecked(config.always_on_top)
        root.addWidget(self._always_on_top)

        self._show_handle = QCheckBox("Tampilkan tab pegangan di tepi layar saat disembunyikan")
        self._show_handle.setChecked(config.show_edge_handle)
        root.addWidget(self._show_handle)

        self._auto_hide = QCheckBox("Otomatis sembunyikan saat klik di luar jendela")
        self._auto_hide.setChecked(config.auto_hide_on_blur)
        root.addWidget(self._auto_hide)

        self._rel_time = QCheckBox("Tampilkan waktu relatif (mis. 5 mnt lalu, Kemarin)")
        self._rel_time.setChecked(config.show_relative_time)
        root.addWidget(self._rel_time)

        self._sound = QCheckBox("Bunyi halus saat pengingat tiba")
        self._sound.setChecked(config.sound_on_reminder)
        root.addWidget(self._sound)

        self._autostart = QCheckBox("Jalankan otomatis saat login desktop")
        self._autostart.setChecked(get_autostart_desktop_path().exists())
        root.addWidget(self._autostart)

        shortcut_hint = QLabel(
            "💡 <b>Tips Shortcut Global GNOME:</b> Buka <i>Settings → Keyboard → Custom Shortcuts</i>, "
            "lalu tambahkan perintah <code>/home/fauzan/projects/aplikasi/quick-note/run.sh --toggle</code> "
            "dengan tombol favorit Anda (mis. <b>Super+Shift+N</b>)."
        )
        shortcut_hint.setWordWrap(True)
        p = get_palette(config.theme)
        shortcut_hint.setStyleSheet(
            f"font-size: 11px; color: {p.text_secondary}; background-color: {p.surface_alt}; "
            f"border: 1px solid {p.border}; border-radius: 8px; padding: 8px;"
        )
        root.addWidget(shortcut_hint)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Batal")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Simpan")
        save.setObjectName("PrimaryBtn")
        save.clicked.connect(self._save)
        btns.addWidget(cancel)
        btns.addWidget(save)
        root.addLayout(btns)

    def autostart_enabled(self) -> bool:
        return self._autostart.isChecked()

    def _save(self) -> None:
        cats = [c.strip() for c in self._categories.text().split(",") if c.strip()]
        self.updated_config = AppConfig(
            side=str(self._side.currentData()),
            theme=str(self._theme.currentData()),
            panel_width=self._width.value(),
            panel_height_ratio=self._height_ratio.value(),
            opacity=self._opacity.value() / 100.0,
            always_on_top=self._always_on_top.isChecked(),
            show_edge_handle=self._show_handle.isChecked(),
            auto_hide_on_blur=self._auto_hide.isChecked(),
            handle_vertical_ratio=self._original.handle_vertical_ratio,
            date_format=str(self._date_fmt.currentData()),
            show_relative_time=self._rel_time.isChecked(),
            default_category=cats[0] if cats else "Umum",
            start_minimized=self._original.start_minimized,
            sound_on_reminder=self._sound.isChecked(),
            categories=cats or ["Umum", "Ide", "Tugas", "Belajar", "Penting"],
        ).sanitize()
        self.accept()
