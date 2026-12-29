"""Utilitas format tanggal dan jam berbahasa Indonesia (tanpa bergantung locale OS)."""

from __future__ import annotations

from datetime import datetime, timedelta

DAYS_ID = [
    "Senin",
    "Selasa",
    "Rabu",
    "Kamis",
    "Jumat",
    "Sabtu",
    "Minggu",
]

MONTHS_ID_SHORT = [
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
]

MONTHS_ID_FULL = [
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def now_iso() -> str:
    """Kembalikan waktu lokal sekarang dalam format ISO dengan detik."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is not None:
            return dt.astimezone().replace(tzinfo=None)
        return dt
    except ValueError:
        return None


def format_live_date(dt: datetime | None = None, fmt: str = "id") -> str:
    current = dt or datetime.now()
    if fmt == "iso":
        return current.strftime("%Y-%m-%d")
    day_name = DAYS_ID[current.weekday()]
    month_name = MONTHS_ID_FULL[current.month]
    return f"{day_name}, {current.day} {month_name} {current.year}"


def format_live_time(dt: datetime | None = None) -> str:
    current = dt or datetime.now()
    return current.strftime("%H:%M:%S")


def format_timestamp(ts: str | None, fmt: str = "id", with_seconds: bool = False) -> str:
    dt = parse_iso(ts)
    if dt is None:
        return "-"
    if fmt == "iso":
        pattern = "%Y-%m-%d %H:%M:%S" if with_seconds else "%Y-%m-%d %H:%M"
        return dt.strftime(pattern)
    time_str = dt.strftime("%H:%M:%S" if with_seconds else "%H:%M")
    return f"{dt.day} {MONTHS_ID_SHORT[dt.month]} {dt.year}, {time_str}"


def format_relative(ts: str | None, now: datetime | None = None) -> str:
    dt = parse_iso(ts)
    if dt is None:
        return ""
    ref = now or datetime.now()
    delta = ref - dt
    seconds = int(delta.total_seconds())
    if seconds < 0:
        abs_s = abs(seconds)
        if abs_s < 60:
            return "Sebentar lagi"
        if abs_s < 3600:
            return f"{abs_s // 60} mnt lagi"
        if abs_s < 86400:
            return f"{abs_s // 3600} jam lagi"
        return f"{abs_s // 86400} hari lagi"
    if seconds < 45:
        return "Baru saja"
    if seconds < 3600:
        return f"{seconds // 60} mnt lalu"
    if seconds < 86400 and dt.date() == ref.date():
        return f"{seconds // 3600} jam lalu"
    if dt.date() == (ref - timedelta(days=1)).date():
        return f"Kemarin {dt.strftime('%H:%M')}"
    days = (ref.date() - dt.date()).days
    if days < 7:
        return f"{days} hari lalu"
    return f"{dt.day} {MONTHS_ID_SHORT[dt.month]} {dt.year}"


def format_group_header(ts: str | None, now: datetime | None = None) -> str:
    dt = parse_iso(ts)
    if dt is None:
        return "Lainnya"
    ref = now or datetime.now()
    if dt.date() == ref.date():
        return f"Hari Ini • {dt.day} {MONTHS_ID_SHORT[dt.month]} {dt.year}"
    if dt.date() == (ref - timedelta(days=1)).date():
        return f"Kemarin • {dt.day} {MONTHS_ID_SHORT[dt.month]} {dt.year}"
    day_name = DAYS_ID[dt.weekday()]
    return f"{day_name}, {dt.day} {MONTHS_ID_FULL[dt.month]} {dt.year}"
