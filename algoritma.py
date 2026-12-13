"""Algoritma manual: merge sort, binary search, dan pencarian multi-kriteria.

Tidak memakai ``sorted``/``bisect`` dari pustaka standar agar benar-benar
menerapkan algoritma sendiri. Semua fungsi bersifat murni dan mudah diuji.
"""

from __future__ import annotations

from typing import Any, Callable, Optional, Sequence, TypeVar

T = TypeVar("T")

STATUS_BARANG = ("tersedia", "habis", "dipinjam")


def normalisasi(teks: object) -> str:
    """Menormalkan teks untuk perbandingan: huruf kecil, spasi dirapikan."""
    return " ".join(str(teks or "").casefold().split())


def _nilai_kunci(item: T, kunci: Optional[Callable[[T], Any]]) -> Any:
    """Mengambil nilai pembanding dari sebuah item."""
    return item if kunci is None else kunci(item)


def _gabung(
    kiri: list[T],
    kanan: list[T],
    kunci: Optional[Callable[[T], Any]],
    menurun: bool,
) -> list[T]:
    """Menggabungkan dua daftar terurut menjadi satu daftar terurut (stabil)."""
    hasil: list[T] = []
    i = 0
    j = 0
    while i < len(kiri) and j < len(kanan):
        nilai_kiri = _nilai_kunci(kiri[i], kunci)
        nilai_kanan = _nilai_kunci(kanan[j], kunci)
        if menurun:
            ambil_kiri = nilai_kiri >= nilai_kanan
        else:
            ambil_kiri = nilai_kiri <= nilai_kanan
        if ambil_kiri:
            hasil.append(kiri[i])
            i += 1
        else:
            hasil.append(kanan[j])
            j += 1
    hasil.extend(kiri[i:])
    hasil.extend(kanan[j:])
    return hasil


def merge_sort(
    daftar: Sequence[T],
    kunci: Optional[Callable[[T], Any]] = None,
    menurun: bool = False,
) -> list[T]:
    """Mengurutkan daftar dengan merge sort rekursif (stabil).

    Args:
        daftar: data yang akan diurutkan.
        kunci: fungsi pengambil nilai pembanding.
        menurun: ``True`` untuk urutan besar ke kecil.

    Returns:
        Daftar baru yang sudah terurut; daftar asli tidak diubah.
    """
    data = list(daftar)
    if len(data) <= 1:
        return data
    tengah = len(data) // 2
    kiri = merge_sort(data[:tengah], kunci, menurun)
    kanan = merge_sort(data[tengah:], kunci, menurun)
    return _gabung(kiri, kanan, kunci, menurun)


def batas_bawah(
    terurut: Sequence[T],
    target: Any,
    kunci: Optional[Callable[[T], Any]] = None,
) -> int:
    """Mencari indeks pertama dengan nilai >= target (lower bound).

    Daftar wajib sudah terurut menaik menurut ``kunci``.
    """
    kiri = 0
    kanan = len(terurut)
    while kiri < kanan:
        tengah = (kiri + kanan) // 2
        if _nilai_kunci(terurut[tengah], kunci) < target:
            kiri = tengah + 1
        else:
            kanan = tengah
    return kiri


def cari_biner(
    terurut: Sequence[T],
    target: Any,
    kunci: Optional[Callable[[T], Any]] = None,
) -> Optional[int]:
    """Binary search klasik; mengembalikan indeks atau ``None`` bila absen."""
    indeks = batas_bawah(terurut, target, kunci)
    if 0 <= indeks < len(terurut) and _nilai_kunci(terurut[indeks], kunci) == target:
        return indeks
    return None


def cari_judul(daftar: Sequence[dict[str, Any]], judul: str) -> Optional[dict[str, Any]]:
    """Mencari barang dengan judul persis memakai merge sort + binary search.

    Pencocokan tidak peka huruf besar/kecil dan spasi berlebih.
    """
    kunci = lambda barang: normalisasi(barang.get("judul"))
    terurut = merge_sort(daftar, kunci)
    target = normalisasi(judul)
    indeks = cari_biner(terurut, target, kunci)
    if indeks is None:
        return None
    return terurut[indeks]


def cari_awalan_judul(
    daftar: Sequence[dict[str, Any]], awalan: str, batas: int = 10
) -> list[dict[str, Any]]:
    """Mencari semua judul yang berawalan tertentu memakai lower bound."""
    kunci = lambda barang: normalisasi(barang.get("judul"))
    terurut = merge_sort(daftar, kunci)
    target = normalisasi(awalan)
    if not target:
        return []
    indeks = batas_bawah(terurut, target, kunci)
    hasil: list[dict[str, Any]] = []
    while indeks < len(terurut) and len(hasil) < batas:
        nilai = kunci(terurut[indeks])
        if not nilai.startswith(target):
            break
        hasil.append(terurut[indeks])
        indeks += 1
    return hasil


def cari_kode(daftar: Sequence[dict[str, Any]], kode: str) -> Optional[dict[str, Any]]:
    """Mencari barang berdasarkan kode persis dengan binary search."""
    kunci = lambda barang: str(barang.get("kode", "")).upper()
    terurut = merge_sort(daftar, kunci)
    target = kode.strip().upper()
    indeks = cari_biner(terurut, target, kunci)
    return terurut[indeks] if indeks is not None else None


def _cocok_status(barang: dict[str, Any], status: Optional[str]) -> bool:
    """Memeriksa apakah barang cocok dengan filter status ketersediaan."""
    if not status or status in ("semua", ""):
        return True
    tersedia = int(barang.get("stok_tersedia", 0) or 0)
    total = int(barang.get("stok_total", 0) or 0)
    if status == "tersedia":
        return tersedia > 0
    if status == "habis":
        return tersedia <= 0
    if status == "dipinjam":
        return (total - tersedia) > 0
    return True


def _skor_kecocokan(barang: dict[str, Any], kata: str) -> Optional[int]:
    """Menghitung skor relevansi pencarian; ``None`` berarti tidak cocok.

    Semakin kecil skor, semakin relevan. Semua token kata kunci wajib muncul
    pada gabungan atribut barang.
    """
    if not kata:
        return 0
    kode = normalisasi(barang.get("kode"))
    judul = normalisasi(barang.get("judul"))
    penulis = normalisasi(barang.get("penulis"))
    kategori = normalisasi(barang.get("kategori"))
    rak = normalisasi(barang.get("lokasi_rak"))
    gabungan = " ".join((kode, judul, penulis, kategori, rak))
    token = kata.split()
    if any(potongan not in gabungan for potongan in token):
        return None
    if kode == kata:
        return 0
    if judul == kata:
        return 1
    if judul.startswith(kata):
        return 2
    if kata in judul:
        return 3
    if kata in penulis:
        return 4
    if kata in kategori:
        return 5
    if kata in kode:
        return 6
    return 7


def urutkan_barang(daftar: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mengurutkan barang berdasarkan judul secara alfabetis."""
    return merge_sort(daftar, kunci=lambda barang: normalisasi(barang.get("judul")))


def cari_barang(
    daftar: Sequence[dict[str, Any]],
    kata_kunci: str = "",
    kategori: Optional[str] = None,
    status: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Pencarian multi-kriteria barang: teks, kategori, dan status.

    Hasil diurutkan berdasarkan skor relevansi lalu judul memakai merge sort.
    Pencarian judul persis dapat memakai :func:`cari_judul` (binary search).
    """
    kata = normalisasi(kata_kunci)
    kategori_normal = normalisasi(kategori) if kategori else ""
    kandidat: list[tuple[int, dict[str, Any]]] = []
    for barang in daftar:
        if kategori_normal and kategori_normal not in ("semua",):
            if normalisasi(barang.get("kategori")) != kategori_normal:
                continue
        if not _cocok_status(barang, status):
            continue
        skor = _skor_kecocokan(barang, kata)
        if skor is None:
            continue
        kandidat.append((skor, barang))
    terurut = merge_sort(
        kandidat,
        kunci=lambda pasangan: (
            pasangan[0],
            normalisasi(pasangan[1].get("judul")),
            normalisasi(pasangan[1].get("kode")),
        ),
    )
    return [barang for _, barang in terurut]


def cari_transaksi(
    daftar: Sequence[dict[str, Any]], kata_kunci: str = ""
) -> list[dict[str, Any]]:
    """Menyaring transaksi berdasarkan nama anggota, judul, atau kode barang."""
    kata = normalisasi(kata_kunci)
    if not kata:
        return list(daftar)
    hasil = []
    for transaksi in daftar:
        gabungan = " ".join(
            (
                normalisasi(transaksi.get("id_anggota")),
                normalisasi(transaksi.get("nama_anggota")),
                normalisasi(transaksi.get("kode_barang")),
                normalisasi(transaksi.get("judul_barang")),
            )
        )
        if all(token in gabungan for token in kata.split()):
            hasil.append(transaksi)
    return hasil


def urutkan_transaksi_terbaru(
    daftar: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Mengurutkan transaksi dari tanggal pinjam terbaru."""
    return merge_sort(
        daftar,
        kunci=lambda transaksi: (
            str(transaksi.get("tanggal_pinjam", "")),
            int(transaksi.get("id", 0) or 0),
        ),
        menurun=True,
    )


def urutkan_peringkat(
    daftar: Sequence[dict[str, Any]],
    kunci_jumlah: str = "jumlah",
    kunci_nama: str = "judul",
) -> list[dict[str, Any]]:
    """Mengurutkan data laporan berdasarkan jumlah menurun lalu nama menaik."""
    return merge_sort(
        daftar,
        kunci=lambda item: (
            -int(item.get(kunci_jumlah, 0) or 0),
            normalisasi(item.get(kunci_nama)),
        ),
    )
