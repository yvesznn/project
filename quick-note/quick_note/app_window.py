"""Jendela utama Quick Note berupa pop-up slide-out di sisi layar."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QTimer,
    Qt,
)
from PySide6.QtGui import QAction, QCloseEvent, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME
from .config import AppConfig, load_config, save_config
from .db import ChecklistItem, Note, NoteStore, parse_tags
from .handle import EdgeHandle
from .notifications import (
    copy_text_to_clipboard,
    get_icon_path,
    send_desktop_notification,
)
from .theme import build_stylesheet, get_palette
from .time_utils import (
    format_group_header,
    format_live_date,
    format_live_time,
    format_timestamp,
)
from .widgets import (
    ChecklistEditor,
    ColorDotPicker,
    CtrlEnterTextEdit,
    EditNoteDialog,
    NoteCard,
    ReminderDialog,
    SettingsDialog,
    ToastBar,
    get_autostart_desktop_path,
)


class QuickNoteWindow(QWidget):
    """Panel pop-up Quick Note di tepi kanan/kiri layar."""

    SCREEN_MARGIN = 10

    def __init__(
        self,
        store: NoteStore | None = None,
        config: AppConfig | None = None,
    ) -> None:
        super().__init__()
        self.config: AppConfig = config or load_config()
        self.store: NoteStore = store or NoteStore()
        self.store.seed_welcome_notes_if_empty()

        self._scope = "all"
        self._note_mode = "text"  # "text" | "checklist"
        self._pending_reminder: str | None = None
        self._undo_note: Note | None = None
        self._undo_mode: str = ""  # "delete" | "archive"
        self._is_animating = False
        self._quitting = False
        self._anim: QPropertyAnimation | None = None

        self._setup_window_flags()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(APP_NAME)
        icon_path = get_icon_path()
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._build_ui()
        self._build_shortcuts()
        self._setup_handle()
        self._setup_tray()
        self._setup_timers()

        self.apply_theme()
        self._reposition_panel(hidden=False)
        self.refresh_clock()
        self.refresh_notes()

    # ── Setup ──────────────────────────────────────────────────────────────

    def _setup_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if self.config.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setWindowOpacity(self.config.opacity)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self._root = QFrame()
        self._root.setObjectName("PanelRoot")
        outer.addWidget(self._root)

        main_layout = QVBoxLayout(self._root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Header dengan jam & tanggal live ──
        header = QFrame()
        header.setObjectName("HeaderBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 10, 10, 10)
        header_layout.setSpacing(6)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        app_lbl = QLabel(f"🗒  {APP_NAME}")
        app_lbl.setObjectName("AppTitle")
        self._date_lbl = QLabel("")
        self._date_lbl.setObjectName("DateLabel")
        title_col.addWidget(app_lbl)
        title_col.addWidget(self._date_lbl)
        header_layout.addLayout(title_col, 1)

        self._clock_lbl = QLabel("00:00:00")
        self._clock_lbl.setObjectName("ClockLabel")
        self._clock_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header_layout.addWidget(self._clock_lbl)

        self._pin_btn = QPushButton("📌")
        self._pin_btn.setObjectName("IconBtn")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setChecked(self.config.always_on_top)
        self._pin_btn.setFixedSize(30, 30)
        self._pin_btn.setToolTip("Selalu di atas (Always on Top)")
        self._pin_btn.clicked.connect(self._toggle_always_on_top)
        header_layout.addWidget(self._pin_btn)

        self._theme_btn = QPushButton("☀" if self.config.theme == "dark" else "☾")
        self._theme_btn.setObjectName("IconBtn")
        self._theme_btn.setFixedSize(30, 30)
        self._theme_btn.setToolTip("Ganti tema Gelap / Terang")
        self._theme_btn.clicked.connect(self._toggle_theme)
        header_layout.addWidget(self._theme_btn)

        self._menu_btn = QPushButton("⋮")
        self._menu_btn.setObjectName("IconBtn")
        self._menu_btn.setFixedSize(28, 30)
        self._menu_btn.setToolTip("Menu lainnya (Ekspor, Backup, Pengaturan)")
        self._menu_btn.clicked.connect(self._open_more_menu)
        header_layout.addWidget(self._menu_btn)

        self._hide_btn = QPushButton("›" if self.config.side == "right" else "‹")
        self._hide_btn.setObjectName("IconBtn")
        self._hide_btn.setFixedSize(30, 30)
        self._hide_btn.setToolTip("Sembunyikan ke tepi layar (Esc)")
        self._hide_btn.clicked.connect(self.hide_popup)
        header_layout.addWidget(self._hide_btn)

        main_layout.addWidget(header)

        # ── Body area ──
        body = QVBoxLayout()
        body.setContentsMargins(12, 10, 12, 8)
        body.setSpacing(8)
        main_layout.addLayout(body, 1)

        # Quick composer card
        composer = QFrame()
        composer.setObjectName("ComposerCard")
        comp_layout = QVBoxLayout(composer)
        comp_layout.setContentsMargins(10, 9, 10, 9)
        comp_layout.setSpacing(7)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self._mode_text_btn = QPushButton("Catatan")
        self._mode_text_btn.setObjectName("ModeBtn")
        self._mode_text_btn.setCheckable(True)
        self._mode_text_btn.setChecked(True)
        self._mode_text_btn.clicked.connect(lambda: self._set_composer_mode("text"))

        self._mode_check_btn = QPushButton("☑ Checklist")
        self._mode_check_btn.setObjectName("ModeBtn")
        self._mode_check_btn.setCheckable(True)
        self._mode_check_btn.clicked.connect(lambda: self._set_composer_mode("checklist"))

        mode_row.addWidget(self._mode_text_btn)
        mode_row.addWidget(self._mode_check_btn)
        mode_row.addStretch(1)

        self._stamp_preview = QLabel("")
        self._stamp_preview.setObjectName("FooterText")
        mode_row.addWidget(self._stamp_preview)
        comp_layout.addLayout(mode_row)

        self._title_input = QLineEdit()
        self._title_input.setPlaceholderText("Judul singkat (opsional)")
        comp_layout.addWidget(self._title_input)

        self._editor_stack = QStackedWidget()
        self._content_input = CtrlEnterTextEdit()
        self._content_input.setPlaceholderText("Tulis catatan cepat di sini… (Ctrl+Enter untuk simpan)")
        self._content_input.setFixedHeight(78)
        self._content_input.submitted.connect(self.save_new_note)
        self._editor_stack.addWidget(self._content_input)

        self._checklist_editor = ChecklistEditor()
        self._checklist_editor.setMaximumHeight(132)
        self._editor_stack.addWidget(self._checklist_editor)
        self._editor_stack.setFixedHeight(78)
        comp_layout.addWidget(self._editor_stack)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        self._category_combo = QComboBox()
        self._category_combo.addItems(self.config.categories)
        self._category_combo.setMinimumWidth(92)
        self._tags_input = QLineEdit()
        self._tags_input.setPlaceholderText("#tag1 #tag2")
        meta_row.addWidget(self._category_combo)
        meta_row.addWidget(self._tags_input, 1)
        comp_layout.addLayout(meta_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        self._color_picker = ColorDotPicker(theme=self.config.theme, selected="blue")
        action_row.addWidget(self._color_picker)
        action_row.addStretch(1)

        self._rem_btn = QPushButton("⏰")
        self._rem_btn.setObjectName("IconBtn")
        self._rem_btn.setFixedHeight(30)
        self._rem_btn.setToolTip("Tambahkan pengingat untuk catatan baru ini")
        self._rem_btn.clicked.connect(self._pick_composer_reminder)
        action_row.addWidget(self._rem_btn)

        self._save_btn = QPushButton("Simpan")
        self._save_btn.setObjectName("PrimaryBtn")
        self._save_btn.setFixedHeight(30)
        self._save_btn.setToolTip("Simpan catatan (Ctrl+Enter)")
        self._save_btn.clicked.connect(self.save_new_note)
        action_row.addWidget(self._save_btn)
        comp_layout.addLayout(action_row)

        body.addWidget(composer)

        # Toast bar (untuk Undo hapus / info cepat)
        self._toast = ToastBar()
        self._toast.action_clicked.connect(self._perform_undo)
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._hide_toast)
        body.addWidget(self._toast)

        # Search + filter category row
        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("🔍 Cari catatan, #tag, tanggal…")
        self._search_input.setClearButtonEnabled(True)
        self._search_input.textChanged.connect(self.refresh_notes)
        search_row.addWidget(self._search_input, 1)

        self._cat_filter = QComboBox()
        self._cat_filter.addItem("Semua")
        self._cat_filter.addItems(self.config.categories)
        self._cat_filter.setMaximumWidth(104)
        self._cat_filter.currentTextChanged.connect(self.refresh_notes)
        search_row.addWidget(self._cat_filter)
        body.addLayout(search_row)

        # Scope filter chips
        chip_row = QHBoxLayout()
        chip_row.setSpacing(5)
        self._scope_btns: dict[str, QPushButton] = {}
        for key, label in (
            ("all", "Semua"),
            ("today", "Hari Ini"),
            ("pinned", "Disematkan"),
            ("reminders", "Pengingat"),
            ("archived", "Arsip"),
        ):
            btn = QPushButton(label)
            btn.setObjectName("FilterChip")
            btn.setCheckable(True)
            btn.setChecked(key == "all")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self._set_scope(k))
            self._scope_btns[key] = btn
            chip_row.addWidget(btn)
        chip_row.addStretch(1)
        body.addLayout(chip_row)

        # Scrollable note list
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list_container = QWidget()
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 2, 4, 4)
        self._list_layout.setSpacing(8)
        self._scroll.setWidget(self._list_container)
        body.addWidget(self._scroll, 1)

        # Footer statistik
        footer = QFrame()
        footer.setObjectName("FooterBar")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(14, 7, 14, 7)
        footer_layout.setSpacing(10)
        self._stats_lbl = QLabel("")
        self._stats_lbl.setObjectName("FooterText")
        footer_layout.addWidget(self._stats_lbl, 1)

        side_hint = QLabel("Ctrl+↵ simpan • Esc")
        side_hint.setObjectName("FooterText")
        footer_layout.addWidget(side_hint)
        main_layout.addWidget(footer)

    def _build_shortcuts(self) -> None:
        QShortcut(QKeySequence("Escape"), self, activated=self._on_escape)
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.focus_composer)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self._search_input.setFocus())
        QShortcut(QKeySequence("Ctrl+,"), self, activated=self.open_settings)
        QShortcut(QKeySequence("Ctrl+Q"), self, activated=self.quit_app)

    def _setup_handle(self) -> None:
        self.handle = EdgeHandle(side=self.config.side, theme=self.config.theme)
        self.handle.set_appearance(
            side=self.config.side,
            theme=self.config.theme,
            vertical_ratio=self.config.handle_vertical_ratio,
        )
        self.handle.clicked.connect(self.show_popup)
        self.handle.vertical_ratio_changed.connect(self._on_handle_moved)

    def _setup_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon_path = get_icon_path()
        icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
        tray = QSystemTrayIcon(icon, self)
        tray.setToolTip(APP_NAME)
        menu = QMenu()
        act_toggle = QAction("Buka / Sembunyikan Pop-up", self)
        act_toggle.triggered.connect(self.toggle_popup)
        act_new = QAction("Catatan Baru", self)
        act_new.triggered.connect(self.show_and_focus_new)
        act_settings = QAction("Pengaturan…", self)
        act_settings.triggered.connect(self.open_settings)
        act_quit = QAction("Keluar", self)
        act_quit.triggered.connect(self.quit_app)
        menu.addAction(act_toggle)
        menu.addAction(act_new)
        menu.addSeparator()
        menu.addAction(act_settings)
        menu.addAction(act_quit)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self.tray = tray

    def _setup_timers(self) -> None:
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self.refresh_clock)
        self._clock_timer.start(1000)

        self._reminder_timer = QTimer(self)
        self._reminder_timer.timeout.connect(self.check_reminders)
        self._reminder_timer.start(15_000)

        self._relative_timer = QTimer(self)
        self._relative_timer.timeout.connect(self.refresh_notes)
        self._relative_timer.start(60_000)

    # ── Positioning & Slide Animation ──────────────────────────────────────

    def _panel_target_pos(self) -> tuple[QPoint, QPoint, int, int]:
        """Kembalikan (pos_terlihat, pos_tersembunyi, lebar, tinggi)."""
        screen = QApplication.primaryScreen()
        if screen is None:
            w, h = self.config.panel_width, 680
            return QPoint(100, 60), QPoint(100 + w, 60), w, h
        geo = screen.availableGeometry()
        w = min(self.config.panel_width, geo.width() - 24)
        h = int(geo.height() * self.config.panel_height_ratio)
        h = max(480, min(geo.height() - self.SCREEN_MARGIN * 2, h))
        y = geo.top() + (geo.height() - h) // 2
        if self.config.side == "right":
            shown_x = geo.right() - w - self.SCREEN_MARGIN + 1
            hidden_x = geo.right() + 12
        else:
            shown_x = geo.left() + self.SCREEN_MARGIN
            hidden_x = geo.left() - w - 12
        return QPoint(shown_x, y), QPoint(hidden_x, y), w, h

    def _reposition_panel(self, hidden: bool = False) -> None:
        shown_pt, hidden_pt, w, h = self._panel_target_pos()
        self.resize(w, h)
        self.move(hidden_pt if hidden else shown_pt)

    def show_popup(self, animate: bool = True) -> None:
        self.handle.hide()
        shown_pt, hidden_pt, w, h = self._panel_target_pos()
        self.resize(w, h)
        self.refresh_clock()
        self.refresh_notes()

        if not animate or not self.isVisible():
            self.move(hidden_pt if animate else shown_pt)
            self.show()
        self.raise_()
        self.activateWindow()

        if animate:
            self._animate_move(self.pos(), shown_pt, on_finished=self.focus_composer)
        else:
            self.focus_composer()

    def hide_popup(self, animate: bool = True) -> None:
        if not self.isVisible():
            if self.config.show_edge_handle:
                self.handle.reposition()
                self.handle.show()
            return
        _shown_pt, hidden_pt, _w, _h = self._panel_target_pos()

        def finish() -> None:
            self.hide()
            if self.config.show_edge_handle and not self._quitting:
                self.handle.reposition()
                self.handle.show()

        if animate:
            self._animate_move(self.pos(), hidden_pt, on_finished=finish)
        else:
            finish()

    def toggle_popup(self) -> None:
        if self.isVisible():
            self.hide_popup()
        else:
            self.show_popup()

    def show_and_focus_new(self) -> None:
        self.show_popup()
        self.focus_composer()

    def _animate_move(self, start: QPoint, end: QPoint, on_finished=None) -> None:
        if self._anim is not None:
            self._anim.stop()
        self._is_animating = True
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(190)
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _done() -> None:
            self._is_animating = False
            if on_finished:
                on_finished()

        anim.finished.connect(_done)
        self._anim = anim
        anim.start()

    # ── Theme & Config ─────────────────────────────────────────────────────

    def apply_theme(self) -> None:
        p = get_palette(self.config.theme)
        self.setStyleSheet(build_stylesheet(p))
        self._color_picker.set_theme(self.config.theme)
        self._theme_btn.setText("☀" if self.config.theme == "dark" else "☾")
        self._hide_btn.setText("›" if self.config.side == "right" else "‹")
        self._pin_btn.setChecked(self.config.always_on_top)
        self.setWindowOpacity(self.config.opacity)
        self.handle.set_appearance(
            side=self.config.side,
            theme=self.config.theme,
            vertical_ratio=self.config.handle_vertical_ratio,
        )

    def _sync_category_combos(self) -> None:
        current_comp = self._category_combo.currentText()
        self._category_combo.clear()
        self._category_combo.addItems(self.config.categories)
        if current_comp in self.config.categories:
            self._category_combo.setCurrentText(current_comp)

        current_filter = self._cat_filter.currentText()
        self._cat_filter.blockSignals(True)
        self._cat_filter.clear()
        self._cat_filter.addItem("Semua")
        self._cat_filter.addItems(self.config.categories)
        idx = self._cat_filter.findText(current_filter)
        self._cat_filter.setCurrentIndex(idx if idx >= 0 else 0)
        self._cat_filter.blockSignals(False)

    def _toggle_theme(self) -> None:
        self.config.theme = "light" if self.config.theme == "dark" else "dark"
        save_config(self.config)
        self.apply_theme()
        self.refresh_notes()

    def _toggle_always_on_top(self) -> None:
        self.config.always_on_top = self._pin_btn.isChecked()
        save_config(self.config)
        was_visible = self.isVisible()
        self._setup_window_flags()
        if was_visible:
            self.show()
            self.raise_()
            self.activateWindow()
        self._show_toast(
            "Pop-up selalu di atas aktif." if self.config.always_on_top else "Mode selalu di atas dimatikan."
        )

    def _on_handle_moved(self, ratio: float) -> None:
        self.config.handle_vertical_ratio = ratio
        save_config(self.config)

    # ── Clock & Notes ──────────────────────────────────────────────────────

    def refresh_clock(self) -> None:
        now = datetime.now()
        self._clock_lbl.setText(format_live_time(now))
        self._date_lbl.setText(format_live_date(now, self.config.date_format))
        stamp_short = format_timestamp(now.astimezone().isoformat(timespec="seconds"), self.config.date_format)
        self._stamp_preview.setText(f"🕒 {stamp_short}")

    def focus_composer(self) -> None:
        if self._note_mode == "checklist":
            self._title_input.setFocus()
        else:
            self._content_input.setFocus()

    def _set_composer_mode(self, mode: str) -> None:
        self._note_mode = "checklist" if mode == "checklist" else "text"
        self._mode_text_btn.setChecked(self._note_mode == "text")
        self._mode_check_btn.setChecked(self._note_mode == "checklist")
        if self._note_mode == "checklist":
            self._editor_stack.setCurrentIndex(1)
            self._editor_stack.setFixedHeight(128)
        else:
            self._editor_stack.setCurrentIndex(0)
            self._editor_stack.setFixedHeight(78)

    def _pick_composer_reminder(self) -> None:
        dummy = Note(
            title=self._title_input.text().strip() or "Catatan baru",
            reminder_at=self._pending_reminder,
        )
        dlg = ReminderDialog(dummy, self)
        if dlg.exec():
            self._pending_reminder = dlg.selected_reminder
            if self._pending_reminder:
                self._rem_btn.setText("⏰✓")
                self._rem_btn.setToolTip(
                    f"Pengingat: {format_timestamp(self._pending_reminder, self.config.date_format)}"
                )
            else:
                self._rem_btn.setText("⏰")
                self._rem_btn.setToolTip("Tambahkan pengingat untuk catatan baru ini")

    def save_new_note(self) -> Note | None:
        title = self._title_input.text().strip()
        category = self._category_combo.currentText().strip() or "Umum"
        tags = parse_tags(self._tags_input.text())
        color = self._color_picker.color()

        if self._note_mode == "checklist":
            items = self._checklist_editor.get_items()
            if not items and not title:
                self._show_toast("Tambahkan minimal 1 item checklist terlebih dahulu.")
                return None
            note = self.store.create(
                title=title,
                content="",
                note_type="checklist",
                category=category,
                tags=tags,
                color=color,
                reminder_at=self._pending_reminder,
            )
            note.set_checklist_items(items)
            self.store.update(note, touch_updated=False)
            self._checklist_editor.clear()
        else:
            content = self._content_input.toPlainText().strip()
            if not content and not title:
                self._show_toast("Tulis isi atau judul catatan terlebih dahulu.")
                return None
            note = self.store.create(
                title=title,
                content=content,
                note_type="text",
                category=category,
                tags=tags,
                color=color,
                reminder_at=self._pending_reminder,
            )
            self._content_input.clear()

        self._title_input.clear()
        self._tags_input.clear()
        self._pending_reminder = None
        self._rem_btn.setText("⏰")
        self._rem_btn.setToolTip("Tambahkan pengingat untuk catatan baru ini")

        self.refresh_notes()
        ts = format_timestamp(note.created_at, self.config.date_format, with_seconds=True)
        self._show_toast(f"Tersimpan pada {ts}")
        return note

    def _set_scope(self, scope: str) -> None:
        self._scope = scope
        for key, btn in self._scope_btns.items():
            btn.setChecked(key == scope)
        self.refresh_notes()

    def refresh_notes(self) -> None:
        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

        search = self._search_input.text()
        cat = self._cat_filter.currentText()
        notes = self.store.list_notes(
            search=search,
            scope=self._scope,
            category="" if cat == "Semua" else cat,
        )

        p = get_palette(self.config.theme)
        if not notes:
            empty_box = QWidget()
            el = QVBoxLayout(empty_box)
            el.setContentsMargins(16, 36, 16, 36)
            el.setSpacing(4)
            icon_lbl = QLabel("🗒")
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_lbl.setStyleSheet("font-size: 32px; background: transparent;")
            title_lbl = QLabel("Belum ada catatan di sini")
            title_lbl.setObjectName("EmptyTitle")
            title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint_lbl = QLabel(
                "Coba ubah filter pencarian." if search.strip() else "Mulai menulis di kolom atas lalu tekan Ctrl+Enter."
            )
            hint_lbl.setObjectName("EmptyHint")
            hint_lbl.setWordWrap(True)
            hint_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            el.addWidget(icon_lbl)
            el.addWidget(title_lbl)
            el.addWidget(hint_lbl)
            self._list_layout.addWidget(empty_box)
        else:
            last_group: str | None = None
            for note in notes:
                if note.pinned and self._scope != "archived":
                    group = "📌 Disematkan"
                else:
                    group = format_group_header(note.created_at)
                if group != last_group:
                    gh = QLabel(group)
                    gh.setObjectName("GroupHeader")
                    self._list_layout.addWidget(gh)
                    last_group = group

                card = NoteCard(note, self.config)
                card.pin_clicked.connect(self._toggle_pin_note)
                card.edit_clicked.connect(self._edit_note)
                card.delete_clicked.connect(self._delete_note)
                card.copy_clicked.connect(self._copy_note)
                card.archive_clicked.connect(self._toggle_archive_note)
                card.reminder_clicked.connect(self._set_note_reminder)
                card.checklist_toggled.connect(self._toggle_checklist_item)
                self._list_layout.addWidget(card)

        self._list_layout.addStretch(1)

        st = self.store.stats()
        parts = [f"{st['total']} catatan", f"{st['today']} hari ini"]
        if st["tasks_total"] > 0:
            parts.append(f"{st['tasks_done']}/{st['tasks_total']} checklist")
        if st["reminders"] > 0:
            parts.append(f"{st['reminders']} pengingat")
        self._stats_lbl.setText("  •  ".join(parts))
        self._stats_lbl.setStyleSheet(f"font-size: 11px; color: {p.text_muted};")
        self.handle.set_badge_count(st["reminders"])

    # ── Note Actions ───────────────────────────────────────────────────────

    def _toggle_pin_note(self, note_id: int) -> None:
        note = self.store.get(note_id)
        if not note:
            return
        note.pinned = not note.pinned
        self.store.update(note, touch_updated=False)
        self.refresh_notes()

    def _edit_note(self, note_id: int) -> None:
        note = self.store.get(note_id)
        if not note:
            return
        dlg = EditNoteDialog(note, self.config, self)
        if dlg.exec():
            self.store.update(dlg.note, touch_updated=True)
            self.refresh_notes()
            self._show_toast("Catatan diperbarui.")

    def _delete_note(self, note_id: int) -> None:
        removed = self.store.delete(note_id)
        if not removed:
            return
        self._undo_note = removed
        self._undo_mode = "delete"
        self.refresh_notes()
        self._show_toast(f"Dihapus: {removed.display_title()[:30]}", action_text="Urungkan", duration_ms=6500)

    def _toggle_archive_note(self, note_id: int) -> None:
        note = self.store.get(note_id)
        if not note:
            return
        note.archived = not note.archived
        self.store.update(note, touch_updated=True)
        self._undo_note = note
        self._undo_mode = "archive"
        self.refresh_notes()
        msg = "Catatan diarsipkan." if note.archived else "Catatan dipulihkan."
        self._show_toast(msg, action_text="Urungkan", duration_ms=5500)

    def _perform_undo(self) -> None:
        if self._undo_note is None:
            return
        if self._undo_mode == "delete":
            self.store.restore(self._undo_note)
        elif self._undo_mode == "archive" and self._undo_note.id is not None:
            existing = self.store.get(self._undo_note.id)
            if existing:
                existing.archived = not existing.archived
                self.store.update(existing, touch_updated=False)
        self._undo_note = None
        self._undo_mode = ""
        self._hide_toast()
        self.refresh_notes()

    def _copy_note(self, note_id: int) -> None:
        note = self.store.get(note_id)
        if not note:
            return
        text = (
            f"{note.plain_text()}\n\n"
            f"— Dicatat {format_timestamp(note.created_at, self.config.date_format, with_seconds=True)}"
        )
        copy_text_to_clipboard(text)
        self._show_toast("Catatan disalin ke clipboard.")

    def _set_note_reminder(self, note_id: int) -> None:
        note = self.store.get(note_id)
        if not note:
            return
        dlg = ReminderDialog(note, self)
        if dlg.exec():
            note.reminder_at = dlg.selected_reminder
            note.reminder_notified = False
            self.store.update(note, touch_updated=False)
            self.refresh_notes()
            if dlg.cleared:
                self._show_toast("Pengingat dihapus.")
            else:
                self._show_toast(
                    f"Pengingat diatur: {format_timestamp(note.reminder_at, self.config.date_format)}"
                )

    def _toggle_checklist_item(self, note_id: int, item_idx: int, done: bool) -> None:
        note = self.store.get(note_id)
        if not note or note.note_type != "checklist":
            return
        items = note.checklist_items()
        if 0 <= item_idx < len(items):
            items[item_idx].done = done
            note.set_checklist_items(items)
            self.store.update(note, touch_updated=True)
            self.refresh_notes()

    # ── Reminders ──────────────────────────────────────────────────────────

    def check_reminders(self) -> None:
        due = self.store.get_due_reminders()
        if not due:
            return
        for note in due:
            self.store.mark_reminder_notified(note.id or 0)
            body = f"{note.display_title()} (dicatat {format_timestamp(note.created_at, self.config.date_format)})"
            send_desktop_notification("Pengingat Quick Note", body, tray=self.tray, urgency="normal")
            if self.config.sound_on_reminder:
                QApplication.beep()
            self._show_toast(f"⏰ Pengingat: {note.display_title()[:35]}", duration_ms=9000)
        if not self.isVisible():
            self.show_popup(animate=True)
        self.refresh_notes()

    # ── Menu, Export/Import, Settings ──────────────────────────────────────

    def _open_more_menu(self) -> None:
        menu = QMenu(self)
        act_flip = menu.addAction(
            "Pindahkan ke Sisi Kiri" if self.config.side == "right" else "Pindahkan ke Sisi Kanan"
        )
        act_flip.triggered.connect(self._flip_side)

        menu.addSeparator()
        act_md = menu.addAction("Ekspor ke Markdown (.md)…")
        act_md.triggered.connect(self._export_markdown)
        act_txt = menu.addAction("Ekspor ke Teks (.txt)…")
        act_txt.triggered.connect(self._export_text)
        act_json_out = menu.addAction("Backup JSON (.json)…")
        act_json_out.triggered.connect(self._export_json)
        act_json_in = menu.addAction("Impor Backup JSON…")
        act_json_in.triggered.connect(self._import_json)

        menu.addSeparator()
        act_settings = menu.addAction("Pengaturan… (Ctrl+,)")
        act_settings.triggered.connect(self.open_settings)
        act_quit = menu.addAction("Keluar (Ctrl+Q)")
        act_quit.triggered.connect(self.quit_app)

        menu.exec(self._menu_btn.mapToGlobal(QPoint(0, self._menu_btn.height())))

    def _flip_side(self) -> None:
        self.config.side = "left" if self.config.side == "right" else "right"
        save_config(self.config)
        self.apply_theme()
        self._reposition_panel(hidden=False)
        self._show_toast(f"Pop-up dipindahkan ke sisi {'kanan' if self.config.side == 'right' else 'kiri'}.")

    def _export_markdown(self) -> None:
        default_name = f"quick-note-{datetime.now().strftime('%Y%m%d')}.md"
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor Markdown", str(Path.home() / default_name), "Markdown (*.md)")
        if not path:
            return
        Path(path).write_text(self.store.export_markdown(date_fmt=self.config.date_format), encoding="utf-8")
        self._show_toast(f"Diekspor ke {Path(path).name}")

    def _export_text(self) -> None:
        default_name = f"quick-note-{datetime.now().strftime('%Y%m%d')}.txt"
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor Teks", str(Path.home() / default_name), "Teks (*.txt)")
        if not path:
            return
        Path(path).write_text(self.store.export_text(date_fmt=self.config.date_format), encoding="utf-8")
        self._show_toast(f"Diekspor ke {Path(path).name}")

    def _export_json(self) -> None:
        default_name = f"quick-note-backup-{datetime.now().strftime('%Y%m%d')}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Backup JSON", str(Path.home() / default_name), "JSON (*.json)")
        if not path:
            return
        Path(path).write_text(self.store.export_json(), encoding="utf-8")
        self._show_toast(f"Backup tersimpan: {Path(path).name}")

    def _import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Impor Backup JSON", str(Path.home()), "JSON (*.json)")
        if not path:
            return
        try:
            raw = Path(path).read_text(encoding="utf-8")
            count = self.store.import_json(raw)
            self.refresh_notes()
            self._show_toast(f"{count} catatan berhasil diimpor.")
        except Exception as exc:
            QMessageBox.warning(self, "Gagal Impor", f"Tidak bisa membaca file backup:\n{exc}")

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.config, self)
        if not dlg.exec():
            return
        self.config = dlg.updated_config
        save_config(self.config)
        self._apply_autostart(dlg.autostart_enabled())
        self._sync_category_combos()
        self._setup_window_flags()
        self.apply_theme()
        self._reposition_panel(hidden=False)
        self.show()
        self.raise_()
        self.activateWindow()
        self.refresh_clock()
        self.refresh_notes()
        self._show_toast("Pengaturan disimpan.")

    @staticmethod
    def _apply_autostart(enabled: bool) -> None:
        desktop_path = get_autostart_desktop_path()
        if not enabled:
            if desktop_path.exists():
                desktop_path.unlink(missing_ok=True)
            return
        project_root = Path(__file__).resolve().parent.parent
        run_sh = project_root / "run.sh"
        icon = project_root / "assets" / "icon.svg"
        desktop_path.parent.mkdir(parents=True, exist_ok=True)
        desktop_path.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Quick Note\n"
            "Comment=Pop-up catatan cepat di sisi layar dengan tanggal dan jam otomatis\n"
            f"Exec={run_sh} --minimized\n"
            f"Icon={icon}\n"
            "Terminal=false\n"
            "Categories=Utility;Office;\n"
            "X-GNOME-Autostart-enabled=true\n",
            encoding="utf-8",
        )

    # ── Toast & Events ─────────────────────────────────────────────────────

    def _show_toast(self, text: str, action_text: str | None = None, duration_ms: int = 3200) -> None:
        self._toast.show_message(text, action_text)
        self._toast_timer.start(duration_ms)

    def _hide_toast(self) -> None:
        self._toast.hide()

    def _on_escape(self) -> None:
        if self._search_input.hasFocus() and self._search_input.text():
            self._search_input.clear()
            return
        self.hide_popup()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_popup()

    def changeEvent(self, event: QEvent) -> None:
        if (
            event.type() == QEvent.Type.ActivationChange
            and self.config.auto_hide_on_blur
            and not self.isActiveWindow()
            and not self._is_animating
            and self.isVisible()
            and QApplication.activeModalWidget() is None
            and QApplication.activePopupWidget() is None
        ):
            QTimer.singleShot(120, self._maybe_auto_hide)
        super().changeEvent(event)

    def _maybe_auto_hide(self) -> None:
        if (
            self.config.auto_hide_on_blur
            and not self.isActiveWindow()
            and QApplication.activeModalWidget() is None
            and QApplication.activePopupWidget() is None
        ):
            self.hide_popup()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._quitting and (self.config.show_edge_handle or self.tray is not None):
            event.ignore()
            self.hide_popup()
            return
        self.handle.close()
        self.store.close()
        super().closeEvent(event)

    def quit_app(self) -> None:
        self._quitting = True
        self.handle.hide()
        self.handle.close()
        if self.tray is not None:
            self.tray.hide()
        self.store.close()
        QApplication.quit()
