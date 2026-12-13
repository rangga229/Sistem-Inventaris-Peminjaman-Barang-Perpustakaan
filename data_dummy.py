"""Data contoh untuk mengisi database saat pertama kali dijalankan.

Tanggal transaksi memakai offset hari relatif terhadap hari ini agar daftar
keterlambatan selalu relevan ketika aplikasi didemokan.
"""

from __future__ import annotations

import copy
from typing import Any

# 33 judul buku/barang pada 9 kategori.
BARANG: list[dict[str, Any]] = [
    {"kode": "B001", "judul": "Algoritma dan Pemrograman Dasar", "kategori": "Teknologi", "penulis": "Rinaldi Munir", "tahun": 2019, "stok_total": 5, "lokasi_rak": "A-01", "kondisi": "Baik"},
    {"kode": "B002", "judul": "Struktur Data dengan Python", "kategori": "Teknologi", "penulis": "Budi Raharjo", "tahun": 2022, "stok_total": 4, "lokasi_rak": "A-02", "kondisi": "Baik"},
    {"kode": "B003", "judul": "Basis Data Relasional", "kategori": "Teknologi", "penulis": "Fathansyah", "tahun": 2018, "stok_total": 3, "lokasi_rak": "A-03", "kondisi": "Baik"},
    {"kode": "B004", "judul": "Jaringan Komputer Modern", "kategori": "Teknologi", "penulis": "Andrew Tanenbaum", "tahun": 2020, "stok_total": 3, "lokasi_rak": "A-04", "kondisi": "Rusak Ringan"},
    {"kode": "B005", "judul": "Kecerdasan Buatan Praktis", "kategori": "Teknologi", "penulis": "Suyanto", "tahun": 2023, "stok_total": 4, "lokasi_rak": "A-05", "kondisi": "Baik"},
    {"kode": "B006", "judul": "Pemrograman Web Python", "kategori": "Teknologi", "penulis": "Abdul Kadir", "tahun": 2021, "stok_total": 5, "lokasi_rak": "A-06", "kondisi": "Baik"},
    {"kode": "B007", "judul": "Sistem Operasi Linux", "kategori": "Teknologi", "penulis": "Onno W. Purbo", "tahun": 2017, "stok_total": 2, "lokasi_rak": "A-07", "kondisi": "Rusak Ringan"},
    {"kode": "B008", "judul": "Keamanan Siber untuk Pemula", "kategori": "Teknologi", "penulis": "Pratama Persadha", "tahun": 2024, "stok_total": 3, "lokasi_rak": "A-08", "kondisi": "Baik"},
    {"kode": "B009", "judul": "Laskar Pelangi", "kategori": "Fiksi", "penulis": "Andrea Hirata", "tahun": 2005, "stok_total": 6, "lokasi_rak": "B-01", "kondisi": "Baik"},
    {"kode": "B010", "judul": "Bumi Manusia", "kategori": "Fiksi", "penulis": "Pramoedya Ananta Toer", "tahun": 1980, "stok_total": 4, "lokasi_rak": "B-02", "kondisi": "Baik"},
    {"kode": "B011", "judul": "Perahu Kertas", "kategori": "Fiksi", "penulis": "Dee Lestari", "tahun": 2009, "stok_total": 3, "lokasi_rak": "B-03", "kondisi": "Baik"},
    {"kode": "B012", "judul": "Sang Pemimpi", "kategori": "Fiksi", "penulis": "Andrea Hirata", "tahun": 2006, "stok_total": 4, "lokasi_rak": "B-04", "kondisi": "Rusak Ringan"},
    {"kode": "B013", "judul": "Cantik Itu Luka", "kategori": "Fiksi", "penulis": "Eka Kurniawan", "tahun": 2002, "stok_total": 2, "lokasi_rak": "B-05", "kondisi": "Baik"},
    {"kode": "B014", "judul": "Hujan", "kategori": "Fiksi", "penulis": "Tere Liye", "tahun": 2016, "stok_total": 5, "lokasi_rak": "B-06", "kondisi": "Baik"},
    {"kode": "B015", "judul": "Cosmos", "kategori": "Sains", "penulis": "Carl Sagan", "tahun": 1980, "stok_total": 3, "lokasi_rak": "C-01", "kondisi": "Baik"},
    {"kode": "B016", "judul": "Sapiens: Riwayat Singkat Umat Manusia", "kategori": "Sejarah", "penulis": "Yuval Noah Harari", "tahun": 2011, "stok_total": 4, "lokasi_rak": "C-02", "kondisi": "Baik"},
    {"kode": "B017", "judul": "Ringkasan Sains Modern", "kategori": "Sains", "penulis": "Bill Bryson", "tahun": 2003, "stok_total": 2, "lokasi_rak": "C-03", "kondisi": "Baik"},
    {"kode": "B018", "judul": "Fisika Dasar", "kategori": "Sains", "penulis": "Halliday dan Resnick", "tahun": 2014, "stok_total": 6, "lokasi_rak": "C-04", "kondisi": "Baik"},
    {"kode": "B019", "judul": "Kimia Organik", "kategori": "Sains", "penulis": "Harold Hart", "tahun": 2012, "stok_total": 3, "lokasi_rak": "C-05", "kondisi": "Rusak Ringan"},
    {"kode": "B020", "judul": "Sejarah Indonesia Modern", "kategori": "Sejarah", "penulis": "M.C. Ricklefs", "tahun": 2008, "stok_total": 3, "lokasi_rak": "D-01", "kondisi": "Baik"},
    {"kode": "B021", "judul": "Sejarah Dunia yang Disembunyikan", "kategori": "Sejarah", "penulis": "Jonathan Black", "tahun": 2010, "stok_total": 2, "lokasi_rak": "D-02", "kondisi": "Baik"},
    {"kode": "B022", "judul": "Nusantara: Sejarah Indonesia", "kategori": "Sejarah", "penulis": "Bernard Vlekke", "tahun": 2008, "stok_total": 2, "lokasi_rak": "D-03", "kondisi": "Baik"},
    {"kode": "B023", "judul": "Manajemen Keuangan Pribadi", "kategori": "Bisnis", "penulis": "Safir Senduk", "tahun": 2019, "stok_total": 4, "lokasi_rak": "E-01", "kondisi": "Baik"},
    {"kode": "B024", "judul": "UMKM Naik Kelas", "kategori": "Bisnis", "penulis": "Bob Sadino", "tahun": 2015, "stok_total": 3, "lokasi_rak": "E-02", "kondisi": "Baik"},
    {"kode": "B025", "judul": "Kewirausahaan Kreatif", "kategori": "Bisnis", "penulis": "Hendro", "tahun": 2020, "stok_total": 3, "lokasi_rak": "E-03", "kondisi": "Baik"},
    {"kode": "B026", "judul": "Ensiklopedia Indonesia", "kategori": "Referensi", "penulis": "Tim Penyusun", "tahun": 2016, "stok_total": 2, "lokasi_rak": "F-01", "kondisi": "Baik"},
    {"kode": "B027", "judul": "Kamus Besar Bahasa Indonesia", "kategori": "Referensi", "penulis": "Badan Bahasa", "tahun": 2021, "stok_total": 3, "lokasi_rak": "F-02", "kondisi": "Baik"},
    {"kode": "B028", "judul": "Atlas Dunia Lengkap", "kategori": "Referensi", "penulis": "Tim Kartografi", "tahun": 2018, "stok_total": 2, "lokasi_rak": "F-03", "kondisi": "Baik"},
    {"kode": "B029", "judul": "Cerita Anak Nusantara", "kategori": "Anak", "penulis": "Murti Bunanta", "tahun": 2017, "stok_total": 5, "lokasi_rak": "G-01", "kondisi": "Baik"},
    {"kode": "B030", "judul": "Petualangan Si Kancil", "kategori": "Anak", "penulis": "Ki Darto", "tahun": 2014, "stok_total": 4, "lokasi_rak": "G-02", "kondisi": "Baik"},
    {"kode": "B031", "judul": "Menggambar untuk Anak", "kategori": "Seni", "penulis": "Rudi Susanto", "tahun": 2018, "stok_total": 3, "lokasi_rak": "H-01", "kondisi": "Baik"},
    {"kode": "B032", "judul": "Sejarah Seni Rupa Indonesia", "kategori": "Seni", "penulis": "Soedarso Sp", "tahun": 2011, "stok_total": 2, "lokasi_rak": "H-02", "kondisi": "Rusak Berat"},
    {"kode": "B033", "judul": "Filosofi Teras", "kategori": "Pengembangan Diri", "penulis": "Henry Manampiring", "tahun": 2018, "stok_total": 4, "lokasi_rak": "B-07", "kondisi": "Baik"},
]

# 10 anggota, satu di antaranya nonaktif untuk menguji validasi.
ANGGOTA: list[dict[str, Any]] = [
    {"id": "A001", "nama": "Rina Kartika", "kontak": "0812-3456-7890", "aktif": True, "tanggal_daftar": "2024-01-15"},
    {"id": "A002", "nama": "Dimas Saputra", "kontak": "0857-1122-3344", "aktif": True, "tanggal_daftar": "2024-02-03"},
    {"id": "A003", "nama": "Siti Nurhaliza", "kontak": "0813-9988-7766", "aktif": True, "tanggal_daftar": "2024-03-21"},
    {"id": "A004", "nama": "Andi Wijaya", "kontak": "0821-4455-6677", "aktif": True, "tanggal_daftar": "2024-05-09"},
    {"id": "A005", "nama": "Maya Lestari", "kontak": "0852-7788-9900", "aktif": True, "tanggal_daftar": "2024-07-30"},
    {"id": "A006", "nama": "Fajar Ramadhan", "kontak": "0877-2233-4455", "aktif": True, "tanggal_daftar": "2024-09-12"},
    {"id": "A007", "nama": "Nadia Putri", "kontak": "0819-3344-5566", "aktif": True, "tanggal_daftar": "2024-11-05"},
    {"id": "A008", "nama": "Rizky Pratama", "kontak": "0838-5566-7788", "aktif": True, "tanggal_daftar": "2025-01-18"},
    {"id": "A009", "nama": "Wulan Sari", "kontak": "0812-6677-8899", "aktif": True, "tanggal_daftar": "2025-03-02"},
    {"id": "A010", "nama": "Bagas Nugroho", "kontak": "0896-7788-9900", "aktif": False, "tanggal_daftar": "2023-08-14"},
]

# 20 transaksi: 12 masih dipinjam (5 terlambat) dan 8 sudah dikembalikan.
TRANSAKSI: list[dict[str, Any]] = [
    {"kode_barang": "B001", "id_anggota": "A001", "pinjam_berapa_hari_lalu": 2, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B014", "id_anggota": "A001", "pinjam_berapa_hari_lalu": 10, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B002", "id_anggota": "A002", "pinjam_berapa_hari_lalu": 1, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B009", "id_anggota": "A003", "pinjam_berapa_hari_lalu": 12, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B029", "id_anggota": "A003", "pinjam_berapa_hari_lalu": 3, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B004", "id_anggota": "A004", "pinjam_berapa_hari_lalu": 9, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B010", "id_anggota": "A005", "pinjam_berapa_hari_lalu": 0, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B005", "id_anggota": "A006", "pinjam_berapa_hari_lalu": 5, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B018", "id_anggota": "A007", "pinjam_berapa_hari_lalu": 15, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B006", "id_anggota": "A008", "pinjam_berapa_hari_lalu": 2, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B023", "id_anggota": "A009", "pinjam_berapa_hari_lalu": 4, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B015", "id_anggota": "A002", "pinjam_berapa_hari_lalu": 20, "durasi": 7, "status": "dipinjam"},
    {"kode_barang": "B011", "id_anggota": "A001", "pinjam_berapa_hari_lalu": 20, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 15, "kondisi_kembali": "Baik"},
    {"kode_barang": "B020", "id_anggota": "A002", "pinjam_berapa_hari_lalu": 32, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 22, "kondisi_kembali": "Baik"},
    {"kode_barang": "B013", "id_anggota": "A003", "pinjam_berapa_hari_lalu": 25, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 15, "kondisi_kembali": "Rusak Ringan"},
    {"kode_barang": "B001", "id_anggota": "A004", "pinjam_berapa_hari_lalu": 18, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 12, "kondisi_kembali": "Baik"},
    {"kode_barang": "B030", "id_anggota": "A005", "pinjam_berapa_hari_lalu": 40, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 30, "kondisi_kembali": "Rusak Ringan"},
    {"kode_barang": "B026", "id_anggota": "A006", "pinjam_berapa_hari_lalu": 14, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 13, "kondisi_kembali": "Baik"},
    {"kode_barang": "B031", "id_anggota": "A007", "pinjam_berapa_hari_lalu": 22, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 14, "kondisi_kembali": "Baik"},
    {"kode_barang": "B003", "id_anggota": "A008", "pinjam_berapa_hari_lalu": 35, "durasi": 7, "status": "dikembalikan", "kembali_berapa_hari_lalu": 28, "kondisi_kembali": "Baik"},
]


def data_awal() -> dict[str, list[dict[str, Any]]]:
    """Mengembalikan salinan data seed agar konstanta asli tidak termutasi."""
    return {
        "barang": copy.deepcopy(BARANG),
        "anggota": copy.deepcopy(ANGGOTA),
        "transaksi": copy.deepcopy(TRANSAKSI),
    }
