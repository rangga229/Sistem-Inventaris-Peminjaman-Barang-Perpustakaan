"""Pengujian aturan bisnis dan integrasi service layer dengan SQLite."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest

from database import BasisData
from layanan import LayananPerpustakaan
from logika import (
    DENDA_PER_HARI,
    MAKS_PINJAM_PER_ANGGOTA,
    KesalahanValidasi,
    format_rupiah,
    format_tanggal,
    hitung_denda,
    hitung_hari_terlambat,
    hitung_tanggal_jatuh_tempo,
    ringkas_galat,
    sisa_hari,
    status_ketersediaan,
    status_transaksi,
    validasi_anggota,
    validasi_barang,
    validasi_durasi,
    validasi_peminjaman,
    validasi_pengembalian,
)


def _barang(kode: str = "B001", stok: int = 2, tersedia: int | None = None) -> dict[str, Any]:
    """Membuat data barang valid untuk pengujian."""
    return {
        "kode": kode,
        "judul": f"Buku Uji {kode}",
        "kategori": "Teknologi",
        "penulis": "Penulis Uji",
        "tahun": 2024,
        "stok_total": stok,
        "stok_tersedia": stok if tersedia is None else tersedia,
        "lokasi_rak": "A-01",
        "kondisi": "Baik",
    }


def _anggota(id_anggota: str = "A001", aktif: bool = True) -> dict[str, Any]:
    """Membuat data anggota valid untuk pengujian."""
    return {
        "id": id_anggota,
        "nama": f"Anggota {id_anggota}",
        "kontak": "0812-0000-1111",
        "aktif": aktif,
    }


@pytest.fixture()
def layanan(tmp_path: Path) -> Any:
    """Layanan dengan database sementara kosong (tanpa data seed)."""
    basis = BasisData(tmp_path / "uji.db")
    service = LayananPerpustakaan(basis)
    try:
        yield service
    finally:
        basis.tutup()


# ------------------------------------------------------------------ logika murni
def test_hitung_jatuh_tempo_dan_denda() -> None:
    jatuh_tempo = hitung_tanggal_jatuh_tempo(date(2026, 1, 1), 7)
    assert jatuh_tempo == date(2026, 1, 8)

    assert hitung_hari_terlambat(jatuh_tempo, date(2026, 1, 8)) == 0
    assert hitung_hari_terlambat(jatuh_tempo, date(2026, 1, 7)) == 0
    assert hitung_hari_terlambat(jatuh_tempo, date(2026, 1, 10)) == 2

    assert hitung_denda(jatuh_tempo, date(2026, 1, 8)) == 0
    assert hitung_denda(jatuh_tempo, date(2026, 1, 10)) == 2 * DENDA_PER_HARI
    assert hitung_denda("2026-01-08", "2026-01-15") == 7_000


def test_format_rupiah_dan_tanggal() -> None:
    assert format_rupiah(0) == "Rp0"
    assert format_rupiah(1_000) == "Rp1.000"
    assert format_rupiah(1_250_000) == "Rp1.250.000"
    assert format_tanggal("2026-12-08") == "08 Des 2026"


def test_sisa_hari_dan_status() -> None:
    assert sisa_hari("2026-01-10", date(2026, 1, 8)) == 2
    assert sisa_hari("2026-01-08", date(2026, 1, 10)) == -2
    assert status_ketersediaan({"stok_tersedia": 1}) == "Tersedia"
    assert status_ketersediaan({"stok_tersedia": 0}) == "Habis"
    assert status_ketersediaan(None) == "Tidak ditemukan"

    assert status_transaksi({"status": "dikembalikan"}) == "Dikembalikan"
    assert "Terlambat" in status_transaksi(
        {"status": "dipinjam", "tanggal_jatuh_tempo": "2026-01-01"},
        date(2026, 1, 3),
    )


def test_validasi_barang_valid_dan_galat() -> None:
    assert validasi_barang(_barang()) == {}

    galat = validasi_barang(
        {
            "kode": "?",
            "judul": "",
            "kategori": "",
            "penulis": "",
            "tahun": "1800",
            "stok_total": "0",
            "stok_tersedia": "2",
            "lokasi_rak": "",
            "kondisi": "Hancur",
        }
    )
    for kunci in ("kode", "judul", "kategori", "penulis", "tahun", "stok_total", "lokasi_rak", "kondisi"):
        assert kunci in galat
    assert "stok_tersedia" in galat

    assert "tahun" in validasi_barang({**_barang(), "tahun": str(date.today().year + 5)})
    assert "stok_total" in validasi_barang({**_barang(), "stok_total": "99999"})


def test_validasi_anggota() -> None:
    assert validasi_anggota(_anggota()) == {}

    galat = validasi_anggota(
        {"id": "?", "nama": "Ab", "kontak": "12", "aktif": True}
    )
    assert "id" in galat
    assert "nama" in galat
    assert "kontak" in galat

    assert "kontak" in validasi_anggota({**_anggota(), "kontak": "nomor#aneh"})


def test_validasi_peminjaman() -> None:
    anggota = _anggota()
    barang = _barang()
    assert validasi_peminjaman(anggota, barang, 0) == []

    galat = validasi_peminjaman(
        {**anggota, "aktif": False}, {**barang, "stok_tersedia": 0}, 3, True, 0
    )
    assert len(galat) == 5

    assert validasi_peminjaman(None, None, 0)
    assert validasi_durasi(7) == ""
    assert "1-30" in validasi_durasi(0)
    assert "1-30" in validasi_durasi(31)


def test_validasi_pengembalian_dan_ringkasan_galat() -> None:
    assert validasi_pengembalian({"status": "dipinjam"}, "Baik") == []
    assert validasi_pengembalian({"status": "dikembalikan"}, "Baik")
    assert validasi_pengembalian(None, "Hancur")
    assert ringkas_galat({"a": "Satu", "b": "Dua"}) == "Satu Dua"
    assert ringkas_galat([]) == "Data tidak valid."


# --------------------------------------------------------------------- layanan
def test_seed_data_dummy_lengkap_dan_idempoten(tmp_path: Path) -> None:
    service = LayananPerpustakaan.dari_jalur(tmp_path / "seed.db")
    try:
        assert service.jumlah_barang() == 33
        assert service.jumlah_anggota() == 10
        transaksi = service.daftar_transaksi()
        assert len(transaksi) == 20
        assert len(service.daftar_pinjaman_aktif()) == 12
        assert service.statistik_dasbor()["terlambat"] >= 4
        assert service.statistik_dasbor()["anggota_aktif"] == 9
        for barang in service.daftar_barang():
            assert 0 <= barang["stok_tersedia"] <= barang["stok_total"]
        service.siapkan_data_awal()
        assert service.jumlah_barang() == 33
        assert len(service.daftar_transaksi()) == 20
    finally:
        service.tutup()


def test_simpan_barang_duplikat_dan_validasi(layanan: LayananPerpustakaan) -> None:
    hasil = layanan.simpan_barang(_barang())
    assert hasil["kode"] == "B001"
    assert hasil["stok_tersedia"] == 2

    with pytest.raises(KesalahanValidasi):
        layanan.simpan_barang(_barang())
    with pytest.raises(KesalahanValidasi):
        layanan.simpan_barang({**_barang("B002"), "tahun": "1800"})
    with pytest.raises(KesalahanValidasi):
        layanan.simpan_barang({**_barang("B002"), "kode": "?"})


def test_edit_stok_tidak_boleh_kurang_dari_yang_dipinjam(
    layanan: LayananPerpustakaan,
) -> None:
    layanan.simpan_barang(_barang(stok=2))
    layanan.simpan_anggota(_anggota("A001"))
    layanan.simpan_anggota(_anggota("A002"))
    transaksi = layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 1))
    assert transaksi["status"] == "dipinjam"
    layanan.pinjam_barang("A002", "B001", 7, date(2026, 1, 1))

    with pytest.raises(KesalahanValidasi) as galat:
        layanan.simpan_barang(_barang(stok=1), kode_awal="B001")
    assert "minimal 2" in galat.value.pesan

    hasil = layanan.simpan_barang(_barang(stok=4), kode_awal="B001")
    assert hasil["stok_total"] == 4
    assert hasil["stok_tersedia"] == 2


def test_pinjam_mengurangi_stok_dan_batas_tiga_barang(
    layanan: LayananPerpustakaan,
) -> None:
    for kode in ("B001", "B002", "B003", "B004"):
        layanan.simpan_barang(_barang(kode, stok=1))
    layanan.simpan_anggota(_anggota())

    for kode in ("B001", "B002", "B003"):
        layanan.pinjam_barang("A001", kode, 7, date(2026, 1, 1))

    assert layanan.ambil_barang("B001")["stok_tersedia"] == 0
    assert len(layanan.transaksi_anggota("A001")) == MAKS_PINJAM_PER_ANGGOTA
    with pytest.raises(KesalahanValidasi) as galat:
        layanan.pinjam_barang("A001", "B004", 7, date(2026, 1, 1))
    assert "Maksimal" in galat.value.pesan


def test_pinjam_ditolak_untuk_anggota_nonaktif_dan_stok_habis(
    layanan: LayananPerpustakaan,
) -> None:
    layanan.simpan_barang(_barang("B001", stok=1, tersedia=0))
    layanan.simpan_barang(_barang("B002", stok=1))
    layanan.simpan_anggota(_anggota(aktif=False))
    layanan.simpan_anggota(_anggota("A002"))

    with pytest.raises(KesalahanValidasi) as galat:
        layanan.pinjam_barang("A001", "B002", 7)
    assert "nonaktif" in galat.value.pesan

    with pytest.raises(KesalahanValidasi) as galat:
        layanan.pinjam_barang("A002", "B001", 7)
    assert "habis" in galat.value.pesan

    with pytest.raises(KesalahanValidasi):
        layanan.pinjam_barang("A999", "B002", 7)


def test_pinjam_barang_sama_ditolak(layanan: LayananPerpustakaan) -> None:
    layanan.simpan_barang(_barang(stok=2))
    layanan.simpan_anggota(_anggota())
    layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 1))
    with pytest.raises(KesalahanValidasi) as galat:
        layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 2))
    assert "sama" in galat.value.pesan

    transaksi = layanan.transaksi_anggota("A001")[0]
    layanan.kembalikan_barang(transaksi["id"], "Baik", date(2026, 1, 3))
    assert layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 4))


def test_pengembalian_menambah_stok_dan_hitung_denda(
    layanan: LayananPerpustakaan,
) -> None:
    layanan.simpan_barang(_barang(stok=2))
    layanan.simpan_anggota(_anggota())
    transaksi = layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 1))
    assert layanan.ambil_barang("B001")["stok_tersedia"] == 1

    hasil = layanan.kembalikan_barang(
        transaksi["id"], "Rusak Ringan", date(2026, 1, 10)
    )
    assert hasil["status"] == "dikembalikan"
    assert hasil["tanggal_kembali"] == "2026-01-10"
    assert hasil["hari_terlambat"] == 2
    assert hasil["denda"] == 2_000
    assert hasil["kondisi_kembali"] == "Rusak Ringan"
    assert layanan.ambil_barang("B001")["stok_tersedia"] == 2
    assert layanan.ambil_barang("B001")["kondisi"] == "Rusak Ringan"
    assert layanan.transaksi_anggota("A001") == []

    with pytest.raises(KesalahanValidasi):
        layanan.kembalikan_barang(transaksi["id"], "Baik", date(2026, 1, 11))


def test_pengembalian_tepat_waktu_tanpa_denda(layanan: LayananPerpustakaan) -> None:
    layanan.simpan_barang(_barang())
    layanan.simpan_anggota(_anggota())
    transaksi = layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 1))
    hasil = layanan.kembalikan_barang(transaksi["id"], "Baik", date(2026, 1, 8))
    assert hasil["denda"] == 0
    assert hasil["hari_terlambat"] == 0


def test_hapus_barang_dan_anggota_dengan_pinjaman_aktif(
    layanan: LayananPerpustakaan,
) -> None:
    layanan.simpan_barang(_barang())
    layanan.simpan_anggota(_anggota())
    transaksi = layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 1))

    with pytest.raises(KesalahanValidasi):
        layanan.hapus_barang("B001")
    with pytest.raises(KesalahanValidasi):
        layanan.hapus_anggota("A001")

    layanan.kembalikan_barang(transaksi["id"], "Baik", date(2026, 1, 5))
    layanan.hapus_barang("B001")
    layanan.hapus_anggota("A001")
    assert layanan.ambil_barang("B001") is None
    assert layanan.ambil_anggota("A001") is None
    riwayat = layanan.daftar_transaksi()
    assert len(riwayat) == 1
    assert riwayat[0]["judul_barang"] == "Buku Uji B001"


def test_laporan_populer_anggota_dan_keterlambatan(
    layanan: LayananPerpustakaan,
) -> None:
    layanan.simpan_barang(_barang("B001", stok=2))
    layanan.simpan_barang(_barang("B002", stok=1))
    layanan.simpan_anggota(_anggota())

    pertama = layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 1))
    layanan.kembalikan_barang(pertama["id"], "Baik", date(2026, 1, 20))
    layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 21))
    layanan.pinjam_barang("A001", "B002", 7, date(2026, 1, 5))

    populer = layanan.laporan_barang_populer()
    assert populer[0]["kode_barang"] == "B001"
    assert populer[0]["jumlah"] == 2
    assert populer[1]["kode_barang"] == "B002"

    anggota = layanan.laporan_anggota_aktif()
    assert anggota[0]["id_anggota"] == "A001"
    assert anggota[0]["jumlah"] == 3
    assert anggota[0]["aktif"] == 2

    terlambat = layanan.laporan_keterlambatan(date(2026, 1, 30))
    assert len(terlambat) == 2
    assert terlambat[0]["hari_terlambat"] >= terlambat[1]["hari_terlambat"]


def test_statistik_dasbor_dan_pencarian(layanan: LayananPerpustakaan) -> None:
    layanan.simpan_barang(_barang("B001", stok=2))
    layanan.simpan_barang(_barang("B002", stok=1))
    layanan.simpan_anggota(_anggota())
    layanan.pinjam_barang("A001", "B001", 7, date(2026, 1, 1))

    statistik = layanan.statistik_dasbor(date(2026, 1, 10))
    assert statistik["total_judul"] == 2
    assert statistik["total_eksemplar"] == 3
    assert statistik["stok_tersedia"] == 2
    assert statistik["sedang_dipinjam"] == 1
    assert statistik["terlambat"] == 1
    assert statistik["anggota_aktif"] == 1
    assert statistik["denda_estimasi"] == 2_000

    hasil = layanan.daftar_barang("uji b001")
    assert len(hasil) == 1
    assert hasil[0]["kode"] == "B001"
    assert [item["kode"] for item in layanan.daftar_barang(status="dipinjam")] == ["B001"]
    assert len(layanan.daftar_barang(status="tersedia")) == 2
    assert layanan.cari_judul_persis("Buku Uji B002") is not None
