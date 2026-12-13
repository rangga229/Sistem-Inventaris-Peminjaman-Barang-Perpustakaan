"""Maskot ASCII perpustakaan untuk dashboard dan pesan sukses/galat.

Maskot ditampilkan sebagai teks biasa (bukan markup) agar karakter seperti
kurung kurawal dan garis miring tidak dianggap sebagai format Rich.
"""

from __future__ import annotations

from rich.text import Text

MASKOT: dict[str, str] = {
    "dasbor": r"""
        ,___,
        (o,o)      Hoot! Selamat datang
        /)_)       di Perpustakaan Nusantara.
         "
     ___|_|___
    /  BUKU   \
   |  ______  |
   | |______| |
    \________/
""".strip("\n"),
    "sukses": r"""
       \o/   Hore, berhasil!
        |
       / \
    [  BUKU  ]
""".strip("\n"),
    "galat": r"""
        ,___,
        (x,x)   Ups, ada yang salah.
        /)_)
         "
      [ ? ? ? ]
""".strip("\n"),
    "info": r"""
        ,___,
        (o,o)   Catatan pustakawan.
        /)_)
         "
    ___|_|___
   /  BUKU   \
""".strip("\n"),
}

# Versi satu baris untuk toast notification yang ruangnya terbatas.
MASKOT_RINGKAS: dict[str, str] = {
    "dasbor": "(o,o)",
    "sukses": r"\o/",
    "galat": "(x,x)",
    "info": "(o,o)",
}

JUDUL_MASKOT: dict[str, str] = {
    "dasbor": "Maskot Perpustakaan",
    "sukses": "Berhasil",
    "galat": "Terjadi Kesalahan",
    "info": "Informasi",
}


def ambil_maskot(jenis: str = "dasbor") -> str:
    """Mengambil ASCII art maskot sesuai jenis pesan."""
    return MASKOT.get(jenis, MASKOT["info"])


def label_maskot(jenis: str, pesan: str) -> str:
    """Membuat pesan singkat berlabel maskot untuk toast notification."""
    simbol = MASKOT_RINGKAS.get(jenis, MASKOT_RINGKAS["info"])
    return f"{simbol}  {pesan}"


def teks_maskot(jenis: str = "info", pesan: str = "", judul: str = "") -> Text:
    """Menggabungkan ASCII art dan pesan menjadi satu objek Rich Text."""
    hasil = Text()
    if judul:
        hasil.append(judul + "\n", style="bold #7dd3fc")
    hasil.append(ambil_maskot(jenis), style="#38bdf8")
    if pesan:
        hasil.append("\n\n")
        hasil.append(pesan, style="#e2e8f0")
    return hasil
