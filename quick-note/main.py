#!/usr/bin/env python3
"""Entry point aplikasi desktop Quick Note dengan single-instance IPC."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def _configure_qt_platform(force_wayland: bool = False, force_x11: bool = False) -> None:
    """Pilih platform Qt terbaik agar pop-up bisa menempel di sisi layar pada GNOME Wayland."""
    if os.environ.get("QT_QPA_PLATFORM"):
        return
    if force_wayland:
        os.environ["QT_QPA_PLATFORM"] = "wayland"
        return
    if force_x11:
        os.environ["QT_QPA_PLATFORM"] = "xcb"
        return

    display = os.environ.get("DISPLAY", "")
    if display.startswith(":"):
        display_num = display[1:].split(".", 1)[0]
        if Path(f"/tmp/.X11-unix/X{display_num}").exists():
            # XWayland memungkinkan move() ke tepi kanan/kiri layar & Always-on-Top di GNOME
            os.environ["QT_QPA_PLATFORM"] = "xcb"


def _send_ipc_command(socket_name: str, command: str) -> bool:
    from PySide6.QtNetwork import QLocalSocket

    sock = QLocalSocket()
    sock.connectToServer(socket_name)
    if not sock.waitForConnected(250):
        return False
    sock.write(command.encode("utf-8"))
    sock.flush()
    sock.waitForBytesWritten(250)
    sock.disconnectFromServer()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Quick Note — pop-up catatan cepat di sisi layar")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--toggle", action="store_true", help="Buka/sembunyikan pop-up Quick Note")
    group.add_argument("--show", action="store_true", help="Tampilkan pop-up Quick Note")
    group.add_argument("--hide", action="store_true", help="Sembunyikan pop-up ke tepi layar")
    group.add_argument("--new", action="store_true", help="Tampilkan pop-up dan fokus ke catatan baru")
    parser.add_argument("--minimized", action="store_true", help="Mulai tersembunyi (hanya tab pegangan/tray)")
    parser.add_argument("--x11", action="store_true", help="Paksa backend X11/XWayland (xcb)")
    parser.add_argument("--wayland", action="store_true", help="Paksa backend Wayland native")
    args = parser.parse_args(argv)

    _configure_qt_platform(force_wayland=args.wayland, force_x11=args.x11)

    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtWidgets import QApplication

    from quick_note import APP_ID, APP_NAME
    from quick_note.app_window import QuickNoteWindow
    from quick_note.config import load_config

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName(APP_ID)
    app.setQuitOnLastWindowClosed(False)

    socket_name = f"{APP_ID}-{os.getuid()}"
    cmd = "toggle" if args.toggle else ("show" if args.show else ("hide" if args.hide else ("new" if args.new else "show")))

    # Cek apakah instance lain sudah berjalan
    if _send_ipc_command(socket_name, cmd):
        return 0

    # Bersihkan socket lama yang mungkin tertinggal setelah crash
    QLocalServer.removeServer(socket_name)
    server = QLocalServer()
    server.listen(socket_name)

    config = load_config()
    window = QuickNoteWindow(config=config)

    def _handle_new_connection() -> None:
        while server.hasPendingConnections():
            conn = server.nextPendingConnection()
            if conn is None:
                continue

            def _read_and_dispatch(c=conn) -> None:
                raw = bytes(c.readAll()).decode("utf-8", errors="ignore").strip()
                c.disconnectFromServer()
                if raw == "toggle":
                    window.toggle_popup()
                elif raw == "hide":
                    window.hide_popup()
                elif raw == "new":
                    window.show_and_focus_new()
                else:
                    window.show_popup()

            conn.readyRead.connect(_read_and_dispatch)

    server.newConnection.connect(_handle_new_connection)

    if args.minimized or config.start_minimized or args.hide:
        window.hide_popup(animate=False)
    elif args.new:
        window.show_and_focus_new()
    else:
        window.show_popup(animate=False)

    exit_code = app.exec()
    server.close()
    QLocalServer.removeServer(socket_name)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
