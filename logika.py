"""Aturan bisnis perpustakaan: validasi, denda, stok, dan batas peminjaman.

Modul ini tidak menyentuh database maupun UI sehingga mudah diuji secara
terpisah. Semua nilai uang memakai Rupiah tanpa desimal.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any, Optional

DENDA_PER_HARI = 1_000
DURASI_DEFAULT_HARI = 7
MAKS_PINJAM_PER_ANGGOTA = 3
MAKS_DURASI_HARI = 30
MAKS_STOK = 9_999

KONDISI_BARANG = ("Baik", "Rusak Ringan", "Rusak Berat")
STATUS_TRANSAKSI = ("semua", "dipinjam", "dikembalikan", "terlambat")

BULAN_SINGKAT = (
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
)


class KesalahanValidasi(Exception):
    """Kesalahan aturan bisnis yang pesannya siap ditampilkan ke pengguna."""

    def __init__(
        self,
        kesalahan: Optional[dict[str, str]] = None,
        pesan: str = "",
    ) -> None:
        self.kesalahan: dict[str, str] = dict(kesalahan or {})
        if not pesan:
            pesan = " ".join(self.kesalahan.values()) or "Data tidak valid."
        self.pesan = pesan
        super().__init__(pesan)

    def daftar_pesan(self) -> list[str]:
        """Mengembalikan daftar pesan kesalahan yang ringkas."""
        return list(self.kesalahan.values()) or [self.pesan]


def _ke_int(nilai: Any, bawaan: int = 0) -> int:
    """Mengubah nilai menjadi int; mengembalikan bawaan bila gagal."""
    try:
        teks = str(nilai).strip().replace(".", "").replace(",", "")
        return int(teks)
    except (TypeError, ValueError):
        return bawaan


def _teks(nilai: Any) -> str:
    """Merapikan spasi pada nilai teks."""
    return " ".join(str(nilai or "").split())


def ke_tanggal(nilai: str | date | datetime) -> date:
    """Mengubah string ISO / objek tanggal menjadi ``date``."""
    if isinstance(nilai, datetime):
        return nilai.date()
    if isinstance(nilai, date):
        return nilai
    teks = str(nilai).strip()
    try:
        return datetime.fromisoformat(teks).date()
    except ValueError as galat:
        raise KesalahanValidasi(pesan=f"Tanggal tidak valid: {teks or '(kosong)'}") from galat


def tanggal_iso(nilai: str | date | datetime) -> str:
    """Mengubah tanggal menjadi format ISO ``YYYY-MM-DD``."""
    return ke_tanggal(nilai).isoformat()


def format_tanggal(nilai: str | date | datetime) -> str:
    """Memformat tanggal menjadi bentuk ramah pengguna, mis. ``08 Des 2026``."""
    tanggal = ke_tanggal(nilai)
    return f"{tanggal.day:02d} {BULAN_SINGKAT[tanggal.month - 1]} {tanggal.year}"


def format_rupiah(nilai: int | float) -> str:
    """Memformat angka menjadi Rupiah, mis. ``Rp1.000``."""
    angka = int(round(float(nilai)))
    return "Rp" + f"{angka:,}".replace(",", ".")


def hitung_tanggal_jatuh_tempo(
    tanggal_pinjam: str | date, durasi_hari: int = DURASI_DEFAULT_HARI
) -> date:
    """Menghitung tanggal jatuh tempo dari tanggal pinjam + durasi."""
    return ke_tanggal(tanggal_pinjam) + timedelta(days=int(durasi_hari))


def hitung_hari_terlambat(
    tanggal_jatuh_tempo: str | date, tanggal_kembali: str | date
) -> int:
    """Menghitung jumlah hari keterlambatan (0 bila belum lewat)."""
    selisih = (ke_tanggal(tanggal_kembali) - ke_tanggal(tanggal_jatuh_tempo)).days
    return max(0, selisih)


def hitung_denda(
    tanggal_jatuh_tempo: str | date,
    tanggal_kembali: str | date,
    tarif_per_hari: int = DENDA_PER_HARI,
) -> int:
    """Menghitung denda keterlambatan sebesar tarif per hari."""
    return hitung_hari_terlambat(tanggal_jatuh_tempo, tanggal_kembali) * int(tarif_per_hari)


def status_ketersediaan(barang: Optional[dict[str, Any]]) -> str:
    """Mengembalikan status ketersediaan sebuah barang."""
    if not barang:
        return "Tidak ditemukan"
    return "Tersedia" if _ke_int(barang.get("stok_tersedia")) > 0 else "Habis"


def sisa_hari(
    tanggal_jatuh_tempo: str | date, hari_ini: Optional[date] = None
) -> int:
    """Menghitung sisa hari menuju jatuh tempo (negatif berarti terlambat)."""
    acuan = hari_ini or date.today()
    return (ke_tanggal(tanggal_jatuh_tempo) - acuan).days


def status_transaksi(
    transaksi: dict[str, Any], hari_ini: Optional[date] = None
) -> str:
    """Mengembalikan label status transaksi untuk ditampilkan."""
    if transaksi.get("status") == "dikembalikan":
        return "Dikembalikan"
    sisa = sisa_hari(transaksi["tanggal_jatuh_tempo"], hari_ini)
    return f"Terlambat {-sisa} hari" if sisa < 0 else f"Dipinjam ({sisa} hari lagi)"


# --------------------------------------------------------------------- validasi
def validasi_barang(data: dict[str, Any]) -> dict[str, str]:
    """Memvalidasi data barang dan mengembalikan kamus pesan kesalahan."""
    galat: dict[str, str] = {}
    kode = _teks(data.get("kode")).upper()
    judul = _teks(data.get("judul"))
    kategori = _teks(data.get("kategori"))
    penulis = _teks(data.get("penulis"))
    rak = _teks(data.get("lokasi_rak"))
    kondisi = _teks(data.get("kondisi"))

    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,11}", kode):
        galat["kode"] = "Kode wajib 2-12 karakter: huruf, angka, minus, atau garis bawah."
    if not 2 <= len(judul) <= 100:
        galat["judul"] = "Judul wajib diisi (2-100 karakter)."
    if not 2 <= len(kategori) <= 30:
        galat["kategori"] = "Kategori wajib diisi (2-30 karakter)."
    if not 2 <= len(penulis) <= 60:
        galat["penulis"] = "Penulis/merk wajib diisi (2-60 karakter)."
    if not 1 <= len(rak) <= 20:
        galat["lokasi_rak"] = "Lokasi rak wajib diisi (maksimal 20 karakter)."

    tahun_teks = str(data.get("tahun", "")).strip()
    tahun = _ke_int(tahun_teks, -1)
    if not tahun_teks or not 1900 <= tahun <= date.today().year + 1:
        galat["tahun"] = f"Tahun harus angka antara 1900 dan {date.today().year + 1}."

    total_teks = str(data.get("stok_total", "")).strip()
    total = _ke_int(total_teks, -1)
    if not total_teks or not 1 <= total <= MAKS_STOK:
        galat["stok_total"] = f"Stok total harus angka 1-{MAKS_STOK}."
        total = 0

    tersedia_teks = str(data.get("stok_tersedia", "")).strip()
    tersedia = _ke_int(tersedia_teks, -1) if tersedia_teks else total
    if not 0 <= tersedia <= total:
        galat["stok_tersedia"] = "Stok tersedia harus antara 0 dan stok total."

    if kondisi not in KONDISI_BARANG:
        galat["kondisi"] = "Kondisi harus salah satu: " + ", ".join(KONDISI_BARANG) + "."
    return galat


def validasi_anggota(data: dict[str, Any]) -> dict[str, str]:
    """Memvalidasi data anggota dan mengembalikan kamus pesan kesalahan."""
    galat: dict[str, str] = {}
    id_anggota = _teks(data.get("id")).upper()
    nama = _teks(data.get("nama"))
    kontak = _teks(data.get("kontak"))

    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,9}", id_anggota):
        galat["id"] = "ID wajib 2-10 karakter: huruf, angka, minus, atau garis bawah."
    if not 3 <= len(nama) <= 60:
        galat["nama"] = "Nama wajib diisi (3-60 karakter)."
    if not 5 <= len(kontak) <= 50:
        galat["kontak"] = "Kontak wajib diisi (5-50 karakter)."
    elif not re.fullmatch(r"[0-9A-Za-z+@._\-\s]+", kontak):
        galat["kontak"] = "Kontak hanya boleh berisi huruf, angka, +, -, @, titik, dan spasi."
    return galat


def validasi_durasi(durasi: Any) -> str:
    """Memvalidasi durasi peminjaman; mengembalikan pesan kosong bila valid."""
    nilai = _ke_int(durasi, -1)
    if not 1 <= nilai <= MAKS_DURASI_HARI:
        return f"Durasi harus angka 1-{MAKS_DURASI_HARI} hari."
    return ""


def validasi_peminjaman(
    anggota: Optional[dict[str, Any]],
    barang: Optional[dict[str, Any]],
    jumlah_pinjaman_aktif: int,
    sudah_pinjam_barang_sama: bool = False,
    durasi: Any = DURASI_DEFAULT_HARI,
) -> list[str]:
    """Memeriksa seluruh syarat peminjaman dan mengembalikan pesan kesalahan."""
    galat: list[str] = []
    if not anggota:
        galat.append("Anggota tidak ditemukan.")
    elif not bool(anggota.get("aktif")):
        galat.append("Anggota berstatus nonaktif sehingga tidak boleh meminjam.")
    if not barang:
        galat.append("Barang tidak ditemukan.")
    elif _ke_int(barang.get("stok_tersedia")) <= 0:
        galat.append("Stok barang sedang habis.")
    if jumlah_pinjaman_aktif >= MAKS_PINJAM_PER_ANGGOTA:
        galat.append(
            f"Anggota sudah meminjam {jumlah_pinjaman_aktif} barang. "
            f"Maksimal {MAKS_PINJAM_PER_ANGGOTA} barang per anggota."
        )
    if sudah_pinjam_barang_sama:
        galat.append("Barang yang sama masih dipinjam oleh anggota ini.")
    pesan_durasi = validasi_durasi(durasi)
    if pesan_durasi:
        galat.append(pesan_durasi)
    return galat


def validasi_pengembalian(
    transaksi: Optional[dict[str, Any]], kondisi: str
) -> list[str]:
    """Memeriksa syarat pengembalian barang."""
    galat: list[str] = []
    if not transaksi:
        galat.append("Transaksi tidak ditemukan.")
    elif transaksi.get("status") != "dipinjam":
        galat.append("Transaksi ini sudah dikembalikan sebelumnya.")
    if kondisi not in KONDISI_BARANG:
        galat.append("Kondisi barang tidak valid.")
    return galat


def ringkas_galat(galat: dict[str, str] | list[str]) -> str:
    """Mengubah galat validasi menjadi satu kalimat yang mudah dibaca."""
    if isinstance(galat, dict):
        daftar = [pesan for pesan in galat.values() if pesan]
    else:
        daftar = [pesan for pesan in galat if pesan]
    return " ".join(daftar) if daftar else "Data tidak valid."
