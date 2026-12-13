"""Lapisan akses data SQLite untuk Sistem Inventaris & Peminjaman Perpustakaan.

Modul ini hanya bertanggung jawab pada koneksi, pembuatan skema, dan operasi
CRUD dasar. Seluruh query memakai parameter binding untuk mencegah SQL injection.
UI tidak boleh memanggil modul ini secara langsung; gunakan layanan.py.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

# Lokasi database bawaan, selalu relatif terhadap folder proyek.
FOLDER_DATA = Path(__file__).resolve().parent / "data"
JALUR_DB_BAWAAN = FOLDER_DATA / "perpustakaan.db"

SKEMA = """
CREATE TABLE IF NOT EXISTS barang (
    kode             TEXT PRIMARY KEY,
    judul            TEXT NOT NULL,
    kategori         TEXT NOT NULL,
    penulis          TEXT NOT NULL,
    tahun            INTEGER NOT NULL,
    stok_total       INTEGER NOT NULL CHECK (stok_total >= 1),
    stok_tersedia    INTEGER NOT NULL CHECK (stok_tersedia >= 0),
    lokasi_rak       TEXT NOT NULL,
    kondisi          TEXT NOT NULL,
    dibuat_pada      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    CHECK (stok_tersedia <= stok_total)
);

CREATE TABLE IF NOT EXISTS anggota (
    id               TEXT PRIMARY KEY,
    nama             TEXT NOT NULL,
    kontak           TEXT NOT NULL,
    aktif            INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1)),
    tanggal_daftar   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transaksi (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    kode_barang          TEXT NOT NULL,
    judul_barang         TEXT NOT NULL,
    id_anggota           TEXT NOT NULL,
    nama_anggota         TEXT NOT NULL,
    tanggal_pinjam       TEXT NOT NULL,
    tanggal_jatuh_tempo  TEXT NOT NULL,
    tanggal_kembali      TEXT,
    denda                INTEGER NOT NULL DEFAULT 0 CHECK (denda >= 0),
    kondisi_kembali      TEXT,
    status               TEXT NOT NULL CHECK (status IN ('dipinjam', 'dikembalikan')),
    dibuat_pada          TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS pengaturan (
    kunci TEXT PRIMARY KEY,
    nilai TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_transaksi_status ON transaksi (status);
CREATE INDEX IF NOT EXISTS idx_transaksi_barang ON transaksi (kode_barang);
CREATE INDEX IF NOT EXISTS idx_transaksi_anggota ON transaksi (id_anggota);
"""


class BasisData:
    """Pembungkus koneksi SQLite beserta operasi CRUD dasar."""

    def __init__(self, jalur: str | Path = JALUR_DB_BAWAAN) -> None:
        """Membuka database, membuat folder dan tabel bila belum ada."""
        self.jalur = Path(jalur)
        self.jalur.parent.mkdir(parents=True, exist_ok=True)
        self.koneksi = sqlite3.connect(str(self.jalur))
        self.koneksi.row_factory = sqlite3.Row
        self.koneksi.execute("PRAGMA foreign_keys = ON")
        self.buat_tabel()

    # ------------------------------------------------------------------ utilitas
    def buat_tabel(self) -> None:
        """Membuat seluruh tabel dan indeks jika belum tersedia."""
        self.koneksi.executescript(SKEMA)
        self.koneksi.commit()

    def tutup(self) -> None:
        """Menutup koneksi database."""
        self.koneksi.close()

    def __enter__(self) -> "BasisData":
        return self

    def __exit__(self, *_: object) -> None:
        self.tutup()

    @contextmanager
    def transaksi(self) -> Iterator[sqlite3.Connection]:
        """Konteks transaksi atomik manual (commit/rollback)."""
        try:
            yield self.koneksi
        except Exception:
            self.koneksi.rollback()
            raise
        else:
            self.koneksi.commit()

    def _ambil_semua(self, sql: str, parameter: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Menjalankan SELECT dan mengembalikan semua baris sebagai dict."""
        kursor = self.koneksi.execute(sql, parameter)
        return [dict(baris) for baris in kursor.fetchall()]

    def _ambil_satu(self, sql: str, parameter: tuple[Any, ...] = ()) -> Optional[dict[str, Any]]:
        """Menjalankan SELECT dan mengembalikan satu baris atau None."""
        kursor = self.koneksi.execute(sql, parameter)
        baris = kursor.fetchone()
        return dict(baris) if baris is not None else None

    def hitung_baris(self, tabel: str) -> int:
        """Menghitung jumlah baris pada tabel yang namanya sudah divalidasi."""
        tabel_diizinkan = {"barang", "anggota", "transaksi", "pengaturan"}
        if tabel not in tabel_diizinkan:
            raise ValueError(f"Tabel tidak dikenal: {tabel}")
        hasil = self.koneksi.execute(f"SELECT COUNT(*) AS jumlah FROM {tabel}").fetchone()
        return int(hasil["jumlah"]) if hasil is not None else 0

    def ambil_pengaturan(self, kunci: str) -> Optional[str]:
        """Mengambil nilai pengaturan aplikasi."""
        baris = self._ambil_satu("SELECT nilai FROM pengaturan WHERE kunci = ?", (kunci,))
        return str(baris["nilai"]) if baris else None

    def simpan_pengaturan(self, kunci: str, nilai: str) -> None:
        """Menyimpan atau memperbarui pengaturan aplikasi."""
        with self.koneksi:
            self.koneksi.execute(
                """
                INSERT INTO pengaturan (kunci, nilai) VALUES (?, ?)
                ON CONFLICT(kunci) DO UPDATE SET nilai = excluded.nilai
                """,
                (kunci, nilai),
            )

    # ------------------------------------------------------------------- barang
    def ambil_semua_barang(self) -> list[dict[str, Any]]:
        """Mengambil seluruh data barang diurutkan berdasarkan kode."""
        return self._ambil_semua("SELECT * FROM barang ORDER BY kode ASC")

    def ambil_barang(self, kode: str) -> Optional[dict[str, Any]]:
        """Mengambil satu barang berdasarkan kode."""
        return self._ambil_satu("SELECT * FROM barang WHERE kode = ?", (kode,))

    def tambah_barang(self, data: dict[str, Any]) -> None:
        """Menambahkan satu barang baru."""
        with self.koneksi:
            self.koneksi.execute(
                """
                INSERT INTO barang
                    (kode, judul, kategori, penulis, tahun, stok_total,
                     stok_tersedia, lokasi_rak, kondisi)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["kode"],
                    data["judul"],
                    data["kategori"],
                    data["penulis"],
                    int(data["tahun"]),
                    int(data["stok_total"]),
                    int(data["stok_tersedia"]),
                    data["lokasi_rak"],
                    data["kondisi"],
                ),
            )

    def ubah_barang(self, kode: str, data: dict[str, Any]) -> None:
        """Memperbarui seluruh kolom barang berdasarkan kode."""
        with self.koneksi:
            self.koneksi.execute(
                """
                UPDATE barang
                   SET judul = ?, kategori = ?, penulis = ?, tahun = ?,
                       stok_total = ?, stok_tersedia = ?, lokasi_rak = ?, kondisi = ?
                 WHERE kode = ?
                """,
                (
                    data["judul"],
                    data["kategori"],
                    data["penulis"],
                    int(data["tahun"]),
                    int(data["stok_total"]),
                    int(data["stok_tersedia"]),
                    data["lokasi_rak"],
                    data["kondisi"],
                    kode,
                ),
            )

    def hapus_barang(self, kode: str) -> None:
        """Menghapus satu barang berdasarkan kode."""
        with self.koneksi:
            self.koneksi.execute("DELETE FROM barang WHERE kode = ?", (kode,))

    def ubah_stok_tersedia(self, kode: str, jumlah_baru: int) -> None:
        """Mengatur langsung nilai stok tersedia (dipakai saat penyuntingan)."""
        with self.koneksi:
            self.koneksi.execute(
                "UPDATE barang SET stok_tersedia = ? WHERE kode = ?",
                (jumlah_baru, kode),
            )

    def ubah_kondisi_barang(self, kode: str, kondisi: str) -> None:
        """Memperbarui kondisi fisik barang setelah dikembalikan."""
        with self.koneksi:
            self.koneksi.execute(
                "UPDATE barang SET kondisi = ? WHERE kode = ?", (kondisi, kode)
            )

    def daftar_kategori(self) -> list[str]:
        """Mengambil daftar kategori unik yang tersedia."""
        baris = self._ambil_semua(
            "SELECT DISTINCT kategori FROM barang ORDER BY kategori ASC"
        )
        return [str(item["kategori"]) for item in baris]

    def hitung_pinjaman_aktif_barang(self, kode: str) -> int:
        """Menghitung transaksi aktif untuk satu barang."""
        baris = self._ambil_satu(
            "SELECT COUNT(*) AS jumlah FROM transaksi WHERE kode_barang = ? AND status = 'dipinjam'",
            (kode,),
        )
        return int(baris["jumlah"]) if baris else 0

    # ------------------------------------------------------------------ anggota
    def ambil_semua_anggota(self) -> list[dict[str, Any]]:
        """Mengambil seluruh anggota diurutkan berdasarkan ID."""
        return self._ambil_semua("SELECT * FROM anggota ORDER BY id ASC")

    def ambil_anggota(self, id_anggota: str) -> Optional[dict[str, Any]]:
        """Mengambil satu anggota berdasarkan ID."""
        return self._ambil_satu("SELECT * FROM anggota WHERE id = ?", (id_anggota,))

    def tambah_anggota(self, data: dict[str, Any]) -> None:
        """Menambahkan satu anggota baru."""
        with self.koneksi:
            self.koneksi.execute(
                """
                INSERT INTO anggota (id, nama, kontak, aktif, tanggal_daftar)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    data["id"],
                    data["nama"],
                    data["kontak"],
                    1 if data["aktif"] else 0,
                    data["tanggal_daftar"],
                ),
            )

    def ubah_anggota(self, id_anggota: str, data: dict[str, Any]) -> None:
        """Memperbarui data anggota berdasarkan ID."""
        with self.koneksi:
            self.koneksi.execute(
                """
                UPDATE anggota
                   SET nama = ?, kontak = ?, aktif = ?
                 WHERE id = ?
                """,
                (
                    data["nama"],
                    data["kontak"],
                    1 if data["aktif"] else 0,
                    id_anggota,
                ),
            )

    def hapus_anggota(self, id_anggota: str) -> None:
        """Menghapus anggota berdasarkan ID."""
        with self.koneksi:
            self.koneksi.execute("DELETE FROM anggota WHERE id = ?", (id_anggota,))

    def hitung_pinjaman_aktif_anggota(self, id_anggota: str) -> int:
        """Menghitung jumlah pinjaman yang masih aktif milik anggota."""
        baris = self._ambil_satu(
            "SELECT COUNT(*) AS jumlah FROM transaksi WHERE id_anggota = ? AND status = 'dipinjam'",
            (id_anggota,),
        )
        return int(baris["jumlah"]) if baris else 0

    # ---------------------------------------------------------------- transaksi
    def ambil_semua_transaksi(self) -> list[dict[str, Any]]:
        """Mengambil seluruh riwayat transaksi."""
        return self._ambil_semua("SELECT * FROM transaksi ORDER BY id ASC")

    def ambil_transaksi(self, id_transaksi: int) -> Optional[dict[str, Any]]:
        """Mengambil satu transaksi berdasarkan ID."""
        return self._ambil_satu("SELECT * FROM transaksi WHERE id = ?", (id_transaksi,))

    def ambil_transaksi_aktif(self) -> list[dict[str, Any]]:
        """Mengambil transaksi yang belum dikembalikan."""
        return self._ambil_semua(
            "SELECT * FROM transaksi WHERE status = 'dipinjam' ORDER BY id ASC"
        )

    def tambah_transaksi(self, data: dict[str, Any]) -> int:
        """Menyisipkan transaksi lengkap (dipakai untuk data seed/historis)."""
        with self.koneksi:
            kursor = self.koneksi.execute(
                """
                INSERT INTO transaksi
                    (kode_barang, judul_barang, id_anggota, nama_anggota,
                     tanggal_pinjam, tanggal_jatuh_tempo, tanggal_kembali,
                     denda, kondisi_kembali, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["kode_barang"],
                    data["judul_barang"],
                    data["id_anggota"],
                    data["nama_anggota"],
                    data["tanggal_pinjam"],
                    data["tanggal_jatuh_tempo"],
                    data.get("tanggal_kembali"),
                    int(data.get("denda", 0)),
                    data.get("kondisi_kembali"),
                    data.get("status", "dipinjam"),
                ),
            )
            return int(kursor.lastrowid or 0)

    def buat_peminjaman(self, data: dict[str, Any]) -> int:
        """Menyisipkan transaksi pinjam dan mengurangi stok secara atomik.

        Pengurangan memakai syarat ``stok_tersedia > 0`` sehingga aman dari
        stok minus meskipun terjadi permintaan bersamaan.
        """
        with self.koneksi:
            kursor = self.koneksi.execute(
                """
                UPDATE barang
                   SET stok_tersedia = stok_tersedia - 1
                 WHERE kode = ? AND stok_tersedia > 0
                """,
                (data["kode_barang"],),
            )
            if kursor.rowcount != 1:
                raise RuntimeError("Stok barang tidak mencukupi.")
            kursor = self.koneksi.execute(
                """
                INSERT INTO transaksi
                    (kode_barang, judul_barang, id_anggota, nama_anggota,
                     tanggal_pinjam, tanggal_jatuh_tempo, status)
                VALUES (?, ?, ?, ?, ?, ?, 'dipinjam')
                """,
                (
                    data["kode_barang"],
                    data["judul_barang"],
                    data["id_anggota"],
                    data["nama_anggota"],
                    data["tanggal_pinjam"],
                    data["tanggal_jatuh_tempo"],
                ),
            )
            return int(kursor.lastrowid or 0)

    def selesaikan_transaksi(
        self,
        id_transaksi: int,
        tanggal_kembali: str,
        denda: int,
        kondisi_kembali: str,
    ) -> None:
        """Menandai transaksi selesai dan menambah stok secara atomik."""
        with self.koneksi:
            kursor = self.koneksi.execute(
                """
                UPDATE transaksi
                   SET tanggal_kembali = ?, denda = ?, kondisi_kembali = ?,
                       status = 'dikembalikan'
                 WHERE id = ? AND status = 'dipinjam'
                """,
                (tanggal_kembali, int(denda), kondisi_kembali, id_transaksi),
            )
            if kursor.rowcount != 1:
                raise RuntimeError("Transaksi tidak ditemukan atau sudah dikembalikan.")
            baris = self.koneksi.execute(
                "SELECT kode_barang FROM transaksi WHERE id = ?", (id_transaksi,)
            ).fetchone()
            if baris is not None:
                self.koneksi.execute(
                    """
                    UPDATE barang
                       SET stok_tersedia = MIN(stok_total, stok_tersedia + 1)
                     WHERE kode = ?
                    """,
                    (baris["kode_barang"],),
                )
