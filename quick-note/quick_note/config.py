"""Manajemen konfigurasi aplikasi Quick Note (disimpan dalam format JSON)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from . import APP_ID


def get_config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    path = base / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_data_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    path = base / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_config_path() -> Path:
    return get_config_dir() / "settings.json"


def get_db_path() -> Path:
    return get_data_dir() / "notes.db"


@dataclass
class AppConfig:
    side: str = "right"  # "right" | "left"
    theme: str = "dark"  # "dark" | "light"
    panel_width: int = 390
    panel_height_ratio: float = 0.88  # fraksi tinggi layar tersedia
    opacity: float = 0.96  # 0.70 - 1.00
    always_on_top: bool = True
    show_edge_handle: bool = True
    auto_hide_on_blur: bool = False
    handle_vertical_ratio: float = 0.42  # posisi vertikal pegangan di tepi layar
    date_format: str = "id"  # "id" | "iso"
    show_relative_time: bool = True
    default_category: str = "Umum"
    start_minimized: bool = False
    sound_on_reminder: bool = True
    categories: list[str] = field(
        default_factory=lambda: ["Umum", "Ide", "Tugas", "Belajar", "Penting"]
    )

    def sanitize(self) -> "AppConfig":
        if self.side not in ("right", "left"):
            self.side = "right"
        if self.theme not in ("dark", "light"):
            self.theme = "dark"
        self.panel_width = max(320, min(680, int(self.panel_width)))
        self.panel_height_ratio = max(0.55, min(0.98, float(self.panel_height_ratio)))
        self.opacity = max(0.65, min(1.0, float(self.opacity)))
        self.handle_vertical_ratio = max(0.10, min(0.90, float(self.handle_vertical_ratio)))
        if self.date_format not in ("id", "iso"):
            self.date_format = "id"
        if not self.categories:
            self.categories = ["Umum", "Ide", "Tugas", "Belajar", "Penting"]
        if self.default_category not in self.categories:
            self.default_category = self.categories[0]
        return self


def load_config(path: Path | None = None) -> AppConfig:
    target = path or get_config_path()
    if not target.exists():
        return AppConfig().sanitize()
    try:
        raw: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
        valid_fields = set(AppConfig.__dataclass_fields__.keys())
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        return AppConfig(**filtered).sanitize()
    except (OSError, ValueError, TypeError):
        return AppConfig().sanitize()


def save_config(cfg: AppConfig, path: Path | None = None) -> Path:
    cfg.sanitize()
    target = path or get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(asdict(cfg), indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(target)
    return target
