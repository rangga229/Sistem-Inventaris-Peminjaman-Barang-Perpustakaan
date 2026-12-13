"""Entry point aplikasi Sistem Inventaris & Peminjaman Barang Perpustakaan."""

from __future__ import annotations

from tampilan import AplikasiPerpustakaan


def utama() -> None:
    """Menjalankan aplikasi Textual."""
    AplikasiPerpustakaan().run()


if __name__ == "__main__":
    utama()
