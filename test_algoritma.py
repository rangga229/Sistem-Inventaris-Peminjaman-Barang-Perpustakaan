"""Pengujian algoritma manual: merge sort, binary search, dan pencarian."""

from __future__ import annotations

from algoritma import (
    batas_bawah,
    cari_awalan_judul,
    cari_barang,
    cari_biner,
    cari_judul,
    cari_kode,
    cari_transaksi,
    merge_sort,
    normalisasi,
    urutkan_barang,
    urutkan_peringkat,
    urutkan_transaksi_terbaru,
)

DATA_BARANG = [
    {
        "kode": "B002",
        "judul": "Beta Sains",
        "kategori": "Sains",
        "penulis": "Budi",
        "tahun": 2021,
        "stok_total": 3,
        "stok_tersedia": 1,
        "lokasi_rak": "C-02",
        "kondisi": "Baik",
    },
    {
        "kode": "B001",
        "judul": "Alpha Teknologi",
        "kategori": "Teknologi",
        "penulis": "Andi",
        "tahun": 2020,
        "stok_total": 4,
        "stok_tersedia": 4,
        "lokasi_rak": "A-01",
        "kondisi": "Baik",
    },
    {
        "kode": "B003",
        "judul": "Gamma Sejarah",
        "kategori": "Sejarah",
        "penulis": "Citra",
        "tahun": 2019,
        "stok_total": 2,
        "stok_tersedia": 0,
        "lokasi_rak": "D-03",
        "kondisi": "Rusak Ringan",
    },
    {
        "kode": "B004",
        "judul": "Beta Lanjutan",
        "kategori": "Sains",
        "penulis": "Dewi",
        "tahun": 2022,
        "stok_total": 2,
        "stok_tersedia": 2,
        "lokasi_rak": "C-04",
        "kondisi": "Baik",
    },
]


def test_normalisasi() -> None:
    assert normalisasi("  Buku   Besar  ") == "buku besar"
    assert normalisasi(None) == ""


def test_merge_sort_menaik_dan_menurun() -> None:
    angka = [5, 2, 9, 1, 5, 6]
    assert merge_sort(angka) == [1, 2, 5, 5, 6, 9]
    assert merge_sort(angka, menurun=True) == [9, 6, 5, 5, 2, 1]
    assert angka == [5, 2, 9, 1, 5, 6]  # daftar asli tidak berubah


def test_merge_sort_dengan_kunci_dan_stabil() -> None:
    data = [("a", 2), ("b", 1), ("c", 2), ("d", 1), ("e", 2)]
    hasil = merge_sort(data, kunci=lambda item: item[1])
    assert [item[0] for item in hasil] == ["b", "d", "a", "c", "e"]
    hasil_menurun = merge_sort(data, kunci=lambda item: item[1], menurun=True)
    assert [item[0] for item in hasil_menurun] == ["a", "c", "e", "b", "d"]


def test_merge_sort_daftar_kosong_dan_satu() -> None:
    assert merge_sort([]) == []
    assert merge_sort([("x", 1)]) == [("x", 1)]


def test_binary_search_dan_batas_bawah() -> None:
    angka = merge_sort([10, 20, 20, 30, 40])
    assert cari_biner(angka, 20) == 1
    assert cari_biner(angka, 10) == 0
    assert cari_biner(angka, 40) == 4
    assert cari_biner(angka, 25) is None
    assert batas_bawah(angka, 20) == 1
    assert batas_bawah(angka, 15) == 1
    assert batas_bawah(angka, 99) == 5


def test_binary_search_objek_dengan_kunci() -> None:
    data = merge_sort(DATA_BARANG, kunci=lambda item: item["kode"])
    indeks = cari_biner(data, "B003", kunci=lambda item: item["kode"])
    assert indeks is not None
    assert data[indeks]["judul"] == "Gamma Sejarah"


def test_cari_judul_persis_tidak_peka_huruf_besar() -> None:
    hasil = cari_judul(DATA_BARANG, "  alpha   TEKNOLOGI ")
    assert hasil is not None
    assert hasil["kode"] == "B001"
    assert cari_judul(DATA_BARANG, "Tidak Ada") is None


def test_cari_awalan_judul() -> None:
    hasil = cari_awalan_judul(DATA_BARANG, "beta")
    assert [item["kode"] for item in hasil] == ["B004", "B002"]
    assert cari_awalan_judul(DATA_BARANG, "zzz") == []
    assert cari_awalan_judul(DATA_BARANG, "") == []


def test_cari_kode_binary_search() -> None:
    hasil = cari_kode(DATA_BARANG, "b004")
    assert hasil is not None
    assert hasil["judul"] == "Beta Lanjutan"


def test_cari_barang_multi_kriteria() -> None:
    hasil = cari_barang(DATA_BARANG, kategori="Sains")
    assert {item["kode"] for item in hasil} == {"B002", "B004"}

    hasil_teks = cari_barang(DATA_BARANG, kata_kunci="budi")
    assert [item["kode"] for item in hasil_teks] == ["B002"]

    hasil_status = cari_barang(DATA_BARANG, status="habis")
    assert [item["kode"] for item in hasil_status] == ["B003"]

    hasil_dipinjam = cari_barang(DATA_BARANG, status="dipinjam")
    assert {item["kode"] for item in hasil_dipinjam} == {"B002", "B003"}

    hasil_tersedia = cari_barang(DATA_BARANG, status="tersedia")
    assert {item["kode"] for item in hasil_tersedia} == {"B001", "B002", "B004"}


def test_cari_barang_urut_relevansi_lalu_judul() -> None:
    hasil = cari_barang(DATA_BARANG, kata_kunci="beta")
    # Kedua judul dimulai dengan "Beta", lalu diurutkan alfabetis.
    assert [item["kode"] for item in hasil] == ["B004", "B002"]

    hasil_kode = cari_barang(DATA_BARANG, kata_kunci="B001")
    assert hasil_kode[0]["kode"] == "B001"

    hasil_tanpa_kata = cari_barang(DATA_BARANG)
    assert [item["judul"] for item in hasil_tanpa_kata] == [
        "Alpha Teknologi",
        "Beta Lanjutan",
        "Beta Sains",
        "Gamma Sejarah",
    ]


def test_cari_barang_multi_token_dan_tidak_ada() -> None:
    assert [item["kode"] for item in cari_barang(DATA_BARANG, "sains c-02")] == ["B002"]
    assert cari_barang(DATA_BARANG, "kata tidak ada") == []


def test_urutkan_barang() -> None:
    hasil = urutkan_barang(DATA_BARANG)
    assert [item["judul"] for item in hasil] == [
        "Alpha Teknologi",
        "Beta Lanjutan",
        "Beta Sains",
        "Gamma Sejarah",
    ]


def test_cari_transaksi_multi_kata() -> None:
    data = [
        {
            "id": 1,
            "kode_barang": "B001",
            "judul_barang": "Algoritma",
            "id_anggota": "A001",
            "nama_anggota": "Rina",
        },
        {
            "id": 2,
            "kode_barang": "B002",
            "judul_barang": "Basis Data",
            "id_anggota": "A002",
            "nama_anggota": "Dimas",
        },
    ]
    assert [item["id"] for item in cari_transaksi(data, "rina algoritma")] == [1]
    assert [item["id"] for item in cari_transaksi(data, "A002")] == [2]
    assert cari_transaksi(data, "") == data


def test_urutkan_transaksi_terbaru_dan_peringkat() -> None:
    transaksi = [
        {"id": 1, "tanggal_pinjam": "2026-01-01"},
        {"id": 3, "tanggal_pinjam": "2026-03-01"},
        {"id": 2, "tanggal_pinjam": "2026-02-01"},
    ]
    assert [item["id"] for item in urutkan_transaksi_terbaru(transaksi)] == [3, 2, 1]

    peringkat = [
        {"judul": "Beta", "jumlah": 2},
        {"judul": "Alpha", "jumlah": 2},
        {"judul": "Gamma", "jumlah": 5},
    ]
    hasil = urutkan_peringkat(peringkat)
    assert [item["judul"] for item in hasil] == ["Gamma", "Alpha", "Beta"]
