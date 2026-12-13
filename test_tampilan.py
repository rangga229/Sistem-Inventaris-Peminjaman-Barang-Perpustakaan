"""Pengujian antarmuka Textual secara headless menggunakan Pilot."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Awaitable, Callable

from textual.widgets import Button, ContentSwitcher, DataTable, Input, Select, Static, TabbedContent

from tampilan import (
    AplikasiPerpustakaan,
    ModalBarang,
    ModalKonfirmasi,
    ModalPesan,
)


def _jalankan(
    tmp_path: Path,
    skenario: Callable[[AplikasiPerpustakaan, Any], Awaitable[None]],
    ukuran: tuple[int, int] = (120, 40),
) -> None:
    """Menjalankan skenario async pada aplikasi Textual headless."""

    async def bungkus() -> None:
        app = AplikasiPerpustakaan(jalur_db=tmp_path / "aplikasi.db")
        async with app.run_test(size=ukuran) as pilot:
            await pilot.pause()
            await skenario(app, pilot)

    asyncio.run(bungkus())


def test_dashboard_tampil_dan_terisi(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        assert app.layanan is not None
        assert app.layanan.jumlah_barang() == 33
        assert app.layanan.jumlah_anggota() == 10
        statistik = app.layanan.statistik_dasbor()
        assert statistik["sedang_dipinjam"] == 12
        assert statistik["terlambat"] >= 4
        assert statistik["grafik_kategori"]

        svg = app.export_screenshot()
        assert "Hoot" in svg
        assert "Maskot" in svg
        assert "Total" in svg

        sidebar = app.query_one("#sidebar")
        assert not sidebar.has_class("-sempit")

    _jalankan(tmp_path, skenario)


def test_inventaris_pencarian_dan_filter(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        await pilot.press("2")
        await pilot.pause()
        assert app.query_one("#konten", ContentSwitcher).current == "panel-inventaris"

        tabel = app.query_one("#tabel-barang", DataTable)
        assert tabel.row_count == 33

        app.query_one("#cari-barang", Input).value = "algoritma"
        await pilot.click("#btn-cari-barang")
        await pilot.pause()
        assert tabel.row_count == 1

        await pilot.click("#btn-reset-barang")
        await pilot.pause()
        assert tabel.row_count == 33

        app.query_one("#filter-kategori", Select).value = "Fiksi"
        await pilot.pause()
        assert tabel.row_count == 6

        app.query_one("#filter-kategori", Select).value = "semua"
        app.query_one("#filter-status-barang", Select).value = "dipinjam"
        await pilot.pause()
        assert tabel.row_count == 12

        app.query_one("#filter-status-barang", Select).value = "habis"
        await pilot.pause()
        assert tabel.row_count == 0

    _jalankan(tmp_path, skenario)


def test_navigasi_keyboard_dan_mouse(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        for tombol, panel in (
            ("2", "panel-inventaris"),
            ("3", "panel-anggota"),
            ("4", "panel-pinjam"),
            ("5", "panel-kembali"),
            ("6", "panel-laporan"),
            ("1", "panel-dasbor"),
        ):
            await pilot.press(tombol)
            await pilot.pause()
            assert app.query_one("#konten", ContentSwitcher).current == panel

        await pilot.click("#nav-anggota")
        await pilot.pause()
        assert app.query_one("#konten", ContentSwitcher).current == "panel-anggota"
        assert app.query_one("#nav-anggota", Button).has_class("-aktif")
        assert not app.query_one("#nav-dasbor", Button).has_class("-aktif")

        # Klik baris tabel harus memilih data dan mengaktifkan tombol aksi.
        await pilot.click("#nav-inventaris")
        await pilot.pause()
        tabel = app.query_one("#tabel-barang", DataTable)
        await pilot.click(tabel, offset=(2, 3))
        await pilot.pause()
        assert app.query_one("#panel-inventaris").kode_terpilih is not None
        assert not app.query_one("#btn-edit-barang", Button).disabled
        await pilot.click("#btn-edit-barang")
        await pilot.pause()
        assert isinstance(app.screen, ModalBarang)
        await pilot.press("escape")
        await pilot.pause()

    _jalankan(tmp_path, skenario)


def test_modal_tambah_barang_validasi_dan_simpan(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        await pilot.press("2")
        await pilot.pause()
        await pilot.click("#btn-tambah-barang")
        await pilot.pause()
        assert isinstance(app.screen, ModalBarang)

        await pilot.click("#barang-simpan")
        await pilot.pause()
        pesan = str(app.screen.query_one("#pesan-galat", Static).render())
        assert "wajib" in pesan.lower()

        nilai = {
            "#barang-kode": "B099",
            "#barang-judul": "Buku Uji Otomatis",
            "#barang-kategori": "Teknologi",
            "#barang-penulis": "Penguji",
            "#barang-tahun": "2024",
            "#barang-total": "2",
            "#barang-tersedia": "2",
            "#barang-rak": "Z-01",
        }
        for selektor, isi in nilai.items():
            app.screen.query_one(selektor, Input).value = isi
        app.screen.query_one("#barang-kondisi", Select).value = "Baik"
        await pilot.pause()
        await pilot.click("#barang-simpan")
        await pilot.pause()

        assert not isinstance(app.screen, ModalBarang)
        barang = app.layanan.ambil_barang("B099")
        assert barang is not None
        assert barang["judul"] == "Buku Uji Otomatis"
        assert app.query_one("#tabel-barang", DataTable).row_count == 34

    _jalankan(tmp_path, skenario)


def test_hapus_barang_dengan_konfirmasi(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        await pilot.press("2")
        await pilot.pause()
        tabel = app.query_one("#tabel-barang", DataTable)
        tabel.focus()
        tabel.move_cursor(row=tabel.get_row_index("B033"))
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        await pilot.click("#btn-hapus-barang")
        await pilot.pause()
        assert isinstance(app.screen, ModalKonfirmasi)

        await pilot.click("#konfirmasi-ya")
        await pilot.pause()
        assert app.layanan.ambil_barang("B033") is None
        assert app.query_one("#tabel-barang", DataTable).row_count == 32

    _jalankan(tmp_path, skenario)


def test_alur_pinjam_dan_kembali_lewat_ui(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        await pilot.click("#nav-pinjam")
        await pilot.pause()
        app.query_one("#pilih-anggota", Select).value = "A009"
        app.query_one("#pilih-barang", Select).value = "B033"
        await pilot.pause()
        await pilot.click("#btn-pinjam")
        await pilot.pause()

        assert isinstance(app.screen, ModalPesan)
        assert app.screen.judul == "Peminjaman Berhasil"
        await pilot.click("#pesan-ok")
        await pilot.pause()
        assert app.layanan.ambil_barang("B033")["stok_tersedia"] == 3

        pinjaman = [
            item
            for item in app.layanan.daftar_pinjaman_aktif()
            if item["kode_barang"] == "B033"
        ]
        assert len(pinjaman) == 1
        id_transaksi = pinjaman[0]["id"]

        await pilot.click("#nav-kembali")
        await pilot.pause()
        tabel = app.query_one("#tabel-kembali", DataTable)
        tabel.focus()
        tabel.move_cursor(row=tabel.get_row_index(str(id_transaksi)))
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        await pilot.click("#btn-kembalikan")
        await pilot.pause()
        assert isinstance(app.screen, ModalKonfirmasi)
        await pilot.click("#konfirmasi-ya")
        await pilot.pause()

        assert isinstance(app.screen, ModalPesan)
        assert app.screen.judul == "Pengembalian Selesai"
        await pilot.click("#pesan-ok")
        await pilot.pause()
        assert app.layanan.ambil_barang("B033")["stok_tersedia"] == 4
        assert len(app.layanan.daftar_pinjaman_aktif()) == 12

    _jalankan(tmp_path, skenario)


def test_laporan_filter_dan_tab(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        await pilot.press("6")
        await pilot.pause()
        assert app.query_one("#tabel-riwayat", DataTable).row_count == 20
        assert app.query_one("#tabel-populer", DataTable).row_count == 19
        assert app.query_one("#tabel-anggota-aktif", DataTable).row_count == 9
        assert app.query_one("#tabel-terlambat", DataTable).row_count >= 4

        app.query_one("#filter-riwayat", Select).value = "terlambat"
        await pilot.pause()
        assert app.query_one("#tabel-riwayat", DataTable).row_count >= 4

        app.query_one("#filter-riwayat", Select).value = "semua"
        app.query_one("#cari-riwayat", Input).value = "Rina"
        await pilot.press("enter")
        await pilot.pause()
        assert app.query_one("#tabel-riwayat", DataTable).row_count == 3

        tab = app.query_one("#tab-laporan", TabbedContent)
        tab.active = "tab-populer"
        await pilot.pause()
        assert tab.active == "tab-populer"
        assert app.query_one("#tabel-populer", DataTable).row_count == 19

    _jalankan(tmp_path, skenario)


def test_terminal_kecil_tetap_berjalan(tmp_path: Path) -> None:
    async def skenario(app: AplikasiPerpustakaan, pilot: Any) -> None:
        assert app.query_one("#sidebar").has_class("-sempit")
        for tombol, panel in (
            ("2", "panel-inventaris"),
            ("4", "panel-pinjam"),
            ("6", "panel-laporan"),
        ):
            await pilot.press(tombol)
            await pilot.pause()
            assert app.query_one("#konten", ContentSwitcher).current == panel

    _jalankan(tmp_path, skenario, ukuran=(80, 24))
