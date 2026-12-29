"""Palet warna dan stylesheet QSS modern (tema Gelap & Terang) untuk Quick Note."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

_CHEVRON_PATH = (Path(__file__).resolve().parent.parent / "assets" / "chevron-down.svg").as_posix()


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    border_strong: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    danger: str
    danger_soft: str
    success: str
    warning: str
    scrollbar: str
    scrollbar_hover: str
    handle_bg: str
    handle_hover: str
    handle_text: str


DARK = ThemePalette(
    name="dark",
    bg="#11161f",
    surface="#18202c",
    surface_alt="#1f2937",
    surface_hover="#243041",
    border="#283344",
    border_strong="#38475f",
    text="#eef2f8",
    text_secondary="#c4cede",
    text_muted="#8695ac",
    accent="#4f8ef7",
    accent_hover="#6aa0fb",
    accent_soft="#1b3052",
    danger="#f06565",
    danger_soft="#3a1d24",
    success="#34c786",
    warning="#f0b44c",
    scrollbar="#2e3b4e",
    scrollbar_hover="#43556f",
    handle_bg="#18202c",
    handle_hover="#233249",
    handle_text="#dce6f5",
)

LIGHT = ThemePalette(
    name="light",
    bg="#f2f5f9",
    surface="#ffffff",
    surface_alt="#e9eef5",
    surface_hover="#dfe7f2",
    border="#d6dfea",
    border_strong="#b6c4d6",
    text="#162031",
    text_secondary="#334157",
    text_muted="#66758c",
    accent="#2563eb",
    accent_hover="#1d4ed8",
    accent_soft="#dbeafe",
    danger="#dc2626",
    danger_soft="#fee2e2",
    success="#16a34a",
    warning="#d97706",
    scrollbar="#c3cfde",
    scrollbar_hover="#9fb0c6",
    handle_bg="#ffffff",
    handle_hover="#ebf2ff",
    handle_text="#1f2d42",
)

NOTE_COLORS_DARK: dict[str, tuple[str, str, str]] = {
    # key -> (card_bg, accent_bar, label_id)
    "slate": ("#18202c", "#64748b", "Abu"),
    "blue": ("#162438", "#4f8ef7", "Biru"),
    "green": ("#152822", "#34c786", "Hijau"),
    "amber": ("#292215", "#f0b44c", "Kuning"),
    "purple": ("#241b35", "#a78bfa", "Ungu"),
    "rose": ("#2b1a23", "#fb7185", "Merah"),
}

NOTE_COLORS_LIGHT: dict[str, tuple[str, str, str]] = {
    "slate": ("#ffffff", "#64748b", "Abu"),
    "blue": ("#eff6ff", "#2563eb", "Biru"),
    "green": ("#ecfdf5", "#16a34a", "Hijau"),
    "amber": ("#fffbeb", "#d97706", "Kuning"),
    "purple": ("#f5f3ff", "#7c3aed", "Ungu"),
    "rose": ("#fff1f2", "#e11d48", "Merah"),
}


def get_palette(theme: str) -> ThemePalette:
    return LIGHT if theme == "light" else DARK


def get_note_color(color: str, theme: str) -> tuple[str, str, str]:
    table = NOTE_COLORS_LIGHT if theme == "light" else NOTE_COLORS_DARK
    return table.get(color, table["slate"])


def get_all_note_colors(theme: str) -> dict[str, tuple[str, str, str]]:
    return NOTE_COLORS_LIGHT if theme == "light" else NOTE_COLORS_DARK


def build_stylesheet(p: ThemePalette) -> str:
    return f"""
QWidget {{
    font-family: "Adwaita Sans", "Cantarell", "Noto Sans", "Liberation Sans", sans-serif;
    font-size: 13px;
    color: {p.text};
}}

#PanelRoot {{
    background-color: {p.bg};
    border: 1px solid {p.border_strong};
    border-radius: 16px;
}}

#HeaderBar {{
    background-color: {p.surface};
    border-top-left-radius: 15px;
    border-top-right-radius: 15px;
    border-bottom: 1px solid {p.border};
}}

#AppTitle {{
    font-size: 15px;
    font-weight: 700;
    color: {p.text};
    letter-spacing: 0.2px;
}}

#ClockLabel {{
    font-size: 13px;
    font-weight: 700;
    color: {p.accent};
}}

#DateLabel {{
    font-size: 11px;
    color: {p.text_muted};
}}

#ComposerCard {{
    background-color: {p.surface};
    border: 1px solid {p.border};
    border-radius: 12px;
}}

#FooterBar {{
    background-color: {p.surface};
    border-bottom-left-radius: 15px;
    border-bottom-right-radius: 15px;
    border-top: 1px solid {p.border};
}}

#FooterText {{
    font-size: 11px;
    color: {p.text_muted};
}}

#GroupHeader {{
    font-size: 11px;
    font-weight: 700;
    color: {p.text_muted};
    padding: 6px 4px 2px 4px;
    letter-spacing: 0.3px;
}}

#EmptyTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {p.text_secondary};
}}

#EmptyHint {{
    font-size: 12px;
    color: {p.text_muted};
}}

QLineEdit, QTextEdit, QPlainTextEdit, QDateTimeEdit, QSpinBox, QComboBox {{
    background-color: {p.surface_alt};
    border: 1px solid {p.border};
    border-radius: 8px;
    padding: 6px 10px;
    color: {p.text};
    selection-background-color: {p.accent};
    selection-color: #ffffff;
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QDateTimeEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid {p.accent};
}}

QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
    border-left: none;
}}

QComboBox::down-arrow {{
    image: url({_CHEVRON_PATH});
    width: 11px;
    height: 11px;
    margin-right: 4px;
}}

QComboBox QAbstractItemView {{
    background-color: {p.surface};
    border: 1px solid {p.border_strong};
    border-radius: 8px;
    selection-background-color: {p.accent_soft};
    selection-color: {p.text};
    padding: 4px;
}}

QPushButton {{
    background-color: {p.surface_alt};
    border: 1px solid {p.border};
    border-radius: 8px;
    padding: 6px 12px;
    color: {p.text};
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {p.surface_hover};
    border-color: {p.border_strong};
}}

QPushButton:pressed {{
    background-color: {p.accent_soft};
}}

QPushButton#PrimaryBtn {{
    background-color: {p.accent};
    border: 1px solid {p.accent};
    color: #ffffff;
    font-weight: 700;
}}

QPushButton#PrimaryBtn:hover {{
    background-color: {p.accent_hover};
    border-color: {p.accent_hover};
}}

QPushButton#DangerBtn {{
    background-color: {p.danger_soft};
    border: 1px solid {p.danger};
    color: {p.danger};
}}

QPushButton#IconBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 4px 6px;
    color: {p.text_secondary};
    font-size: 14px;
    font-weight: 600;
}}

QPushButton#IconBtn:hover {{
    background-color: {p.surface_hover};
    color: {p.text};
}}

QPushButton#IconBtn:checked {{
    background-color: {p.accent_soft};
    border-color: {p.accent};
    color: {p.accent};
}}

QPushButton#CardIconBtn {{
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 2px 5px;
    font-size: 12px;
    color: {p.text_muted};
}}

QPushButton#CardIconBtn:hover {{
    background-color: {p.surface_hover};
    color: {p.text};
}}

QPushButton#CardDangerBtn {{
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 2px 5px;
    font-size: 12px;
    color: {p.text_muted};
}}

QPushButton#CardDangerBtn:hover {{
    background-color: {p.danger_soft};
    color: {p.danger};
}}

QPushButton#FilterChip {{
    background-color: {p.surface_alt};
    border: 1px solid {p.border};
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
    color: {p.text_secondary};
}}

QPushButton#FilterChip:hover {{
    background-color: {p.surface_hover};
    color: {p.text};
}}

QPushButton#FilterChip:checked {{
    background-color: {p.accent_soft};
    border-color: {p.accent};
    color: {p.accent};
}}

QPushButton#ModeBtn {{
    background-color: transparent;
    border: 1px solid {p.border};
    border-radius: 7px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
    color: {p.text_muted};
}}

QPushButton#ModeBtn:checked {{
    background-color: {p.accent_soft};
    border-color: {p.accent};
    color: {p.accent};
}}

QScrollArea {{
    border: none;
    background-color: transparent;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 2px 1px 2px 0;
}}

QScrollBar::handle:vertical {{
    background: {p.scrollbar};
    border-radius: 3px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: {p.scrollbar_hover};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0;
}}

QCheckBox {{
    spacing: 7px;
    color: {p.text};
}}

QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {p.border_strong};
    background-color: {p.surface_alt};
}}

QCheckBox::indicator:checked {{
    background-color: {p.accent};
    border-color: {p.accent};
}}

QProgressBar {{
    background-color: {p.surface_alt};
    border: none;
    border-radius: 3px;
    height: 5px;
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: {p.success};
    border-radius: 3px;
}}

QDialog {{
    background-color: {p.bg};
}}

QMenu {{
    background-color: {p.surface};
    border: 1px solid {p.border_strong};
    border-radius: 10px;
    padding: 5px;
}}

QMenu::item {{
    padding: 6px 14px;
    border-radius: 6px;
    color: {p.text};
}}

QMenu::item:selected {{
    background-color: {p.accent_soft};
    color: {p.accent};
}}

QMenu::separator {{
    height: 1px;
    background: {p.border};
    margin: 4px 8px;
}}

#ToastBar {{
    background-color: {p.surface_alt};
    border: 1px solid {p.accent};
    border-radius: 10px;
}}

#ToastLabel {{
    color: {p.text};
    font-size: 12px;
    font-weight: 500;
}}

QToolTip {{
    background-color: {p.surface};
    color: {p.text};
    border: 1px solid {p.border_strong};
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 11px;
}}
"""
