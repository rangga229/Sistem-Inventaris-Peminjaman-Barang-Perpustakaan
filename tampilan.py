"""Seluruh komponen tampilan Textual: aplikasi, panel, tabel, dan modal.

Lapisan ini tidak pernah menjalankan SQL. Semua data diambil melalui
``LayananPerpustakaan`` agar aturan bisnis tetap terpusat.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Optional

from rich import box
from rich.console import Group, RenderableType
from rich.panel import Panel as PanelRich
from rich.progress_bar import ProgressBar
from rich.table import Table as TabelRich
from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    ContentSwitcher,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    Select,
    Static,
    Switch,
    TabbedContent,
    TabPane,
)

from logika import (
    DENDA_PER_HARI,
    DURASI_DEFAULT_HARI,
    KONDISI_BARANG,
    MAKS_DURASI_HARI,
    MAKS_PINJAM_PER_ANGGOTA,
    KesalahanValidasi,
    format_rupiah,
    format_tanggal,
    hitung_denda,
    hitung_tanggal_jatuh_tempo,
)
from maskot import (
    MASKOT_RINGKAS,
    ambil_maskot,
    label_maskot,
)

NAVIGASI: tuple[tuple[str, str, str], ...] = (
    ("dasbor", "▤  Dasbor", "Ringkasan"),
    ("inventaris", "▦  Inventaris", "Kelola barang"),
    ("anggota", "◉  Anggota", "Kelola anggota"),
    ("pinjam", "↗  Pinjam", "Catat pinjam"),
    ("kembali", "↩  Kembali", "Catat kembali"),
    ("laporan", "▥  Laporan", "Riwayat & laporan"),
)

FILTER_STATUS_BARANG: tuple[tuple[str, str], ...] = (
    ("Semua status", "semua"),
    ("Tersedia", "tersedia"),
    ("Stok habis", "habis"),
    ("Sedang dipinjam", "dipinjam"),
)

FILTER_STATUS_ANGGOTA: tuple[tuple[str, str], ...] = (
    ("Semua anggota", "semua"),
    ("Aktif saja", "aktif"),
    ("Nonaktif saja", "nonaktif"),
)

FILTER_RIWAYAT: tuple[tuple[str, str], ...] = (
    ("Semua transaksi", "semua"),
    ("Sedang dipinjam", "dipinjam"),
    ("Sudah kembali", "dikembalikan"),
    ("Terlambat", "terlambat"),
)


# --------------------------------------------------------------------- pembantu
def _teks(nilai: Any, gaya: str = "") -> Text:
    """Membuat Rich Text dari nilai apa pun tanpa risiko markup."""
    return Text(str(nilai), style=gaya)


def _warna_kondisi(kondisi: str) -> str:
    """Menentukan warna tampilan berdasarkan kondisi barang."""
    return {
        "Baik": "#34d399",
        "Rusak Ringan": "#fbbf24",
        "Rusak Berat": "#f87171",
    }.get(kondisi, "#e2e8f0")


def _siapkan_kolom(tabel: DataTable, kolom: tuple[str, ...]) -> None:
    """Menambahkan kolom hanya sekali pada DataTable."""
    if not tabel.ordered_columns:
        tabel.add_columns(*kolom)


def _kartu(judul: str, nilai: str, keterangan: str, warna: str) -> PanelRich:
    """Membuat kartu statistik kecil untuk dashboard."""
    isi = Text()
    isi.append(nilai, style=f"bold {warna}")
    isi.append("\n")
    isi.append(keterangan, style="#94a3b8")
    return PanelRich(
        isi,
        title=judul,
        title_align="left",
        border_style=warna,
        padding=(0, 1),
        expand=True,
    )


def _render_dasbor(statistik: dict[str, Any], lebar: int) -> RenderableType:
    """Menyusun dashboard Rich: kartu, maskot, grafik batang, aktivitas."""
    kartu = [
        _kartu("Total Judul", str(statistik["total_judul"]), "judul terdaftar", "#38bdf8"),
        _kartu("Total Eksemplar", str(statistik["total_eksemplar"]), "stok fisik", "#a78bfa"),
        _kartu("Stok Tersedia", str(statistik["stok_tersedia"]), "siap dipinjam", "#34d399"),
        _kartu("Sedang Dipinjam", str(statistik["sedang_dipinjam"]), "transaksi aktif", "#fbbf24"),
        _kartu("Terlambat", str(statistik["terlambat"]), "perlu ditagih", "#f87171"),
        _kartu(
            "Anggota",
            f"{statistik['anggota_aktif']}/{statistik['total_anggota']}",
            "aktif / total",
            "#22d3ee",
        ),
    ]
    kolom_kartu = 3 if lebar >= 88 else 2
    grid_kartu = TabelRich.grid(expand=True, padding=(0, 1))
    for _ in range(kolom_kartu):
        grid_kartu.add_column(ratio=1)
    for awal in range(0, len(kartu), kolom_kartu):
        potongan = kartu[awal : awal + kolom_kartu]
        while len(potongan) < kolom_kartu:
            potongan.append(Text(""))
        grid_kartu.add_row(*potongan)

    maskot_teks = Text(ambil_maskot("dasbor"), style="#38bdf8")
    info = Text()
    info.append("\nHari ini: ", style="#94a3b8")
    info.append(format_tanggal(statistik["hari_ini"]), style="bold #e2e8f0")
    info.append(
        f"\nAturan: maks {MAKS_PINJAM_PER_ANGGOTA} barang • "
        f"{DURASI_DEFAULT_HARI} hari • denda {format_rupiah(DENDA_PER_HARI)}/hari",
        style="#94a3b8",
    )
    if statistik["terlambat"]:
        info.append(
            f"\nEstimasi denda berjalan: {format_rupiah(statistik['denda_estimasi'])}",
            style="bold #fbbf24",
        )
    panel_maskot = PanelRich(
        Group(maskot_teks, info),
        title="Maskot Pustakawan",
        border_style="#a78bfa",
        padding=(0, 1),
        expand=True,
    )

    grafik = statistik.get("grafik_kategori", [])
    tabel_grafik = TabelRich(
        box=box.SIMPLE_HEAD,
        expand=True,
        show_edge=False,
        pad_edge=False,
        header_style="bold #7dd3fc",
    )
    tabel_grafik.add_column("Kategori", style="#e2e8f0", no_wrap=True)
    tabel_grafik.add_column("Stok tersedia", ratio=1)
    tabel_grafik.add_column("Total", justify="right", style="#94a3b8")
    maksimal = max((int(item["total"]) for item in grafik), default=1) or 1
    lebar_bar = max(10, min(34, lebar // 5))
    for item in grafik[:9]:
        tabel_grafik.add_row(
            str(item["kategori"]),
            ProgressBar(
                total=maksimal,
                completed=int(item["tersedia"]),
                width=lebar_bar,
                complete_style="#38bdf8",
                style="#1e293b",
                finished_style="#34d399",
            ),
            f"{item['tersedia']}/{item['total']}",
        )
    if not grafik:
        tabel_grafik.add_row("Belum ada data", "", "0/0")
    panel_grafik = PanelRich(
        tabel_grafik,
        title="Stok Tersedia per Kategori",
        border_style="#38bdf8",
        padding=(0, 1),
        expand=True,
    )

    if lebar >= 108:
        atas = TabelRich.grid(expand=True, padding=(0, 1))
        atas.add_column(ratio=1)
        atas.add_column(ratio=2)
        atas.add_row(panel_maskot, panel_grafik)
        bagian_atas: RenderableType = atas
    else:
        bagian_atas = Group(panel_maskot, panel_grafik)

    tabel_terbaru = TabelRich(
        box=box.SIMPLE,
        expand=True,
        show_edge=False,
        pad_edge=False,
        header_style="bold #7dd3fc",
    )
    tabel_terbaru.add_column("ID", justify="right", style="#64748b", width=4)
    tabel_terbaru.add_column("Anggota", style="#e2e8f0")
    tabel_terbaru.add_column("Barang", style="#e2e8f0")
    tabel_terbaru.add_column("Status", style="#94a3b8")
    tabel_terbaru.add_column("Jatuh tempo", style="#94a3b8")
    for transaksi in statistik.get("aktivitas_terbaru", []):
        warna = (
            "#f87171"
            if transaksi["terlambat"]
            else "#34d399"
            if transaksi["status"] == "dipinjam"
            else "#94a3b8"
        )
        tabel_terbaru.add_row(
            str(transaksi["id"]),
            str(transaksi["nama_anggota"]),
            str(transaksi["judul_barang"]),
            Text(str(transaksi["label_status"]), style=warna),
            format_tanggal(transaksi["tanggal_jatuh_tempo"]),
        )
    if not statistik.get("aktivitas_terbaru"):
        tabel_terbaru.add_row("", "Belum ada transaksi", "", "", "")
    panel_terbaru = PanelRich(
        tabel_terbaru,
        title="Peminjaman Terbaru",
        border_style="#334155",
        padding=(0, 1),
        expand=True,
    )

    judul = Text()
    judul.append("Ringkasan Perpustakaan  ", style="bold #f8fafc")
    judul.append(format_tanggal(statistik["hari_ini"]), style="#7dd3fc")
    return Group(judul, grid_kartu, bagian_atas, panel_terbaru)


# ----------------------------------------------------------------------- modal
class ModalBarang(ModalScreen[Optional[dict[str, Any]]]):
    """Form tambah/ubah barang dengan validasi dari lapisan bisnis."""

    BINDINGS = [Binding("escape", "batal", "Batal")]

    def __init__(
        self,
        layanan: Any,
        data_awal: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__()
        self.layanan = layanan
        self.data_awal = data_awal or {}
        self.mode_ubah = bool(data_awal)

    def compose(self) -> ComposeResult:
        data = self.data_awal
        judul = "Ubah Barang" if self.mode_ubah else "Tambah Barang Baru"
        kondisi = str(data.get("kondisi") or "Baik")
        with Vertical(classes="kotak-modal kotak-form"):
            yield Static(judul, classes="judul-modal")
            yield Static(
                "Kode tidak dapat diubah saat menyunting."
                if self.mode_ubah
                else "Isi seluruh data barang dengan benar.",
                classes="subjudul-modal",
            )
            with VerticalScroll(classes="isi-modal"):
                with Grid(classes="formulir"):
                    yield Label("Kode Barang")
                    yield Input(
                        value=str(data.get("kode", "")),
                        placeholder="Contoh: B034",
                        max_length=12,
                        disabled=self.mode_ubah,
                        id="barang-kode",
                    )
                    yield Label("Judul")
                    yield Input(
                        value=str(data.get("judul", "")),
                        placeholder="Judul buku/barang",
                        max_length=100,
                        id="barang-judul",
                    )
                    yield Label("Kategori")
                    yield Input(
                        value=str(data.get("kategori", "")),
                        placeholder="Contoh: Teknologi",
                        max_length=30,
                        id="barang-kategori",
                    )
                    yield Label("Penulis / Merk")
                    yield Input(
                        value=str(data.get("penulis", "")),
                        placeholder="Nama penulis atau merk",
                        max_length=60,
                        id="barang-penulis",
                    )
                    yield Label("Tahun")
                    yield Input(
                        value=str(data.get("tahun", "")),
                        placeholder=str(date.today().year),
                        type="integer",
                        max_length=4,
                        id="barang-tahun",
                    )
                    yield Label("Stok Total")
                    yield Input(
                        value=str(data.get("stok_total", "")),
                        placeholder="Jumlah seluruh eksemplar",
                        type="integer",
                        max_length=4,
                        id="barang-total",
                    )
                    yield Label("Stok Tersedia")
                    yield Input(
                        value=str(data.get("stok_tersedia", "")),
                        placeholder="Kosongkan = sama dengan stok total",
                        type="integer",
                        max_length=4,
                        disabled=self.mode_ubah,
                        id="barang-tersedia",
                    )
                    yield Label("Lokasi Rak")
                    yield Input(
                        value=str(data.get("lokasi_rak", "")),
                        placeholder="Contoh: A-01",
                        max_length=20,
                        id="barang-rak",
                    )
                    yield Label("Kondisi")
                    yield Select(
                        [(nama, nama) for nama in KONDISI_BARANG],
                        value=kondisi,
                        allow_blank=False,
                        id="barang-kondisi",
                    )
                yield Static("", id="pesan-galat")
                if self.mode_ubah:
                    yield Static(
                        "Stok tersedia dihitung otomatis: stok total - jumlah dipinjam.",
                        classes="catatan-modal",
                    )
            with Horizontal(classes="baris-tombol-modal"):
                yield Button("Simpan", id="barang-simpan", variant="success")
                yield Button("Batal", id="barang-batal", variant="error")

    def on_mount(self) -> None:
        fokus = "#barang-judul" if self.mode_ubah else "#barang-kode"
        self.query_one(fokus, Input).focus()

    def _tampilkan_galat(self, pesan: str) -> None:
        self.query_one("#pesan-galat", Static).update(
            Text(f"{MASKOT_RINGKAS['galat']}  {pesan}", style="bold #f87171")
        )

    def _simpan(self) -> None:
        kondisi = self.query_one("#barang-kondisi", Select).value
        data = {
            "kode": self.query_one("#barang-kode", Input).value,
            "judul": self.query_one("#barang-judul", Input).value,
            "kategori": self.query_one("#barang-kategori", Input).value,
            "penulis": self.query_one("#barang-penulis", Input).value,
            "tahun": self.query_one("#barang-tahun", Input).value,
            "stok_total": self.query_one("#barang-total", Input).value,
            "stok_tersedia": self.query_one("#barang-tersedia", Input).value,
            "lokasi_rak": self.query_one("#barang-rak", Input).value,
            "kondisi": str(kondisi) if kondisi is not Select.NULL else "Baik",
        }
        try:
            hasil = self.layanan.simpan_barang(
                data,
                kode_awal=str(self.data_awal.get("kode")) if self.mode_ubah else None,
            )
        except KesalahanValidasi as galat:
            self._tampilkan_galat(" • ".join(galat.daftar_pesan()))
            peta_fokus = {
                "kode": "#barang-kode",
                "judul": "#barang-judul",
                "kategori": "#barang-kategori",
                "penulis": "#barang-penulis",
                "tahun": "#barang-tahun",
                "stok_total": "#barang-total",
                "stok_tersedia": "#barang-tersedia",
                "lokasi_rak": "#barang-rak",
            }
            for kunci in galat.kesalahan:
                if kunci in peta_fokus:
                    self.query_one(peta_fokus[kunci], Input).focus()
                    break
        except Exception as galat:  # jaring pengaman agar UI tidak crash
            self._tampilkan_galat(f"Terjadi kesalahan tak terduga: {galat}")
        else:
            self.dismiss(hasil)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "barang-simpan":
            self._simpan()
        elif event.button.id == "barang-batal":
            self.dismiss(None)

    def action_batal(self) -> None:
        self.dismiss(None)


class ModalAnggota(ModalScreen[Optional[dict[str, Any]]]):
    """Form tambah/ubah anggota."""

    BINDINGS = [Binding("escape", "batal", "Batal")]

    def __init__(
        self,
        layanan: Any,
        data_awal: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__()
        self.layanan = layanan
        self.data_awal = data_awal or {}
        self.mode_ubah = bool(data_awal)

    def compose(self) -> ComposeResult:
        data = self.data_awal
        judul = "Ubah Anggota" if self.mode_ubah else "Tambah Anggota Baru"
        with Vertical(classes="kotak-modal kotak-form-anggota"):
            yield Static(judul, classes="judul-modal")
            yield Static(
                "ID tidak dapat diubah saat menyunting."
                if self.mode_ubah
                else "Anggota baru otomatis berstatus aktif.",
                classes="subjudul-modal",
            )
            with VerticalScroll(classes="isi-modal"):
                with Grid(classes="formulir"):
                    yield Label("ID Anggota")
                    yield Input(
                        value=str(data.get("id", "")),
                        placeholder="Contoh: A011",
                        max_length=10,
                        disabled=self.mode_ubah,
                        id="anggota-id",
                    )
                    yield Label("Nama Lengkap")
                    yield Input(
                        value=str(data.get("nama", "")),
                        placeholder="Nama anggota",
                        max_length=60,
                        id="anggota-nama",
                    )
                    yield Label("Kontak")
                    yield Input(
                        value=str(data.get("kontak", "")),
                        placeholder="Nomor HP atau email",
                        max_length=50,
                        id="anggota-kontak",
                    )
                    yield Label("Status")
                    with Horizontal(classes="baris-switch"):
                        yield Switch(
                            value=bool(data.get("aktif", True)),
                            id="anggota-aktif",
                        )
                        yield Static("Anggota aktif", classes="label-switch")
                yield Static("", id="pesan-galat")
            with Horizontal(classes="baris-tombol-modal"):
                yield Button("Simpan", id="anggota-simpan", variant="success")
                yield Button("Batal", id="anggota-batal", variant="error")

    def on_mount(self) -> None:
        fokus = "#anggota-nama" if self.mode_ubah else "#anggota-id"
        self.query_one(fokus, Input).focus()

    def _tampilkan_galat(self, pesan: str) -> None:
        self.query_one("#pesan-galat", Static).update(
            Text(f"{MASKOT_RINGKAS['galat']}  {pesan}", style="bold #f87171")
        )

    def _simpan(self) -> None:
        data = {
            "id": self.query_one("#anggota-id", Input).value,
            "nama": self.query_one("#anggota-nama", Input).value,
            "kontak": self.query_one("#anggota-kontak", Input).value,
            "aktif": self.query_one("#anggota-aktif", Switch).value,
        }
        try:
            hasil = self.layanan.simpan_anggota(
                data,
                id_awal=str(self.data_awal.get("id")) if self.mode_ubah else None,
            )
        except KesalahanValidasi as galat:
            self._tampilkan_galat(" • ".join(galat.daftar_pesan()))
            peta_fokus = {
                "id": "#anggota-id",
                "nama": "#anggota-nama",
                "kontak": "#anggota-kontak",
            }
            for kunci in galat.kesalahan:
                if kunci in peta_fokus:
                    self.query_one(peta_fokus[kunci], Input).focus()
                    break
        except Exception as galat:
            self._tampilkan_galat(f"Terjadi kesalahan tak terduga: {galat}")
        else:
            self.dismiss(hasil)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "anggota-simpan":
            self._simpan()
        elif event.button.id == "anggota-batal":
            self.dismiss(None)

    def action_batal(self) -> None:
        self.dismiss(None)


class ModalKonfirmasi(ModalScreen[bool]):
    """Dialog konfirmasi Ya/Batal sebelum tindakan destruktif."""

    BINDINGS = [Binding("escape", "batal", "Batal")]

    def __init__(
        self,
        judul: str,
        pesan: str,
        teks_ya: str = "Ya, lanjutkan",
        jenis: str = "galat",
    ) -> None:
        super().__init__()
        self.judul = judul
        self.pesan = pesan
        self.teks_ya = teks_ya
        self.jenis = jenis

    def compose(self) -> ComposeResult:
        with Vertical(classes="kotak-modal kotak-konfirmasi"):
            yield Static(self.judul, classes="judul-modal")
            yield Static(
                Text(ambil_maskot(self.jenis), style="#fbbf24"),
                classes="maskot-kecil",
            )
            yield Static(Text(self.pesan), classes="teks-pesan")
            with Horizontal(classes="baris-tombol-modal"):
                yield Button(self.teks_ya, id="konfirmasi-ya", variant="error")
                yield Button("Batal", id="konfirmasi-batal", variant="default")

    def on_mount(self) -> None:
        self.query_one("#konfirmasi-batal", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "konfirmasi-ya":
            self.dismiss(True)
        elif event.button.id == "konfirmasi-batal":
            self.dismiss(False)

    def action_batal(self) -> None:
        self.dismiss(False)


class ModalPesan(ModalScreen[None]):
    """Modal pesan dengan maskot ASCII untuk sukses, galat, atau bantuan."""

    BINDINGS = [Binding("escape", "tutup", "Tutup")]

    def __init__(self, judul: str, pesan: str, jenis: str = "info") -> None:
        super().__init__()
        self.judul = judul
        self.pesan = pesan
        self.jenis = jenis

    def compose(self) -> ComposeResult:
        with Vertical(classes="kotak-modal kotak-pesan"):
            yield Static(self.judul, classes="judul-modal")
            with VerticalScroll(classes="isi-pesan"):
                yield Static(
                    Text(ambil_maskot(self.jenis), style="#38bdf8"),
                    classes="maskot-modal",
                )
                yield Static(Text(self.pesan), classes="teks-pesan")
            with Horizontal(classes="baris-tombol-modal"):
                yield Button("OK", id="pesan-ok", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#pesan-ok", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "pesan-ok":
            self.dismiss(None)

    def action_tutup(self) -> None:
        self.dismiss(None)


# ----------------------------------------------------------------------- panel
class PanelDasbor(VerticalScroll):
    """Dashboard ringkasan dengan kartu statistik, grafik, dan maskot."""

    def __init__(self) -> None:
        super().__init__(id="panel-dasbor", classes="panel")
        self._lebar_terakhir = 0

    def compose(self) -> ComposeResult:
        with Horizontal(classes="baris-aksi"):
            yield Button("↗  Pinjam Barang", id="dasbor-pinjam", variant="primary")
            yield Button("↩  Pengembalian", id="dasbor-kembali", variant="warning")
            yield Button("⟳  Segarkan", id="dasbor-refresh", variant="default")
        yield Static("", id="isi-dasbor")

    def on_mount(self) -> None:
        self._lebar_terakhir = self.size.width
        self.call_after_refresh(self.segarkan)

    def on_resize(self, event: Resize) -> None:
        if abs(event.size.width - self._lebar_terakhir) >= 8:
            self._lebar_terakhir = event.size.width
            if getattr(self.app, "layanan", None):
                self.segarkan()

    def segarkan(self) -> None:
        """Memuat ulang seluruh isi dashboard."""
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        try:
            statistik = layanan.statistik_dasbor()
            lebar = self.size.width or 100
            self.query_one("#isi-dasbor", Static).update(
                _render_dasbor(statistik, lebar)
            )
        except Exception as galat:
            self.query_one("#isi-dasbor", Static).update(
                Text(f"Gagal memuat dashboard: {galat}", style="#f87171")
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        id_tombol = event.button.id or ""
        if id_tombol == "dasbor-pinjam":
            self.app.action_buka("pinjam")
        elif id_tombol == "dasbor-kembali":
            self.app.action_buka("kembali")
        elif id_tombol == "dasbor-refresh":
            self.segarkan()
            self.app.beri_info("Dashboard dimuat ulang.")


class PanelInventaris(Vertical):
    """Panel CRUD inventaris barang."""

    def __init__(self) -> None:
        super().__init__(id="panel-inventaris", classes="panel")
        self.kode_terpilih: Optional[str] = None
        self._daftar: dict[str, dict[str, Any]] = {}
        self._mengisi_filter = False
        self._total = 0

    def compose(self) -> ComposeResult:
        yield Static("Inventaris Barang", classes="judul-panel")
        with Horizontal(classes="baris-cari"):
            yield Input(
                placeholder="Cari judul, penulis, kode, atau kategori…",
                id="cari-barang",
            )
            yield Button("Cari", id="btn-cari-barang", variant="primary")
            yield Button("Reset", id="btn-reset-barang", variant="default")
        with Horizontal(classes="baris-filter"):
            yield Label("Filter:", classes="label-filter")
            yield Select(
                [("Semua kategori", "semua")],
                value="semua",
                allow_blank=False,
                id="filter-kategori",
                classes="filter",
            )
            yield Select(
                list(FILTER_STATUS_BARANG),
                value="semua",
                allow_blank=False,
                id="filter-status-barang",
                classes="filter",
            )
        with Horizontal(classes="baris-aksi"):
            yield Button("+ Tambah", id="btn-tambah-barang", variant="success")
            yield Button("Edit", id="btn-edit-barang", variant="warning", disabled=True)
            yield Button("Hapus", id="btn-hapus-barang", variant="error", disabled=True)
            yield Button("⟳ Muat Ulang", id="btn-muat-barang", variant="default")
        yield DataTable(
            id="tabel-barang",
            cursor_type="row",
            zebra_stripes=True,
        )
        yield Static("", id="info-barang", classes="keterangan")

    def on_mount(self) -> None:
        _siapkan_kolom(
            self.query_one("#tabel-barang", DataTable),
            (
                "Kode",
                "Judul",
                "Kategori",
                "Penulis/Merk",
                "Tahun",
                "Total",
                "Tersedia",
                "Rak",
                "Kondisi",
            ),
        )

    def _muat_filter(self, layanan: Any) -> None:
        select = self.query_one("#filter-kategori", Select)
        nilai = select.value
        self._mengisi_filter = True
        try:
            opsi = [("Semua kategori", "semua")] + [
                (kategori, kategori) for kategori in layanan.daftar_kategori()
            ]
            select.set_options(opsi)
            if nilai is not Select.NULL and str(nilai) != "":
                select.value = nilai
            else:
                select.value = "semua"
        finally:
            self._mengisi_filter = False

    def segarkan(self) -> None:
        """Menerapkan filter, mengambil data dari layanan, lalu mengisi tabel."""
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        try:
            self._muat_filter(layanan)
            kategori = self.query_one("#filter-kategori", Select).value
            status = self.query_one("#filter-status-barang", Select).value
            kata = self.query_one("#cari-barang", Input).value
            kategori_nilai = None if kategori is Select.NULL else str(kategori)
            status_nilai = None if status is Select.NULL else str(status)
            hasil = layanan.daftar_barang(kata, kategori_nilai, status_nilai)
            self._total = layanan.jumlah_barang()
        except Exception as galat:
            self.query_one("#info-barang", Static).update(
                Text(f"Gagal memuat barang: {galat}", style="#f87171")
            )
            return

        self._daftar = {str(item["kode"]): item for item in hasil}
        self.kode_terpilih = None
        tabel = self.query_one("#tabel-barang", DataTable)
        tabel.clear()
        for item in hasil:
            tersedia = int(item["stok_tersedia"])
            tabel.add_row(
                _teks(item["kode"], "bold #7dd3fc"),
                _teks(item["judul"]),
                _teks(item["kategori"], "#c4b5fd"),
                _teks(item["penulis"], "#94a3b8"),
                _teks(item["tahun"], "#94a3b8"),
                _teks(item["stok_total"], "#94a3b8"),
                _teks(tersedia, "#34d399" if tersedia > 0 else "#f87171"),
                _teks(item["lokasi_rak"], "#94a3b8"),
                _teks(item["kondisi"], _warna_kondisi(str(item["kondisi"]))),
                key=str(item["kode"]),
            )
        self.query_one("#btn-edit-barang", Button).disabled = True
        self.query_one("#btn-hapus-barang", Button).disabled = True
        info = Text()
        info.append(f"Menampilkan {len(hasil)} dari {self._total} judul.", style="#94a3b8")
        info.append("  Pilih baris lalu klik Edit/Hapus.", style="#64748b")
        self.query_one("#info-barang", Static).update(info)

    @on(Select.Changed, "#filter-kategori")
    def _kategori_berubah(self, event: Select.Changed) -> None:
        if not self._mengisi_filter:
            self.segarkan()

    @on(Select.Changed, "#filter-status-barang")
    def _status_berubah(self, event: Select.Changed) -> None:
        self.segarkan()

    @on(Input.Submitted, "#cari-barang")
    def _cari_dikirim(self, event: Input.Submitted) -> None:
        self.segarkan()

    @on(DataTable.RowSelected, "#tabel-barang")
    def _barang_dipilih(self, event: DataTable.RowSelected) -> None:
        self._terapkan_pilihan_barang(str(event.row_key.value))

    @on(DataTable.RowHighlighted, "#tabel-barang")
    def _barang_disorot(self, event: DataTable.RowHighlighted) -> None:
        self._terapkan_pilihan_barang(str(event.row_key.value))

    def _terapkan_pilihan_barang(self, kode: str) -> None:
        """Menyimpan barang terpilih dari klik mouse maupun keyboard."""
        self.kode_terpilih = kode
        self.query_one("#btn-edit-barang", Button).disabled = False
        self.query_one("#btn-hapus-barang", Button).disabled = False
        item = self._daftar.get(kode)
        if item:
            teks = Text()
            teks.append(f"{item['kode']} • {item['judul']}\n", style="bold #7dd3fc")
            teks.append(
                f"Stok {item['stok_tersedia']}/{item['stok_total']} • "
                f"Rak {item['lokasi_rak']} • Kondisi {item['kondisi']}",
                style="#94a3b8",
            )
            self.query_one("#info-barang", Static).update(teks)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        id_tombol = event.button.id or ""
        if id_tombol == "btn-cari-barang":
            self.segarkan()
        elif id_tombol == "btn-reset-barang":
            self.query_one("#cari-barang", Input).value = ""
            self.query_one("#filter-kategori", Select).value = "semua"
            self.query_one("#filter-status-barang", Select).value = "semua"
            self.segarkan()
        elif id_tombol == "btn-tambah-barang":
            self.app.push_screen(
                ModalBarang(self.app.layanan), self._setelah_simpan
            )
        elif id_tombol == "btn-edit-barang":
            if not self.kode_terpilih:
                self.app.beri_galat("Pilih satu barang terlebih dahulu.")
                return
            data = self._daftar.get(self.kode_terpilih, {})
            self.app.push_screen(
                ModalBarang(self.app.layanan, data), self._setelah_simpan
            )
        elif id_tombol == "btn-hapus-barang":
            self._konfirmasi_hapus()
        elif id_tombol == "btn-muat-barang":
            self.segarkan()
            self.app.beri_info("Data inventaris dimuat ulang.")

    def _setelah_simpan(self, hasil: Optional[dict[str, Any]]) -> None:
        if not hasil:
            return
        self.app.beri_sukses(f"Barang {hasil['kode']} berhasil disimpan.")
        self.app.segarkan_semua()

    def _konfirmasi_hapus(self) -> None:
        if not self.kode_terpilih:
            self.app.beri_galat("Pilih satu barang terlebih dahulu.")
            return
        kode = self.kode_terpilih
        item = self._daftar.get(kode, {})
        pesan = (
            f"Hapus barang {kode} — {item.get('judul', '')}? "
            "Riwayat transaksi lama tetap tersimpan."
        )
        self.app.push_screen(
            ModalKonfirmasi("Hapus Barang", pesan, "Ya, hapus"),
            lambda setuju: self._proses_hapus(kode, setuju),
        )

    def _proses_hapus(self, kode: str, setuju: bool) -> None:
        if not setuju:
            return
        try:
            self.app.layanan.hapus_barang(kode)
        except KesalahanValidasi as galat:
            self.app.tampilkan_galat(galat.pesan)
        except Exception as galat:
            self.app.tampilkan_galat(f"Gagal menghapus barang: {galat}")
        else:
            self.app.beri_sukses(f"Barang {kode} berhasil dihapus.")
            self.app.segarkan_semua()


class PanelAnggota(Vertical):
    """Panel CRUD keanggotaan."""

    def __init__(self) -> None:
        super().__init__(id="panel-anggota", classes="panel")
        self.id_terpilih: Optional[str] = None
        self._daftar: dict[str, dict[str, Any]] = {}
        self._total = 0

    def compose(self) -> ComposeResult:
        yield Static("Data Anggota", classes="judul-panel")
        with Horizontal(classes="baris-cari"):
            yield Input(
                placeholder="Cari nama, ID, atau kontak…",
                id="cari-anggota",
            )
            yield Button("Cari", id="btn-cari-anggota", variant="primary")
            yield Button("Reset", id="btn-reset-anggota", variant="default")
        with Horizontal(classes="baris-filter"):
            yield Label("Status:", classes="label-filter")
            yield Select(
                list(FILTER_STATUS_ANGGOTA),
                value="semua",
                allow_blank=False,
                id="filter-status-anggota",
                classes="filter",
            )
        with Horizontal(classes="baris-aksi"):
            yield Button("+ Tambah", id="btn-tambah-anggota", variant="success")
            yield Button("Edit", id="btn-edit-anggota", variant="warning", disabled=True)
            yield Button("Hapus", id="btn-hapus-anggota", variant="error", disabled=True)
            yield Button("⟳ Muat Ulang", id="btn-muat-anggota", variant="default")
        yield DataTable(
            id="tabel-anggota",
            cursor_type="row",
            zebra_stripes=True,
        )
        yield Static("", id="info-anggota", classes="keterangan")

    def on_mount(self) -> None:
        _siapkan_kolom(
            self.query_one("#tabel-anggota", DataTable),
            ("ID", "Nama", "Kontak", "Status", "Pinjam", "Kuota", "Terdaftar"),
        )

    def segarkan(self) -> None:
        """Memuat daftar anggota sesuai filter."""
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        try:
            kata = self.query_one("#cari-anggota", Input).value
            filter_status = self.query_one("#filter-status-anggota", Select).value
            hanya_aktif = (
                filter_status is not Select.NULL and str(filter_status) == "aktif"
            )
            hasil = layanan.daftar_anggota(kata, hanya_aktif=hanya_aktif)
            if filter_status is not Select.NULL and str(filter_status) == "nonaktif":
                hasil = [item for item in hasil if not item["aktif"]]
            self._total = layanan.jumlah_anggota()
        except Exception as galat:
            self.query_one("#info-anggota", Static).update(
                Text(f"Gagal memuat anggota: {galat}", style="#f87171")
            )
            return

        self._daftar = {str(item["id"]): item for item in hasil}
        self.id_terpilih = None
        tabel = self.query_one("#tabel-anggota", DataTable)
        tabel.clear()
        for item in hasil:
            aktif = bool(item["aktif"])
            pinjam = int(item["jumlah_pinjaman_aktif"])
            tabel.add_row(
                _teks(item["id"], "bold #7dd3fc"),
                _teks(item["nama"]),
                _teks(item["kontak"], "#94a3b8"),
                _teks("Aktif" if aktif else "Nonaktif", "#34d399" if aktif else "#f87171"),
                _teks(pinjam, "#fbbf24" if pinjam else "#94a3b8"),
                _teks(f"{pinjam}/{MAKS_PINJAM_PER_ANGGOTA}", "#94a3b8"),
                _teks(format_tanggal(item["tanggal_daftar"]), "#94a3b8"),
                key=str(item["id"]),
            )
        self.query_one("#btn-edit-anggota", Button).disabled = True
        self.query_one("#btn-hapus-anggota", Button).disabled = True
        info = Text()
        info.append(f"Menampilkan {len(hasil)} dari {self._total} anggota.", style="#94a3b8")
        info.append(
            f"  Batas pinjam {MAKS_PINJAM_PER_ANGGOTA} barang per anggota.",
            style="#64748b",
        )
        self.query_one("#info-anggota", Static).update(info)

    @on(Select.Changed, "#filter-status-anggota")
    def _filter_berubah(self, event: Select.Changed) -> None:
        self.segarkan()

    @on(Input.Submitted, "#cari-anggota")
    def _cari_dikirim(self, event: Input.Submitted) -> None:
        self.segarkan()

    @on(DataTable.RowSelected, "#tabel-anggota")
    def _anggota_dipilih(self, event: DataTable.RowSelected) -> None:
        self._terapkan_pilihan_anggota(str(event.row_key.value))

    @on(DataTable.RowHighlighted, "#tabel-anggota")
    def _anggota_disorot(self, event: DataTable.RowHighlighted) -> None:
        self._terapkan_pilihan_anggota(str(event.row_key.value))

    def _terapkan_pilihan_anggota(self, id_anggota: str) -> None:
        """Menyimpan anggota terpilih dari klik mouse maupun keyboard."""
        self.id_terpilih = id_anggota
        self.query_one("#btn-edit-anggota", Button).disabled = False
        self.query_one("#btn-hapus-anggota", Button).disabled = False
        item = self._daftar.get(id_anggota)
        if item:
            teks = Text()
            teks.append(f"{item['id']} • {item['nama']}\n", style="bold #7dd3fc")
            teks.append(
                f"Kontak {item['kontak']} • Status "
                f"{'aktif' if item['aktif'] else 'nonaktif'} • "
                f"Pinjaman aktif {item['jumlah_pinjaman_aktif']}/"
                f"{MAKS_PINJAM_PER_ANGGOTA}",
                style="#94a3b8",
            )
            self.query_one("#info-anggota", Static).update(teks)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        id_tombol = event.button.id or ""
        if id_tombol == "btn-cari-anggota":
            self.segarkan()
        elif id_tombol == "btn-reset-anggota":
            self.query_one("#cari-anggota", Input).value = ""
            self.query_one("#filter-status-anggota", Select).value = "semua"
            self.segarkan()
        elif id_tombol == "btn-tambah-anggota":
            self.app.push_screen(
                ModalAnggota(self.app.layanan), self._setelah_simpan
            )
        elif id_tombol == "btn-edit-anggota":
            if not self.id_terpilih:
                self.app.beri_galat("Pilih satu anggota terlebih dahulu.")
                return
            data = self._daftar.get(self.id_terpilih, {})
            self.app.push_screen(
                ModalAnggota(self.app.layanan, data), self._setelah_simpan
            )
        elif id_tombol == "btn-hapus-anggota":
            self._konfirmasi_hapus()
        elif id_tombol == "btn-muat-anggota":
            self.segarkan()
            self.app.beri_info("Data anggota dimuat ulang.")

    def _setelah_simpan(self, hasil: Optional[dict[str, Any]]) -> None:
        if not hasil:
            return
        self.app.beri_sukses(f"Anggota {hasil['id']} berhasil disimpan.")
        self.app.segarkan_semua()

    def _konfirmasi_hapus(self) -> None:
        if not self.id_terpilih:
            self.app.beri_galat("Pilih satu anggota terlebih dahulu.")
            return
        id_anggota = self.id_terpilih
        item = self._daftar.get(id_anggota, {})
        pesan = (
            f"Hapus anggota {id_anggota} — {item.get('nama', '')}? "
            "Riwayat transaksi lama tetap tersimpan."
        )
        self.app.push_screen(
            ModalKonfirmasi("Hapus Anggota", pesan, "Ya, hapus"),
            lambda setuju: self._proses_hapus(id_anggota, setuju),
        )

    def _proses_hapus(self, id_anggota: str, setuju: bool) -> None:
        if not setuju:
            return
        try:
            self.app.layanan.hapus_anggota(id_anggota)
        except KesalahanValidasi as galat:
            self.app.tampilkan_galat(galat.pesan)
        except Exception as galat:
            self.app.tampilkan_galat(f"Gagal menghapus anggota: {galat}")
        else:
            self.app.beri_sukses(f"Anggota {id_anggota} berhasil dihapus.")
            self.app.segarkan_semua()


class PanelPeminjaman(Vertical):
    """Form peminjaman dan daftar pinjaman aktif."""

    def __init__(self) -> None:
        super().__init__(id="panel-pinjam", classes="panel")
        self._mengisi = False

    def compose(self) -> ComposeResult:
        yield Static("Peminjaman Barang", classes="judul-panel")
        with Horizontal(classes="baris-form"):
            with Vertical(classes="grup-input"):
                yield Label("Anggota")
                yield Select(
                    [],
                    prompt="Pilih anggota aktif…",
                    id="pilih-anggota",
                    allow_blank=True,
                )
            with Vertical(classes="grup-input kecil"):
                yield Label(f"Durasi (1-{MAKS_DURASI_HARI} hari)")
                yield Input(
                    value=str(DURASI_DEFAULT_HARI),
                    type="integer",
                    max_length=2,
                    id="input-durasi",
                )
        with Horizontal(classes="baris-form"):
            with Vertical(classes="grup-input lebar"):
                yield Label("Barang tersedia")
                yield Select(
                    [],
                    prompt="Pilih barang yang tersedia…",
                    id="pilih-barang",
                    allow_blank=True,
                )
        with Horizontal(classes="baris-aksi"):
            yield Button("↗  Pinjam Sekarang", id="btn-pinjam", variant="primary")
            yield Button("⟳ Muat Ulang", id="btn-muat-pinjam", variant="default")
        yield Static("", id="info-pinjam", classes="keterangan")
        yield Static("", id="info-tanggal", classes="keterangan")
        yield Static("Peminjaman Aktif Saat Ini", classes="subjudul-panel")
        yield DataTable(
            id="tabel-pinjam-aktif",
            cursor_type="row",
            zebra_stripes=True,
        )
        yield Static(
            f"Aturan: maksimal {MAKS_PINJAM_PER_ANGGOTA} barang per anggota, "
            f"denda {format_rupiah(DENDA_PER_HARI)} per hari keterlambatan.",
            classes="keterangan catatan-bawah",
        )

    def on_mount(self) -> None:
        _siapkan_kolom(
            self.query_one("#tabel-pinjam-aktif", DataTable),
            ("ID", "Anggota", "Barang", "Pinjam", "Jatuh Tempo", "Status", "Denda"),
        )

    def segarkan(self) -> None:
        """Memuat pilihan anggota/barang dan tabel pinjaman aktif."""
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        try:
            anggota = layanan.daftar_anggota(hanya_aktif=True)
            barang = layanan.daftar_barang(status="tersedia")
            pilihan_anggota = [
                (f"{item['id']} — {item['nama']}", item["id"]) for item in anggota
            ]
            pilihan_barang = [
                (
                    f"{item['kode']} — {item['judul']} "
                    f"(stok {item['stok_tersedia']})",
                    item["kode"],
                )
                for item in barang
            ]
            aktif = layanan.daftar_pinjaman_aktif()
        except Exception as galat:
            self.query_one("#info-pinjam", Static).update(
                Text(f"Gagal memuat data peminjaman: {galat}", style="#f87171")
            )
            return

        self._mengisi = True
        try:
            select_anggota = self.query_one("#pilih-anggota", Select)
            select_barang = self.query_one("#pilih-barang", Select)
            nilai_anggota = select_anggota.value
            nilai_barang = select_barang.value
            select_anggota.set_options(pilihan_anggota)
            select_barang.set_options(pilihan_barang)
            nilai_anggota_valid = {nilai for _, nilai in pilihan_anggota}
            nilai_barang_valid = {nilai for _, nilai in pilihan_barang}
            if nilai_anggota is not Select.NULL and nilai_anggota in nilai_anggota_valid:
                select_anggota.value = nilai_anggota
            else:
                select_anggota.clear()
            if nilai_barang is not Select.NULL and nilai_barang in nilai_barang_valid:
                select_barang.value = nilai_barang
            else:
                select_barang.clear()
        finally:
            self._mengisi = False

        tabel = self.query_one("#tabel-pinjam-aktif", DataTable)
        tabel.clear()
        for transaksi in aktif:
            warna = "#f87171" if transaksi["terlambat"] else "#fbbf24"
            tabel.add_row(
                _teks(transaksi["id"], "#64748b"),
                _teks(transaksi["nama_anggota"]),
                _teks(transaksi["judul_barang"]),
                _teks(format_tanggal(transaksi["tanggal_pinjam"]), "#94a3b8"),
                _teks(format_tanggal(transaksi["tanggal_jatuh_tempo"]), "#94a3b8"),
                _teks(transaksi["label_status"], warna),
                _teks(format_rupiah(transaksi["denda_estimasi"]), warna),
                key=str(transaksi["id"]),
            )
        if not aktif:
            self.query_one("#info-pinjam", Static).update(
                Text(f"{MASKOT_RINGKAS['info']}  Belum ada pinjaman aktif.", style="#94a3b8")
            )
        self._perbarui_info()
        self._perbarui_tanggal()

    def _perbarui_info(self) -> None:
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        select = self.query_one("#pilih-anggota", Select)
        nilai = select.value
        if nilai is Select.NULL:
            self.query_one("#info-pinjam", Static).update(
                Text(
                    f"{MASKOT_RINGKAS['info']}  Pilih anggota untuk melihat sisa kuota pinjam.",
                    style="#94a3b8",
                )
            )
            return
        ringkasan = layanan.ringkasan_anggota(str(nilai))
        if not ringkasan.get("ditemukan"):
            self.query_one("#info-pinjam", Static).update(
                Text("Anggota tidak ditemukan.", style="#f87171")
            )
            return
        teks = Text()
        teks.append(f"{ringkasan['nama']}  ", style="bold #7dd3fc")
        teks.append(
            f"pinjaman aktif {ringkasan['pinjam']}/{ringkasan['maksimal']} • "
            f"sisa kuota {ringkasan['sisa']} barang",
            style="#34d399" if ringkasan["sisa"] else "#f87171",
        )
        self.query_one("#info-pinjam", Static).update(teks)

    def _perbarui_tanggal(self) -> None:
        durasi_teks = self.query_one("#input-durasi", Input).value
        try:
            durasi = int(durasi_teks)
            jatuh_tempo = hitung_tanggal_jatuh_tempo(date.today(), durasi)
        except (TypeError, ValueError):
            self.query_one("#info-tanggal", Static).update(
                Text("Durasi belum valid. Masukkan angka 1-30 hari.", style="#f87171")
            )
            return
        teks = Text()
        teks.append("Tanggal pinjam: ", style="#94a3b8")
        teks.append(format_tanggal(date.today()), style="bold #e2e8f0")
        teks.append("  •  Jatuh tempo: ", style="#94a3b8")
        teks.append(format_tanggal(jatuh_tempo), style="bold #7dd3fc")
        teks.append(f"  ({durasi} hari)", style="#64748b")
        self.query_one("#info-tanggal", Static).update(teks)

    @on(Select.Changed, "#pilih-anggota")
    def _anggota_berubah(self, event: Select.Changed) -> None:
        if not self._mengisi:
            self._perbarui_info()

    @on(Select.Changed, "#pilih-barang")
    def _barang_berubah(self, event: Select.Changed) -> None:
        return

    @on(Input.Changed, "#input-durasi")
    def _durasi_berubah(self, event: Input.Changed) -> None:
        self._perbarui_tanggal()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        id_tombol = event.button.id or ""
        if id_tombol == "btn-pinjam":
            self._pinjam()
        elif id_tombol == "btn-muat-pinjam":
            self.segarkan()
            self.app.beri_info("Data peminjaman dimuat ulang.")

    def _pinjam(self) -> None:
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        select_anggota = self.query_one("#pilih-anggota", Select)
        select_barang = self.query_one("#pilih-barang", Select)
        if select_anggota.value is Select.NULL:
            self.app.beri_galat("Pilih anggota terlebih dahulu.")
            return
        if select_barang.value is Select.NULL:
            self.app.beri_galat("Pilih barang yang akan dipinjam.")
            return
        durasi = self.query_one("#input-durasi", Input).value
        try:
            transaksi = layanan.pinjam_barang(
                str(select_anggota.value), str(select_barang.value), durasi
            )
        except KesalahanValidasi as galat:
            self.app.tampilkan_galat(galat.pesan)
        except Exception as galat:
            self.app.tampilkan_galat(f"Gagal mencatat peminjaman: {galat}")
        else:
            pesan = (
                f"'{transaksi['judul_barang']}' berhasil dipinjam oleh "
                f"{transaksi['nama_anggota']}.\n\n"
                f"Tanggal pinjam : {format_tanggal(transaksi['tanggal_pinjam'])}\n"
                f"Jatuh tempo   : {format_tanggal(transaksi['tanggal_jatuh_tempo'])}\n"
                f"ID transaksi  : {transaksi['id']}\n\n"
                f"Kembalikan sebelum jatuh tempo untuk menghindari denda."
            )
            self.app.tampilkan_sukses("Peminjaman Berhasil", pesan)
            self.app.segarkan_semua()


class PanelPengembalian(Vertical):
    """Panel pengembalian barang dengan perhitungan denda."""

    def __init__(self) -> None:
        super().__init__(id="panel-kembali", classes="panel")
        self.id_terpilih: Optional[int] = None
        self._pinjaman: dict[int, dict[str, Any]] = {}

    def compose(self) -> ComposeResult:
        yield Static("Pengembalian Barang", classes="judul-panel")
        with Horizontal(classes="baris-cari"):
            yield Button("⟳ Muat Ulang", id="btn-muat-kembali", variant="default")
            yield Select(
                [(nama, nama) for nama in KONDISI_BARANG],
                value="Baik",
                allow_blank=False,
                id="kondisi-kembali",
                classes="filter",
            )
            yield Button("↩  Kembalikan Barang", id="btn-kembalikan", variant="success", disabled=True)
        yield Static("", id="info-kembali", classes="keterangan")
        yield DataTable(
            id="tabel-kembali",
            cursor_type="row",
            zebra_stripes=True,
        )
        yield Static(
            f"Denda {format_rupiah(DENDA_PER_HARI)} per hari keterlambatan. "
            "Kondisi barang akan dicatat pada transaksi.",
            classes="keterangan catatan-bawah",
        )

    def on_mount(self) -> None:
        _siapkan_kolom(
            self.query_one("#tabel-kembali", DataTable),
            ("ID", "Anggota", "Barang", "Pinjam", "Jatuh Tempo", "Status", "Denda"),
        )

    def segarkan(self) -> None:
        """Memuat daftar pinjaman aktif yang bisa dikembalikan."""
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        try:
            pinjaman = layanan.daftar_pinjaman_aktif()
        except Exception as galat:
            self.query_one("#info-kembali", Static).update(
                Text(f"Gagal memuat pengembalian: {galat}", style="#f87171")
            )
            return
        self._pinjaman = {int(item["id"]): item for item in pinjaman}
        if self.id_terpilih not in self._pinjaman:
            self.id_terpilih = None
        tabel = self.query_one("#tabel-kembali", DataTable)
        tabel.clear()
        for transaksi in pinjaman:
            warna = "#f87171" if transaksi["terlambat"] else "#fbbf24"
            tabel.add_row(
                _teks(transaksi["id"], "#64748b"),
                _teks(transaksi["nama_anggota"]),
                _teks(transaksi["judul_barang"]),
                _teks(format_tanggal(transaksi["tanggal_pinjam"]), "#94a3b8"),
                _teks(format_tanggal(transaksi["tanggal_jatuh_tempo"]), "#94a3b8"),
                _teks(transaksi["label_status"], warna),
                _teks(format_rupiah(transaksi["denda_estimasi"]), warna),
                key=str(transaksi["id"]),
            )
        tombol = self.query_one("#btn-kembalikan", Button)
        tombol.disabled = self.id_terpilih is None
        if self.id_terpilih is None:
            info = Text()
            info.append(
                f"{MASKOT_RINGKAS['info']}  Pilih transaksi pada tabel untuk melihat denda. ",
                style="#94a3b8",
            )
            info.append(f"{len(pinjaman)} pinjaman aktif.", style="#64748b")
            self.query_one("#info-kembali", Static).update(info)
        else:
            self._tampilkan_detail(self.id_terpilih)

    def _tampilkan_detail(self, id_transaksi: int) -> None:
        transaksi = self._pinjaman.get(id_transaksi)
        if not transaksi:
            return
        denda = hitung_denda(transaksi["tanggal_jatuh_tempo"], date.today())
        teks = Text()
        teks.append(
            f"#{transaksi['id']} • {transaksi['judul_barang']} • "
            f"{transaksi['nama_anggota']}\n",
            style="bold #7dd3fc",
        )
        teks.append(
            f"Jatuh tempo {format_tanggal(transaksi['tanggal_jatuh_tempo'])} • ",
            style="#94a3b8",
        )
        if transaksi["terlambat"]:
            teks.append(
                f"terlambat {transaksi['hari_terlambat']} hari • "
                f"denda {format_rupiah(denda)}",
                style="bold #f87171",
            )
        else:
            teks.append("belum terlambat • tidak ada denda", style="bold #34d399")
        self.query_one("#info-kembali", Static).update(teks)

    @on(DataTable.RowSelected, "#tabel-kembali")
    def _baris_dipilih(self, event: DataTable.RowSelected) -> None:
        self._terapkan_pilihan_kembali(event.row_key.value)

    @on(DataTable.RowHighlighted, "#tabel-kembali")
    def _baris_disorot(self, event: DataTable.RowHighlighted) -> None:
        self._terapkan_pilihan_kembali(event.row_key.value)

    def _terapkan_pilihan_kembali(self, nilai_kunci: Any) -> None:
        """Menyimpan transaksi terpilih dari klik mouse maupun keyboard."""
        try:
            id_transaksi = int(nilai_kunci)
        except (TypeError, ValueError):
            return
        self.id_terpilih = id_transaksi
        self.query_one("#btn-kembalikan", Button).disabled = False
        self._tampilkan_detail(id_transaksi)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-muat-kembali":
            self.segarkan()
            self.app.beri_info("Daftar pengembalian dimuat ulang.")
        elif event.button.id == "btn-kembalikan":
            self._konfirmasi()

    def _konfirmasi(self) -> None:
        if self.id_terpilih is None:
            self.app.beri_galat("Pilih transaksi yang akan dikembalikan.")
            return
        transaksi = self._pinjaman.get(self.id_terpilih)
        if not transaksi:
            self.app.beri_galat("Transaksi tidak lagi aktif.")
            self.segarkan()
            return
        denda = hitung_denda(transaksi["tanggal_jatuh_tempo"], date.today())
        pesan = (
            f"Kembalikan '{transaksi['judul_barang']}' milik "
            f"{transaksi['nama_anggota']}?\n\n"
            f"Jatuh tempo : {format_tanggal(transaksi['tanggal_jatuh_tempo'])}\n"
            f"Denda       : {format_rupiah(denda)}"
        )
        self.app.push_screen(
            ModalKonfirmasi("Konfirmasi Pengembalian", pesan, "Ya, kembalikan", "info"),
            self._proses_kembali,
        )

    def _proses_kembali(self, setuju: bool) -> None:
        if not setuju or self.id_terpilih is None:
            return
        kondisi = self.query_one("#kondisi-kembali", Select).value
        kondisi_nilai = "Baik" if kondisi is Select.NULL else str(kondisi)
        try:
            hasil = self.app.layanan.kembalikan_barang(
                self.id_terpilih, kondisi_nilai
            )
        except KesalahanValidasi as galat:
            self.app.tampilkan_galat(galat.pesan)
        except Exception as galat:
            self.app.tampilkan_galat(f"Gagal memproses pengembalian: {galat}")
        else:
            pesan = (
                f"'{hasil['judul_barang']}' telah dikembalikan oleh "
                f"{hasil['nama_anggota']}.\n\n"
                f"Tanggal kembali : {format_tanggal(hasil['tanggal_kembali'])}\n"
                f"Kondisi         : {hasil['kondisi_kembali']}\n"
                f"Hari terlambat  : {hasil['hari_terlambat']} hari\n"
                f"Denda           : {format_rupiah(hasil['denda'])}"
            )
            self.app.tampilkan_sukses("Pengembalian Selesai", pesan)
            self.id_terpilih = None
            self.app.segarkan_semua()


class PanelLaporan(Vertical):
    """Riwayat transaksi dan laporan analitik perpustakaan."""

    def __init__(self) -> None:
        super().__init__(id="panel-laporan", classes="panel")

    def compose(self) -> ComposeResult:
        yield Static("Riwayat & Laporan", classes="judul-panel")
        with TabbedContent(initial="tab-riwayat", id="tab-laporan"):
            with TabPane("Riwayat Transaksi", id="tab-riwayat"):
                with Horizontal(classes="baris-cari"):
                    yield Input(
                        placeholder="Cari nama anggota atau judul barang…",
                        id="cari-riwayat",
                    )
                    yield Select(
                        list(FILTER_RIWAYAT),
                        value="semua",
                        allow_blank=False,
                        id="filter-riwayat",
                        classes="filter",
                    )
                    yield Button("Cari", id="btn-cari-riwayat", variant="primary")
                yield DataTable(
                    id="tabel-riwayat",
                    cursor_type="row",
                    zebra_stripes=True,
                )
            with TabPane("Barang Terpopuler", id="tab-populer"):
                yield Static(
                    "Diurutkan dari jumlah peminjaman terbanyak.",
                    classes="keterangan",
                )
                yield DataTable(
                    id="tabel-populer",
                    cursor_type="row",
                    zebra_stripes=True,
                )
            with TabPane("Anggota Paling Aktif", id="tab-anggota-aktif"):
                yield Static(
                    "Berdasarkan jumlah transaksi sepanjang riwayat.",
                    classes="keterangan",
                )
                yield DataTable(
                    id="tabel-anggota-aktif",
                    cursor_type="row",
                    zebra_stripes=True,
                )
            with TabPane("Daftar Keterlambatan", id="tab-terlambat"):
                yield Static(
                    "Hanya pinjaman aktif yang melewati jatuh tempo.",
                    classes="keterangan",
                )
                yield DataTable(
                    id="tabel-terlambat",
                    cursor_type="row",
                    zebra_stripes=True,
                )

    def on_mount(self) -> None:
        _siapkan_kolom(
            self.query_one("#tabel-riwayat", DataTable),
            ("ID", "Tanggal Pinjam", "Anggota", "Barang", "Jatuh Tempo", "Kembali", "Status", "Denda"),
        )
        _siapkan_kolom(
            self.query_one("#tabel-populer", DataTable),
            ("#", "Kode", "Judul", "Dipinjam", "Aktif"),
        )
        _siapkan_kolom(
            self.query_one("#tabel-anggota-aktif", DataTable),
            ("#", "ID", "Nama", "Transaksi", "Aktif", "Terakhir"),
        )
        _siapkan_kolom(
            self.query_one("#tabel-terlambat", DataTable),
            ("ID", "Anggota", "Barang", "Jatuh Tempo", "Terlambat", "Denda Estimasi"),
        )

    def segarkan(self) -> None:
        """Memuat seluruh tabel riwayat dan laporan."""
        layanan = getattr(self.app, "layanan", None)
        if not layanan:
            return
        try:
            filter_status = self.query_one("#filter-riwayat", Select).value
            kata = self.query_one("#cari-riwayat", Input).value
            status_nilai = (
                "semua" if filter_status is Select.NULL else str(filter_status)
            )
            riwayat = layanan.daftar_transaksi(status_nilai, kata)
            populer = layanan.laporan_barang_populer()
            anggota = layanan.laporan_anggota_aktif()
            terlambat = layanan.laporan_keterlambatan()
        except Exception as galat:
            self.app.notify(
                f"Gagal memuat laporan: {galat}", title="Kesalahan", severity="error"
            )
            return

        tabel_riwayat = self.query_one("#tabel-riwayat", DataTable)
        tabel_riwayat.clear()
        for item in riwayat:
            warna = "#f87171" if item["terlambat"] else "#34d399"
            tabel_riwayat.add_row(
                _teks(item["id"], "#64748b"),
                _teks(format_tanggal(item["tanggal_pinjam"]), "#94a3b8"),
                _teks(item["nama_anggota"]),
                _teks(item["judul_barang"]),
                _teks(format_tanggal(item["tanggal_jatuh_tempo"]), "#94a3b8"),
                _teks(
                    format_tanggal(item["tanggal_kembali"])
                    if item["tanggal_kembali"]
                    else "—",
                    "#94a3b8",
                ),
                _teks(item["label_status"], warna),
                _teks(format_rupiah(item["denda_estimasi"]), warna),
                key=f"riwayat-{item['id']}",
            )

        tabel_populer = self.query_one("#tabel-populer", DataTable)
        tabel_populer.clear()
        for item in populer:
            tabel_populer.add_row(
                _teks(item["peringkat"], "#64748b"),
                _teks(item["kode_barang"], "bold #7dd3fc"),
                _teks(item["judul"]),
                _teks(item["jumlah"], "#fbbf24"),
                _teks(item["aktif"], "#34d399"),
                key=f"populer-{item['kode_barang']}",
            )

        tabel_anggota = self.query_one("#tabel-anggota-aktif", DataTable)
        tabel_anggota.clear()
        for item in anggota:
            tabel_anggota.add_row(
                _teks(item["peringkat"], "#64748b"),
                _teks(item["id_anggota"], "bold #7dd3fc"),
                _teks(item["nama"]),
                _teks(item["jumlah"], "#fbbf24"),
                _teks(item["aktif"], "#34d399"),
                _teks(format_tanggal(item["terakhir"]), "#94a3b8"),
                key=f"anggota-{item['id_anggota']}",
            )

        tabel_terlambat = self.query_one("#tabel-terlambat", DataTable)
        tabel_terlambat.clear()
        for item in terlambat:
            tabel_terlambat.add_row(
                _teks(item["id"], "#64748b"),
                _teks(item["nama_anggota"]),
                _teks(item["judul_barang"]),
                _teks(format_tanggal(item["tanggal_jatuh_tempo"]), "#94a3b8"),
                _teks(f"{item['hari_terlambat']} hari", "bold #f87171"),
                _teks(format_rupiah(item["denda_estimasi"]), "#fbbf24"),
                key=f"terlambat-{item['id']}",
            )

    @on(Select.Changed, "#filter-riwayat")
    def _filter_berubah(self, event: Select.Changed) -> None:
        self.segarkan()

    @on(Input.Submitted, "#cari-riwayat")
    def _cari_dikirim(self, event: Input.Submitted) -> None:
        self.segarkan()

    @on(TabbedContent.TabActivated, "#tab-laporan")
    def _tab_diaktifkan(self, event: TabbedContent.TabActivated) -> None:
        self.segarkan()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-cari-riwayat":
            self.segarkan()


# ------------------------------------------------------------------- aplikasi
class AplikasiPerpustakaan(App[None]):
    """Aplikasi Textual utama Sistem Inventaris & Peminjaman Perpustakaan."""

    CSS_PATH = "styles.tcss"
    TITLE = "Perpustakaan Nusantara"
    SUB_TITLE = "Sistem Inventaris & Peminjaman Barang"
    BINDINGS = [
        Binding("1", "buka('dasbor')", "Dasbor"),
        Binding("2", "buka('inventaris')", "Inventaris"),
        Binding("3", "buka('anggota')", "Anggota"),
        Binding("4", "buka('pinjam')", "Peminjaman"),
        Binding("5", "buka('kembali')", "Pengembalian"),
        Binding("6", "buka('laporan')", "Laporan"),
        Binding("ctrl+r", "segarkan", "Segarkan"),
        Binding("f1", "bantuan", "Bantuan"),
        Binding("q", "keluar", "Keluar"),
    ]

    def __init__(self, jalur_db: Optional[str | Path] = None) -> None:
        super().__init__()
        self.jalur_db = jalur_db
        self.layanan: Any = None

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="tubuh"):
            with Vertical(id="sidebar"):
                yield Static("◈  PUSTAKA", id="merek")
                yield Static("NUSANTARA", id="merek-sub")
                yield Static("Sistem Inventaris", classes="merek-kecil")
                with VerticalScroll(id="menu"):
                    for kunci, label, _ in NAVIGASI:
                        yield Button(label, id=f"nav-{kunci}", classes="nav")
                yield Static("", id="status-db", classes="status-sidebar")
            with Vertical(id="utama"):
                with ContentSwitcher(initial="panel-dasbor", id="konten"):
                    yield PanelDasbor()
                    yield PanelInventaris()
                    yield PanelAnggota()
                    yield PanelPeminjaman()
                    yield PanelPengembalian()
                    yield PanelLaporan()
        yield Footer()

    def on_mount(self) -> None:
        self.theme = "textual-dark"
        from database import JALUR_DB_BAWAAN
        from layanan import LayananPerpustakaan

        jalur = self.jalur_db if self.jalur_db is not None else JALUR_DB_BAWAAN
        self.layanan = LayananPerpustakaan.dari_jalur(jalur)
        self._terapkan_responsif(self.size.width, self.size.height)
        self.action_buka("dasbor")
        self.segarkan_semua()
        self._perbarui_status()

    def on_unmount(self) -> None:
        if self.layanan:
            self.layanan.tutup()

    def _terapkan_responsif(self, lebar: int, tinggi: int) -> None:
        """Menyesuaikan kelas layout untuk terminal sempit dan pendek."""
        try:
            sempit = lebar < 100
            pendek = tinggi < 32
            self.query_one("#sidebar").set_class(sempit, "-sempit")
            utama = self.query_one("#utama")
            utama.set_class(sempit, "-sempit")
            utama.set_class(pendek, "-pendek")
        except Exception:
            pass

    def on_resize(self, event: Resize) -> None:
        self._terapkan_responsif(event.size.width, event.size.height)

    def action_buka(self, tujuan: str) -> None:
        """Berpindah panel melalui sidebar maupun tombol pintasan."""
        try:
            self.query_one("#konten", ContentSwitcher).current = f"panel-{tujuan}"
        except Exception:
            return
        for kunci, _, _ in NAVIGASI:
            try:
                tombol = self.query_one(f"#nav-{kunci}", Button)
                tombol.set_class(kunci == tujuan, "-aktif")
            except Exception:
                continue
        try:
            panel = self.query_one(f"#panel-{tujuan}")
            if hasattr(panel, "segarkan"):
                panel.segarkan()
        except Exception:
            pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Mendukung navigasi sidebar dengan mouse maupun sentuhan."""
        id_tombol = event.button.id or ""
        if id_tombol.startswith("nav-"):
            self.action_buka(id_tombol[4:])

    def action_segarkan(self) -> None:
        self.segarkan_semua()
        self.beri_info("Seluruh data dimuat ulang.")

    def action_keluar(self) -> None:
        self.exit()

    def action_bantuan(self) -> None:
        pesan = (
            "Pintasan keyboard:\n"
            "  1  Dasbor            2  Inventaris\n"
            "  3  Anggota           4  Peminjaman\n"
            "  5  Pengembalian      6  Laporan\n"
            "  Ctrl+R  Segarkan     F1  Bantuan\n"
            "  Q  Keluar\n\n"
            "Mouse: klik tombol sidebar, pilih baris tabel, lalu klik aksi.\n"
            "Tab/Shift+Tab memindahkan fokus, Enter mengaktifkan tombol.\n\n"
            "Aturan: maksimal 3 barang per anggota, durasi bawaan 7 hari, "
            "denda Rp1.000 per hari keterlambatan."
        )
        self.push_screen(ModalPesan("Bantuan & Pintasan", pesan, "info"))

    def beri_info(self, pesan: str) -> None:
        """Menampilkan toast informasi berlabel maskot."""
        self.notify(
            label_maskot("info", pesan),
            title="Informasi",
            severity="information",
            timeout=3,
            markup=False,
        )

    def beri_sukses(self, pesan: str) -> None:
        """Menampilkan notifikasi sukses berlabel maskot."""
        self.notify(
            label_maskot("sukses", pesan),
            title="Berhasil",
            severity="information",
            timeout=4,
            markup=False,
        )

    def tampilkan_sukses(self, judul: str, pesan: str) -> None:
        """Menampilkan notifikasi dan modal sukses dengan maskot ASCII."""
        self.beri_sukses(judul)
        self.push_screen(ModalPesan(judul, pesan, "sukses"))

    def beri_galat(self, pesan: str) -> None:
        """Menampilkan peringatan singkat untuk kesalahan pemilihan."""
        self.notify(
            label_maskot("galat", pesan),
            title="Perhatian",
            severity="warning",
            timeout=4,
            markup=False,
        )

    def tampilkan_galat(self, pesan: str) -> None:
        """Menampilkan kesalahan penting sebagai toast dan modal maskot."""
        self.notify(
            label_maskot("galat", pesan),
            title="Terjadi Kesalahan",
            severity="error",
            timeout=5,
            markup=False,
        )
        self.push_screen(ModalPesan("Terjadi Kesalahan", pesan, "galat"))

    def segarkan_semua(self) -> None:
        """Menyegarkan seluruh panel yang sudah terpasang."""
        if not self.layanan:
            return
        for id_panel in (
            "#panel-dasbor",
            "#panel-inventaris",
            "#panel-anggota",
            "#panel-pinjam",
            "#panel-kembali",
            "#panel-laporan",
        ):
            try:
                panel = self.query_one(id_panel)
            except Exception:
                continue
            if hasattr(panel, "segarkan"):
                try:
                    panel.segarkan()
                except Exception:
                    continue
        self._perbarui_status()

    def _perbarui_status(self) -> None:
        if not self.layanan:
            return
        try:
            info = self.layanan.info_database()
            teks = Text()
            teks.append("SQLite aktif\n", style="#34d399")
            teks.append(
                f"{info['jumlah_barang']} judul • "
                f"{info['jumlah_anggota']} anggota\n",
                style="#94a3b8",
            )
            teks.append(info["nama"], style="#64748b")
            self.query_one("#status-db", Static).update(teks)
        except Exception:
            pass
