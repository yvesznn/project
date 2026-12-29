"""Helper notifikasi desktop & clipboard lintas X11/Wayland."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PySide6.QtWidgets import QApplication, QSystemTrayIcon


def get_icon_path() -> Path:
    return Path(__file__).resolve().parent.parent / "assets" / "icon.svg"


def send_desktop_notification(
    title: str,
    body: str,
    tray: QSystemTrayIcon | None = None,
    urgency: str = "normal",
) -> bool:
    """Kirim notifikasi desktop memakai notify-send, dengan fallback ke tray Qt."""
    notify_bin = shutil.which("notify-send")
    if notify_bin:
        cmd = [notify_bin, "-a", "Quick Note", "-u", urgency]
        icon = get_icon_path()
        if icon.exists():
            cmd.extend(["-i", str(icon)])
        cmd.extend([title, body])
        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError:
            pass

    if tray is not None and tray.isVisible():
        tray.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, 6000)
        return True
    return False


def copy_text_to_clipboard(text: str) -> None:
    """Salin teks ke clipboard via Qt dan wl-copy (agar aman di Wayland)."""
    clipboard = QApplication.clipboard()
    if clipboard is not None:
        clipboard.setText(text)

    wl_copy = shutil.which("wl-copy")
    if wl_copy:
        try:
            subprocess.Popen(
                [wl_copy],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ).communicate(input=text.encode("utf-8"), timeout=1.0)
        except (OSError, subprocess.SubprocessError):
            pass
