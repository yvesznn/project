# Quick Note

Aplikasi desktop **Quick Note** berbasis Python & PySide6 dengan **pop-up slide-out di sisi layar** (kanan atau kiri), **pencatatan tanggal & jam otomatis**, serta fitur produktivitas lengkap.

## Fitur Utama

- **Pop-up Sisi Layar (Edge Dock)**:
  - Panel meluncur rapi dari sisi **kanan** atau **kiri** layar dengan animasi halus.
  - **Tab pegangan (Edge Handle)** menempel di tepi layar saat popup disembunyikan — klik untuk membuka, seret naik/turun untuk atur posisi vertikal.
  - Mode **Selalu di Atas (Always on Top)** & **Transparansi** yang bisa diatur.
  - **Single-instance IPC** untuk dipanggil dari shortcut keyboard global GNOME.
- **Tanggal & Jam Otomatis**:
  - Header menampilkan **jam & tanggal real-time** berbahasa Indonesia.
  - Setiap catatan otomatis menyimpan **tanggal & jam dibuat** (`created_at`) dan **waktu terakhir diubah** (`updated_at`).
  - Daftar catatan otomatis dikelompokkan berdasarkan tanggal (`Hari Ini`, `Kemarin`, dst.) + waktu relatif (`Baru saja`, `5 mnt lalu`).
- **Pencatatan Lengkap**:
  - Mode **Catatan Teks** dan **Checklist / Todo interaktif** (lengkap dengan progress bar).
  - **Kategori** (`Umum`, `Ide`, `Tugas`, `Belajar`, `Penting`, bisa dikustomisasi) & **Tag** (`#tag`).
  - **6 Warna Kartu** untuk memudahkan pemilahan visual.
  - **Sematkan (Pin)**, **Edit**, **Arsipkan**, **Hapus dengan Undo** (6 detik).
  - **Pencarian real-time** berdasarkan judul, isi, kategori, tag, atau tanggal.
  - **Pengingat (Reminder)** dengan preset cepat (`+10 mnt`, `+30 mnt`, `+1 jam`, `Besok 08:00`) atau tanggal/jam kustom → notifikasi desktop otomatis.
  - **Salin ke clipboard** 1 klik (mendukung `wl-copy` untuk Wayland).
  - **Ekspor & Backup**: Markdown (`.md`), Teks (`.txt`), JSON backup & impor JSON.
  - **Tema Gelap & Terang**, serta opsi **Autostart** saat login.

## Cara Menjalankan

```bash
cd /home/fauzan/projects/aplikasi/quick-note
./run.sh
```

Opsi baris perintah (berguna untuk shortcut & autostart):

```bash
./run.sh --toggle      # Buka / sembunyikan pop-up
./run.sh --show        # Tampilkan pop-up
./run.sh --hide        # Sembunyikan ke tab pegangan
./run.sh --new         # Buka dan fokus langsung ke input catatan baru
./run.sh --minimized   # Mulai tersembunyi di tepi layar
```

## Memasang di Menu Aplikasi & Shortcut Global GNOME

1. Pasang shortcut di menu aplikasi:
   ```bash
   ./install_desktop.sh
   ```
   (Tambahkan `--autostart` agar otomatis aktif saat login.)

2. Atur **Global Keyboard Shortcut** di GNOME agar popup bisa dipanggil dari mana saja:
   - Buka **Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts**
   - Tambah baru:
     - **Name:** `Quick Note Toggle`
     - **Command:** `/home/fauzan/projects/aplikasi/quick-note/run.sh --toggle`
     - **Shortcut:** misalnya `Super+Shift+N` atau `Ctrl+Alt+N`

## Shortcut di Dalam Aplikasi

| Shortcut | Fungsi |
| --- | --- |
| `Ctrl+Enter` | Simpan catatan cepat |
| `Ctrl+N` | Fokus ke input catatan baru |
| `Ctrl+F` | Fokus ke kolom pencarian |
| `Ctrl+,` | Buka Pengaturan |
| `Esc` | Sembunyikan pop-up ke tepi layar |
| `Ctrl+Q` | Keluar aplikasi |

## Lokasi Data Lokal

- **Database catatan (SQLite):** `~/.local/share/quick-note/notes.db`
- **Pengaturan (JSON):** `~/.config/quick-note/settings.json`

Semua data tersimpan 100% lokal di komputer Anda.

## Menjalankan Pengujian

```bash
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
```
