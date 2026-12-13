"""Service layer: jembatan antara UI, aturan bisnis, dan akses database.

Seluruh operasi yang mengubah data dan membutuhkan validasi dilakukan di sini.
Komponen UI hanya memanggil metode pada kelas ini.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

from algoritma import (
    cari_barang,
    cari_judul,
    cari_transaksi,
    merge_sort,
    normalisasi,
    urutkan_peringkat,
    urutkan_transaksi_terbaru,
)
from data_dummy import data_awal
from database import JALUR_DB_BAWAAN, BasisData
from logika import (
    DENDA_PER_HARI,
    DURASI_DEFAULT_HARI,
    MAKS_PINJAM_PER_ANGGOTA,
    KesalahanValidasi,
    format_rupiah,
    hitung_denda,
    hitung_hari_terlambat,
    hitung_tanggal_jatuh_tempo,
    tanggal_iso,
    validasi_anggota,
    validasi_barang,
    validasi_peminjaman,
    validasi_pengembalian,
)


def _teks(nilai: Any) -> str:
    """Merapikan spasi sebuah nilai teks."""
    return " ".join(str(nilai or "").split())


def _ke_int(nilai: Any, bawaan: int = 0) -> int:
    """Mengubah nilai menjadi int dengan aman."""
    try:
        return int(str(nilai).strip())
    except (TypeError, ValueError):
        return bawaan


class LayananPerpustakaan:
    """Fasad operasi perpustakaan yang dipakai oleh lapisan tampilan."""

    def __init__(self, basis_data: BasisData) -> None:
        self.db = basis_data

    @classmethod
    def dari_jalur(
        cls,
        jalur: str | Path = JALUR_DB_BAWAAN,
        *,
        seed: bool = True,
    ) -> "LayananPerpustakaan":
        """Membuat layanan dari jalur database dan mengisi data awal bila perlu."""
        layanan = cls(BasisData(jalur))
        if seed:
            layanan.siapkan_data_awal()
        return layanan

    def tutup(self) -> None:
        """Menutup koneksi database."""
        self.db.tutup()

    # ------------------------------------------------------------ data awal
    def siapkan_data_awal(self) -> None:
        """Mengisi database dengan data contoh hanya jika masih kosong."""
        if self.db.ambil_pengaturan("sudah_seed") == "1":
            return
        if self.db.hitung_baris("barang") > 0:
            self.db.simpan_pengaturan("sudah_seed", "1")
            return

        hari_ini = date.today()
        paket = data_awal()
        for barang in paket["barang"]:
            data = dict(barang)
            data["stok_tersedia"] = int(data["stok_total"])
            self.db.tambah_barang(data)
        for anggota in paket["anggota"]:
            self.db.tambah_anggota(dict(anggota))
        if self.db.hitung_baris("transaksi") == 0:
            for transaksi in paket["transaksi"]:
                barang = self.db.ambil_barang(str(transaksi["kode_barang"]))
                anggota = self.db.ambil_anggota(str(transaksi["id_anggota"]))
                if not barang or not anggota:
                    continue
                pinjam = hari_ini - timedelta(days=int(transaksi["pinjam_berapa_hari_lalu"]))
                jatuh_tempo = hitung_tanggal_jatuh_tempo(pinjam, int(transaksi["durasi"]))
                data: dict[str, Any] = {
                    "kode_barang": barang["kode"],
                    "judul_barang": barang["judul"],
                    "id_anggota": anggota["id"],
                    "nama_anggota": anggota["nama"],
                    "tanggal_pinjam": pinjam.isoformat(),
                    "tanggal_jatuh_tempo": jatuh_tempo.isoformat(),
                    "status": transaksi["status"],
                }
                if transaksi["status"] == "dipinjam":
                    self.db.buat_peminjaman(data)
                else:
                    kembali = hari_ini - timedelta(
                        days=int(transaksi["kembali_berapa_hari_lalu"])
                    )
                    data["tanggal_kembali"] = kembali.isoformat()
                    data["kondisi_kembali"] = transaksi["kondisi_kembali"]
                    data["denda"] = hitung_denda(jatuh_tempo, kembali)
                    self.db.tambah_transaksi(data)
        self.db.simpan_pengaturan("sudah_seed", "1")

    # ---------------------------------------------------------------- barang
    def daftar_barang(
        self,
        kata_kunci: str = "",
        kategori: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Mencari dan mengurutkan barang memakai algoritma manual."""
        hasil = cari_barang(
            self.db.ambil_semua_barang(),
            kata_kunci=kata_kunci,
            kategori=kategori,
            status=status,
        )
        for barang in hasil:
            barang["jumlah_dipinjam"] = int(barang["stok_total"]) - int(
                barang["stok_tersedia"]
            )
            barang["status_stok"] = (
                "Tersedia" if int(barang["stok_tersedia"]) > 0 else "Habis"
            )
        return hasil

    def ambil_barang(self, kode: str) -> Optional[dict[str, Any]]:
        """Mengambil satu barang berdasarkan kode."""
        return self.db.ambil_barang(_teks(kode).upper())

    def cari_judul_persis(self, judul: str) -> Optional[dict[str, Any]]:
        """Mencari judul persis menggunakan merge sort + binary search."""
        return cari_judul(self.db.ambil_semua_barang(), judul)

    def daftar_kategori(self) -> list[str]:
        """Mengambil kategori unik untuk pilihan filter."""
        return self.db.daftar_kategori()

    def simpan_barang(
        self, data: dict[str, Any], kode_awal: Optional[str] = None
    ) -> dict[str, Any]:
        """Menambah atau memperbarui barang setelah validasi lengkap."""
        data = dict(data)
        kode = _teks(data.get("kode")).upper()
        data["kode"] = kode
        data["judul"] = _teks(data.get("judul"))
        data["kategori"] = _teks(data.get("kategori"))
        data["penulis"] = _teks(data.get("penulis"))
        data["lokasi_rak"] = _teks(data.get("lokasi_rak"))
        data["kondisi"] = _teks(data.get("kondisi"))

        if kode_awal:
            kode_awal = kode_awal.strip().upper()
            lama = self.db.ambil_barang(kode_awal)
            if not lama:
                raise KesalahanValidasi(pesan="Barang yang ingin diubah tidak ditemukan.")
            if kode != kode_awal:
                raise KesalahanValidasi(
                    kesalahan={"kode": "Kode barang tidak boleh diubah saat menyunting."}
                )
            dipinjam = self.db.hitung_pinjaman_aktif_barang(kode_awal)
            total_baru = _ke_int(data.get("stok_total"), -1)
            if total_baru >= 0 and total_baru < dipinjam:
                raise KesalahanValidasi(
                    kesalahan={
                        "stok_total": (
                            f"Stok total minimal {dipinjam} karena masih ada "
                            f"{dipinjam} eksemplar dipinjam."
                        )
                    }
                )
            if total_baru >= dipinjam:
                data["stok_tersedia"] = str(total_baru - dipinjam)
        else:
            if not str(data.get("stok_tersedia", "")).strip():
                data["stok_tersedia"] = str(data.get("stok_total", ""))

        galat = validasi_barang(data)
        if galat:
            raise KesalahanValidasi(galat)
        if not kode_awal and self.db.ambil_barang(kode):
            raise KesalahanValidasi(
                kesalahan={"kode": f"Kode {kode} sudah dipakai barang lain."}
            )

        if kode_awal:
            self.db.ubah_barang(kode_awal, data)
        else:
            self.db.tambah_barang(data)
        hasil = self.db.ambil_barang(kode)
        if not hasil:
            raise KesalahanValidasi(pesan="Barang gagal disimpan.")
        return hasil

    def hapus_barang(self, kode: str) -> None:
        """Menghapus barang bila tidak sedang dipinjam."""
        kode = _teks(kode).upper()
        barang = self.db.ambil_barang(kode)
        if not barang:
            raise KesalahanValidasi(pesan=f"Barang {kode} tidak ditemukan.")
        dipinjam = self.db.hitung_pinjaman_aktif_barang(kode)
        if dipinjam > 0:
            raise KesalahanValidasi(
                pesan=(
                    f"Barang {kode} tidak dapat dihapus karena sedang dipinjam "
                    f"({dipinjam} eksemplar)."
                )
            )
        self.db.hapus_barang(kode)

    # --------------------------------------------------------------- anggota
    def daftar_anggota(
        self, kata_kunci: str = "", hanya_aktif: bool = False
    ) -> list[dict[str, Any]]:
        """Mengambil anggota dengan pencarian nama/ID dan urutan alfabetis."""
        kata = normalisasi(kata_kunci)
        anggota: list[dict[str, Any]] = []
        for baris in self.db.ambil_semua_anggota():
            data = dict(baris)
            data["aktif"] = bool(data["aktif"])
            if hanya_aktif and not data["aktif"]:
                continue
            gabungan = normalisasi(f"{data['id']} {data['nama']} {data['kontak']}")
            if kata and not all(token in gabungan for token in kata.split()):
                continue
            data["jumlah_pinjaman_aktif"] = self.db.hitung_pinjaman_aktif_anggota(
                data["id"]
            )
            anggota.append(data)
        return merge_sort(anggota, kunci=lambda item: normalisasi(item["nama"]))

    def ambil_anggota(self, id_anggota: str) -> Optional[dict[str, Any]]:
        """Mengambil satu anggota berdasarkan ID."""
        baris = self.db.ambil_anggota(_teks(id_anggota).upper())
        if not baris:
            return None
        data = dict(baris)
        data["aktif"] = bool(data["aktif"])
        data["jumlah_pinjaman_aktif"] = self.db.hitung_pinjaman_aktif_anggota(
            data["id"]
        )
        return data

    def simpan_anggota(
        self, data: dict[str, Any], id_awal: Optional[str] = None
    ) -> dict[str, Any]:
        """Menambah atau memperbarui anggota setelah validasi."""
        data = dict(data)
        id_anggota = _teks(data.get("id")).upper()
        data["id"] = id_anggota
        data["nama"] = _teks(data.get("nama"))
        data["kontak"] = _teks(data.get("kontak"))
        data["aktif"] = bool(data.get("aktif", True))

        if id_awal:
            id_awal = id_awal.strip().upper()
            lama = self.db.ambil_anggota(id_awal)
            if not lama:
                raise KesalahanValidasi(pesan="Anggota yang ingin diubah tidak ditemukan.")
            if id_anggota != id_awal:
                raise KesalahanValidasi(
                    kesalahan={"id": "ID anggota tidak boleh diubah saat menyunting."}
                )
            data["tanggal_daftar"] = lama["tanggal_daftar"]
            if not data["aktif"] and self.db.hitung_pinjaman_aktif_anggota(id_awal) > 0:
                raise KesalahanValidasi(
                    pesan="Anggota masih memiliki pinjaman aktif sehingga tidak bisa dinonaktifkan."
                )
        else:
            data["tanggal_daftar"] = str(
                data.get("tanggal_daftar") or date.today().isoformat()
            )

        galat = validasi_anggota(data)
        if galat:
            raise KesalahanValidasi(galat)
        if not id_awal and self.db.ambil_anggota(id_anggota):
            raise KesalahanValidasi(
                kesalahan={"id": f"ID {id_anggota} sudah dipakai anggota lain."}
            )

        if id_awal:
            self.db.ubah_anggota(id_awal, data)
        else:
            self.db.tambah_anggota(data)
        hasil = self.ambil_anggota(id_anggota)
        if not hasil:
            raise KesalahanValidasi(pesan="Anggota gagal disimpan.")
        return hasil

    def hapus_anggota(self, id_anggota: str) -> None:
        """Menghapus anggota bila tidak memiliki pinjaman aktif."""
        id_anggota = _teks(id_anggota).upper()
        anggota = self.db.ambil_anggota(id_anggota)
        if not anggota:
            raise KesalahanValidasi(pesan=f"Anggota {id_anggota} tidak ditemukan.")
        aktif = self.db.hitung_pinjaman_aktif_anggota(id_anggota)
        if aktif > 0:
            raise KesalahanValidasi(
                pesan=(
                    f"Anggota {id_anggota} tidak dapat dihapus karena masih memiliki "
                    f"{aktif} pinjaman aktif."
                )
            )
        self.db.hapus_anggota(id_anggota)

    # -------------------------------------------------------------- transaksi
    def _perkaya_transaksi(
        self, transaksi: dict[str, Any], hari_ini: Optional[date] = None
    ) -> dict[str, Any]:
        """Menambah kolom turunan: keterlambatan, sisa hari, dan denda estimasi."""
        acuan = hari_ini or date.today()
        data = dict(transaksi)
        jatuh_tempo = date.fromisoformat(str(data["tanggal_jatuh_tempo"]))
        data["denda"] = int(data.get("denda", 0) or 0)
        if data["status"] == "dipinjam":
            sisa = (jatuh_tempo - acuan).days
            data["sisa_hari"] = sisa
            data["terlambat"] = sisa < 0
            data["hari_terlambat"] = max(0, -sisa)
            data["denda_estimasi"] = hitung_denda(jatuh_tempo, acuan)
            data["status_tampil"] = "Terlambat" if sisa < 0 else "Dipinjam"
            data["label_status"] = (
                f"Terlambat {-sisa} hari" if sisa < 0 else f"Sisa {sisa} hari"
            )
        else:
            kembali = date.fromisoformat(str(data["tanggal_kembali"]))
            hari_telat = hitung_hari_terlambat(jatuh_tempo, kembali)
            data["sisa_hari"] = 0
            data["terlambat"] = hari_telat > 0
            data["hari_terlambat"] = hari_telat
            data["denda_estimasi"] = data["denda"]
            data["status_tampil"] = "Dikembalikan"
            data["label_status"] = (
                f"Terlambat {hari_telat} hari" if hari_telat > 0 else "Tepat waktu"
            )
        return data

    def daftar_transaksi(
        self,
        status: str = "semua",
        kata_kunci: str = "",
        hari_ini: Optional[date] = None,
    ) -> list[dict[str, Any]]:
        """Mengambil riwayat transaksi terbaru dengan filter status dan kata kunci."""
        acuan = hari_ini or date.today()
        data = [
            self._perkaya_transaksi(baris, acuan)
            for baris in self.db.ambil_semua_transaksi()
        ]
        data = cari_transaksi(data, kata_kunci)
        status = (status or "semua").casefold()
        if status == "dipinjam":
            data = [item for item in data if item["status"] == "dipinjam"]
        elif status == "dikembalikan":
            data = [item for item in data if item["status"] == "dikembalikan"]
        elif status == "terlambat":
            data = [
                item
                for item in data
                if item["status"] == "dipinjam" and item["terlambat"]
            ]
        return urutkan_transaksi_terbaru(data)

    def daftar_pinjaman_aktif(
        self, hari_ini: Optional[date] = None
    ) -> list[dict[str, Any]]:
        """Mengambil semua transaksi yang masih berjalan."""
        return self.daftar_transaksi("dipinjam", hari_ini=hari_ini)

    def transaksi_anggota(self, id_anggota: str) -> list[dict[str, Any]]:
        """Mengambil pinjaman aktif milik satu anggota."""
        return [
            item
            for item in self.daftar_pinjaman_aktif()
            if item["id_anggota"] == id_anggota.upper()
        ]

    def pinjam_barang(
        self,
        id_anggota: str,
        kode_barang: str,
        durasi: int = DURASI_DEFAULT_HARI,
        tanggal_pinjam: Optional[date] = None,
    ) -> dict[str, Any]:
        """Mencatat peminjaman baru dan mengurangi stok secara atomik."""
        id_anggota = _teks(id_anggota).upper()
        kode_barang = _teks(kode_barang).upper()
        anggota = self.ambil_anggota(id_anggota)
        barang = self.db.ambil_barang(kode_barang)
        jumlah_aktif = self.db.hitung_pinjaman_aktif_anggota(id_anggota) if anggota else 0
        sudah_sama = any(
            item["kode_barang"] == kode_barang and item["id_anggota"] == id_anggota
            for item in self.db.ambil_transaksi_aktif()
        )
        galat = validasi_peminjaman(
            anggota, barang, jumlah_aktif, sudah_sama, durasi
        )
        if galat:
            raise KesalahanValidasi(pesan=" ".join(galat))
        if not anggota or not barang:
            raise KesalahanValidasi(pesan="Data peminjaman tidak lengkap.")

        pinjam = tanggal_pinjam or date.today()
        jatuh_tempo = hitung_tanggal_jatuh_tempo(pinjam, int(durasi))
        id_transaksi = self.db.buat_peminjaman(
            {
                "kode_barang": kode_barang,
                "judul_barang": barang["judul"],
                "id_anggota": id_anggota,
                "nama_anggota": anggota["nama"],
                "tanggal_pinjam": tanggal_iso(pinjam),
                "tanggal_jatuh_tempo": tanggal_iso(jatuh_tempo),
            }
        )
        baris = self.db.ambil_transaksi(id_transaksi)
        if not baris:
            raise KesalahanValidasi(pesan="Transaksi peminjaman gagal dibuat.")
        return self._perkaya_transaksi(baris, pinjam)

    def kembalikan_barang(
        self,
        id_transaksi: int,
        kondisi: str = "Baik",
        tanggal_kembali: Optional[date] = None,
    ) -> dict[str, Any]:
        """Menyelesaikan transaksi, menambah stok, dan menghitung denda."""
        try:
            id_transaksi = int(id_transaksi)
        except (TypeError, ValueError) as galat:
            raise KesalahanValidasi(pesan="ID transaksi tidak valid.") from galat
        transaksi = self.db.ambil_transaksi(id_transaksi)
        galat = validasi_pengembalian(transaksi, kondisi)
        if galat:
            raise KesalahanValidasi(pesan=" ".join(galat))
        if not transaksi:
            raise KesalahanValidasi(pesan="Transaksi tidak ditemukan.")

        kembali = tanggal_kembali or date.today()
        denda = hitung_denda(transaksi["tanggal_jatuh_tempo"], kembali)
        self.db.selesaikan_transaksi(
            id_transaksi, tanggal_iso(kembali), denda, kondisi
        )
        self.db.ubah_kondisi_barang(str(transaksi["kode_barang"]), kondisi)
        baris = self.db.ambil_transaksi(id_transaksi)
        if not baris:
            raise KesalahanValidasi(pesan="Transaksi pengembalian gagal diproses.")
        return self._perkaya_transaksi(baris, kembali)

    # --------------------------------------------------------------- utilitas
    def jumlah_barang(self) -> int:
        """Mengembalikan jumlah judul barang yang tersimpan."""
        return self.db.hitung_baris("barang")

    def jumlah_anggota(self) -> int:
        """Mengembalikan jumlah anggota yang tersimpan."""
        return self.db.hitung_baris("anggota")

    def info_database(self) -> dict[str, Any]:
        """Informasi ringkas database untuk ditampilkan di sidebar."""
        return {
            "nama": self.db.jalur.name,
            "jumlah_barang": self.jumlah_barang(),
            "jumlah_anggota": self.jumlah_anggota(),
        }

    # --------------------------------------------------------------- laporan
    def statistik_dasbor(self, hari_ini: Optional[date] = None) -> dict[str, Any]:
        """Menghitung seluruh angka ringkasan untuk dashboard."""
        acuan = hari_ini or date.today()
        barang = self.db.ambil_semua_barang()
        anggota = self.db.ambil_semua_anggota()
        transaksi = [
            self._perkaya_transaksi(baris, acuan)
            for baris in self.db.ambil_semua_transaksi()
        ]
        aktif = [item for item in transaksi if item["status"] == "dipinjam"]
        terlambat = [item for item in aktif if item["terlambat"]]

        per_kategori: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"kategori": "", "total": 0, "tersedia": 0, "dipinjam": 0}
        )
        for item in barang:
            kategori = str(item["kategori"])
            data = per_kategori[kategori]
            data["kategori"] = kategori
            data["total"] += int(item["stok_total"])
            data["tersedia"] += int(item["stok_tersedia"])
            data["dipinjam"] += int(item["stok_total"]) - int(item["stok_tersedia"])
        grafik = merge_sort(
            list(per_kategori.values()),
            kunci=lambda item: (-int(item["total"]), normalisasi(item["kategori"])),
        )

        terbaru = urutkan_transaksi_terbaru(transaksi)[:5]
        return {
            "total_judul": len(barang),
            "total_eksemplar": sum(int(item["stok_total"]) for item in barang),
            "stok_tersedia": sum(int(item["stok_tersedia"]) for item in barang),
            "sedang_dipinjam": len(aktif),
            "terlambat": len(terlambat),
            "denda_estimasi": sum(int(item["denda_estimasi"]) for item in terlambat),
            "total_anggota": len(anggota),
            "anggota_aktif": sum(1 for item in anggota if bool(item["aktif"])),
            "grafik_kategori": grafik,
            "aktivitas_terbaru": terbaru,
            "hari_ini": acuan.isoformat(),
        }

    def laporan_barang_populer(self) -> list[dict[str, Any]]:
        """Menghitung barang paling sering dipinjam dari seluruh riwayat."""
        hitung: dict[str, dict[str, Any]] = {}
        for transaksi in self.db.ambil_semua_transaksi():
            kunci = str(transaksi["kode_barang"])
            if kunci not in hitung:
                hitung[kunci] = {
                    "kode_barang": kunci,
                    "judul": str(transaksi["judul_barang"]),
                    "jumlah": 0,
                    "aktif": 0,
                }
            else:
                # Simpan judul terbaru bila barang pernah diubah namanya.
                hitung[kunci]["judul"] = str(transaksi["judul_barang"])
            hitung[kunci]["jumlah"] += 1
            if transaksi["status"] == "dipinjam":
                hitung[kunci]["aktif"] += 1
        hasil = urutkan_peringkat(list(hitung.values()), "jumlah", "judul")
        for nomor, item in enumerate(hasil, start=1):
            item["peringkat"] = nomor
        return hasil

    def laporan_anggota_aktif(self) -> list[dict[str, Any]]:
        """Menghitung anggota paling aktif berdasarkan jumlah transaksi."""
        hitung: dict[str, dict[str, Any]] = {}
        for transaksi in self.db.ambil_semua_transaksi():
            kunci = str(transaksi["id_anggota"])
            if kunci not in hitung:
                hitung[kunci] = {
                    "id_anggota": kunci,
                    "nama": transaksi["nama_anggota"],
                    "jumlah": 0,
                    "aktif": 0,
                    "terakhir": "",
                }
            hitung[kunci]["jumlah"] += 1
            hitung[kunci]["terakhir"] = max(
                str(hitung[kunci]["terakhir"]), str(transaksi["tanggal_pinjam"])
            )
            if transaksi["status"] == "dipinjam":
                hitung[kunci]["aktif"] += 1
        hasil = urutkan_peringkat(list(hitung.values()), "jumlah", "nama")
        for nomor, item in enumerate(hasil, start=1):
            item["peringkat"] = nomor
        return hasil

    def laporan_keterlambatan(
        self, hari_ini: Optional[date] = None
    ) -> list[dict[str, Any]]:
        """Mengambil daftar pinjaman aktif yang sudah melewati jatuh tempo."""
        acuan = hari_ini or date.today()
        hasil = [
            item
            for item in self.daftar_transaksi("terlambat", hari_ini=acuan)
            if item["status"] == "dipinjam"
        ]
        return merge_sort(
            hasil,
            kunci=lambda item: (
                -int(item["hari_terlambat"]),
                str(item["tanggal_jatuh_tempo"]),
            ),
        )

    def ringkasan_anggota(self, id_anggota: str) -> dict[str, Any]:
        """Ringkasan kuota pinjam anggota untuk ditampilkan pada form."""
        anggota = self.ambil_anggota(id_anggota)
        if not anggota:
            return {"ditemukan": False, "pinjam": 0, "sisa": MAKS_PINJAM_PER_ANGGOTA}
        pinjam = self.db.hitung_pinjaman_aktif_anggota(anggota["id"])
        return {
            "ditemukan": True,
            "aktif": anggota["aktif"],
            "nama": anggota["nama"],
            "pinjam": pinjam,
            "maksimal": MAKS_PINJAM_PER_ANGGOTA,
            "sisa": max(0, MAKS_PINJAM_PER_ANGGOTA - pinjam),
            "transaksi": self.transaksi_anggota(anggota["id"]),
        }

    def ringkasan_teks_denda(self, nominal: int) -> str:
        """Memformat nominal denda untuk keperluan tampilan."""
        return format_rupiah(nominal)

    @staticmethod
    def aturan_denda() -> str:
        """Mengembalikan keterangan aturan denda yang berlaku."""
        return f"{format_rupiah(DENDA_PER_HARI)} per hari keterlambatan."
