# Sistem Inventaris & Peminjaman Barang Perpustakaan

Aplikasi terminal **100% Python** untuk mengelola inventaris buku/barang perpustakaan,
keanggotaan, peminjaman, pengembalian, denda keterlambatan, pencarian, dan laporan.
Antarmuka memakai **Textual + Rich**, data disimpan di **SQLite** melalui modul
bawaan `sqlite3` tanpa ORM.

> Tema gelap modern, sidebar navigasi, tabel interaktif, modal form/konfirmasi,
> toast notification, grafik batang Rich, maskot ASCII, dan dukungan mouse +
> keyboard.
-
---

## 1. Fitur Utama

### Dashboard
- Total judul dan total eksemplar barang.
- Stok tersedia dan jumlah transaksi yang sedang dipinjam.
- Jumlah pinjaman terlambat beserta estimasi denda berjalan.
- Jumlah anggota aktif/total.
- Grafik batang stok tersedia per kategori memakai Rich `ProgressBar`.
- Maskot pustakawan ASCII dan tabel peminjaman terbaru.

### Inventaris Barang
- Tambah, lihat, ubah, dan hapus barang.
- Data: kode, judul, kategori, penulis/merk, tahun, stok total, stok tersedia,
  lokasi rak, dan kondisi.
- Pencarian teks multi-kolom + filter kategori + filter status.
- Barang yang masih dipinjam **tidak bisa dihapus**.
- Stok tersedia otomatis dihitung saat menyunting: `stok total - jumlah dipinjam`.

### Anggota
- Tambah, lihat, ubah, dan hapus anggota.
- Data: ID, nama, kontak, status aktif/nonaktif, tanggal daftar.
- Anggota nonaktif tidak boleh meminjam.
- Anggota dengan pinjaman aktif tidak bisa dihapus atau dinonaktifkan.

### Peminjaman
- Pilih anggota aktif dan barang yang stoknya tersedia.
- Tanggal pinjam otomatis hari ini, durasi bawaan **7 hari**.
- Maksimal **3 barang aktif per anggota**.
- Satu anggota tidak boleh meminjam barang yang sama dua kali secara bersamaan.
- Stok berkurang otomatis dan atomik.
- Jatuh tempo dihitung otomatis.

### Pengembalian
- Stok bertambah otomatis.
- Denda keterlambatan **Rp1.000 per hari**.
- Kondisi barang saat kembali dicatat (Baik / Rusak Ringan / Rusak Berat) dan
  memperbarui kondisi inventaris.
- Konfirmasi menampilkan estimasi denda sebelum diproses.

### Pencarian, Riwayat & Laporan
- Pencarian multi-kriteria dengan skor relevansi.
- Merge sort manual untuk pengurutan data.
- Binary search untuk pencarian judul/kode persis dan pencarian awalan judul.
- Riwayat transaksi dengan filter status dan kata kunci.
- Laporan barang terpopuler, anggota paling aktif, dan daftar keterlambatan.

### Validasi & UX
- Validasi seluruh input dengan pesan galat berbahasa Indonesia.
- Konfirmasi sebelum menghapus data.
- Toast notification untuk sukses/galat, modal maskot untuk pesan penting.
- Navigasi keyboard (`1`–`6`, `Ctrl+R`, `F1`, `Q`) dan dukungan mouse.
- Sidebar menyempit otomatis pada terminal sempit.

---

## 2. Struktur Folder

```text
6-sistem/
├── main.py              # entry point, hanya menjalankan aplikasi
├── database.py          # koneksi SQLite, skema, dan CRUD dasar
├── logika.py            # aturan bisnis: validasi, denda, stok, batas pinjam
├── algoritma.py         # merge sort, binary search, pencarian multi-kriteria
├── layanan.py           # service layer UI <-> logika <-> database
├── data_dummy.py        # data seed: 33 barang, 10 anggota, 20 transaksi
├── tampilan.py          # App, Screen, Panel, DataTable, Modal, Toast Textual
├── styles.tcss          # tema gelap modern dan layout responsif
├── maskot.py            # ASCII art maskot perpustakaan
├── test_logika.py       # unit test logika + integrasi service
├── test_algoritma.py    # unit test algoritma manual
├── test_tampilan.py     # test UI headless dengan Textual Pilot
├── requirements.txt
├── README.md
└── data/                # dibuat otomatis saat aplikasi pertama kali berjalan
    └── perpustakaan.db
```

Folder `data/` **tidak perlu dibuat manual**. Folder dan file database dibuat
otomatis pada saat aplikasi pertama kali dijalankan. Jika database masih kosong,
data contoh dari `data_dummy.py` otomatis dimasukkan.

---

## 3. Persyaratan

- Python **3.10+**
- Terminal minimal sekitar **80×24** (disarankan 100×30 atau lebih)
- Dependency: `textual`, `rich`, `pytest` (tercantum di `requirements.txt`)

---

## 4. Cara Menjalankan

Jalankan perintah berikut secara berurutan dari folder proyek:

```bash
python3 -m venv venv
```

```bash
source venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
python main.py
```

**Windows** — gunakan perintah aktivasi berikut pada langkah ke-2:

```bat
venv\Scripts\activate
```

Lalu tetap jalankan:

```bat
pip install -r requirements.txt
python main.py
```

### Menjalankan test

```bash
pytest
```

Atau dengan tampilan lebih ringkas:

```bash
pytest -q
```

---

## 5. Lokasi & Reset Database

- Database default: `data/perpustakaan.db`
- Database dibuat otomatis bila belum ada.
- Untuk mengulang dari data contoh, tutup aplikasi lalu jalankan:

```bash
rm -rf data
```

Jalankan `python main.py` kembali; database baru akan dibuat dan di-seed ulang.

Data seed berisi:
- **33** judul barang pada **9** kategori
- **10** anggota (9 aktif, 1 nonaktif)
- **20** transaksi (12 aktif, 5 di antaranya terlambat, 8 sudah dikembalikan)

Tanggal transaksi seed dihitung relatif terhadap hari ini, sehingga daftar
keterlambatan selalu relevan saat demo.

---

## 6. Pintasan Keyboard

| Tombol | Fungsi |
|--------|--------|
| `1` | Dashboard |
| `2` | Inventaris |
| `3` | Anggota |
| `4` | Peminjaman |
| `5` | Pengembalian |
| `6` | Riwayat & Laporan |
| `Ctrl+R` | Muat ulang seluruh data |
| `F1` | Bantuan & daftar pintasan |
| `Q` | Keluar aplikasi |
| `Tab` / `Shift+Tab` | Pindah fokus |
| `Enter` | Aktifkan tombol / pilih baris |
| `Esc` | Tutup modal / batal |

Footer Textual selalu menampilkan pintasan yang tersedia.

---

## 7. Aturan Bisnis

| Aturan | Nilai |
|--------|-------|
| Durasi pinjam bawaan | 7 hari |
| Durasi minimum–maksimum | 1–30 hari |
| Maksimal pinjaman aktif per anggota | 3 barang |
| Denda keterlambatan | Rp1.000/hari |
| Stok tersedia | `stok total - jumlah eksemplar dipinjam` |
| Barang tidak bisa dihapus | Jika masih ada transaksi berstatus `dipinjam` |
| Anggota tidak bisa dihapus/nonaktif | Jika masih punya pinjaman aktif |
| Anggota nonaktif | Tidak boleh meminjam |

Perhitungan denda:

```text
denda = max(0, tanggal_kembali - tanggal_jatuh_tempo) × Rp1.000
```

---

## 8. Arsitektur

Alur data satu arah dan tanggung jawab terpisah:

```text
tampilan.py (UI Textual)
        │  memanggil method service
        ▼
layanan.py (orkestrasi + validasi + transaksi)
        │                    │
        ▼                    ▼
logika.py (aturan)     algoritma.py (sort/search manual)
        │
        ▼
database.py (SQLite + query berparameter)
        │
        ▼
data/perpustakaan.db
```

- **UI tidak pernah mengeksekusi SQL.** Semua akses data melalui `layanan.py`.
- Seluruh query SQL memakai parameter binding (`?`) untuk mencegah SQL injection.
- Operasi pinjam dan kembali dibungkus transaksi database atomik.
- Data seed dimuat sekali, ditandai di tabel `pengaturan`, sehingga tidak
  terduplikasi saat aplikasi dijalankan ulang.

---

## 9. Cara Mengetes Setiap Fitur Secara Manual

Jalankan `python main.py`, lalu ikuti skenario berikut.

### A. Dashboard
1. Buka aplikasi; panel pertama adalah **Dashboard**.
2. Pastikan kartu **Total Judul = 33**, **Total Eksemplar = 113**, dan
   **Sedang Dipinjam = 12**.
3. Periksa kartu **Terlambat** menunjukkan angka > 0 dan estimasi denda.
4. Scroll ke bawah: tampil grafik batang stok per kategori, maskot ASCII, dan
   tabel peminjaman terbaru.
5. Klik **Segarkan**; muncul toast informasi.

### B. Inventaris — tambah & validasi
1. Tekan `2` atau klik **Inventaris**.
2. Klik **+ Tambah**.
3. Langsung klik **Simpan** tanpa mengisi apa pun.
   - Form tetap terbuka, tampil pesan galat lengkap, dan fokus pindah ke field
     pertama yang salah.
4. Isi kode `B034`, judul `Uji Coba`, kategori `Teknologi`, penulis `Tester`,
   tahun `2024`, stok total `2`, stok tersedia `2`, rak `Z-01`, kondisi `Baik`.
5. Klik **Simpan**; tabel bertambah menjadi 34 baris.

### C. Inventaris — edit
1. Pilih baris `B034`, klik **Edit**.
2. Ubah judul/stok total; kode dan stok tersedia dinonaktifkan.
3. Stok tersedia otomatis menjadi `stok total - jumlah dipinjam`.
4. Simpan; perubahan langsung terlihat pada tabel.

### D. Inventaris — hapus & perlindungan pinjaman
1. Coba pilih barang yang sedang dipinjam, misalnya `B001` (Algoritma dan
   Pemrograman Dasar).
2. Klik **Hapus** → **Ya, hapus**.
3. Muncul modal galat bahwa barang tidak dapat dihapus karena sedang dipinjam.
4. Pilih barang yang tidak sedang dipinjam, misalnya `B033`, klik **Hapus** →
   **Ya, hapus**; barang terhapus dan baris berkurang.

### E. Pencarian & filter inventaris
1. Ketik `algoritma` di kolom cari lalu Enter/klik **Cari**; hanya judul yang
   relevan tampil.
2. Klik **Reset** untuk menghapus filter.
3. Pilih kategori `Fiksi`; tampil 6 judul.
4. Pilih status `Sedang dipinjam`; tampil 12 judul.
5. Pilih status `Stok habis`; tampil 0 (semua stok seed masih tersedia).
6. Pencarian memakai `merge_sort` untuk relevansi/alfabetis dan `binary search`
   tersedia lewat fungsi `cari_judul`, `cari_kode`, `cari_awalan_judul`.

### F. Anggota
1. Tekan `3`; tabel menampilkan 10 anggota.
2. Cari `Rina`; hanya anggota terkait tampil.
3. Filter **Nonaktif saja**; tampil `A010 — Bagas Nugroho`.
4. Tambah anggota `A011`; validasi ID duplikat/kontak tidak valid akan ditolak.
5. Coba hapus anggota yang punya pinjaman aktif; aplikasi menolak dengan pesan.
6. Anggota nonaktif tidak muncul pada pilihan form peminjaman.

### G. Peminjaman
1. Tekan `4`.
2. Pilih anggota `A009 — Wulan Sari`; informasi kuota menampilkan
   `pinjaman aktif 1/3 • sisa kuota 2`.
3. Pilih barang `B033 — Filosofi Teras` yang stoknya tersedia.
4. Biarkan durasi `7`; tanggal jatuh tempo otomatis tampil.
5. Klik **Pinjam Sekarang**; muncul modal sukses bergambar maskot, stok `B033`
   berkurang 1, dan transaksi masuk tabel pinjaman aktif.
6. Ulangi hingga anggota memiliki 3 pinjaman aktif, lalu coba pinjam ke-4:
   aplikasi menolak dengan pesan batas maksimal.
7. Coba pilih anggota nonaktif: tidak tersedia di daftar.
8. Coba pinjam barang yang sama dua kali: ditolak.

### H. Pengembalian & denda
1. Tekan `5`; daftar pinjaman aktif tampil lengkap dengan status dan estimasi
   denda.
2. Pilih transaksi yang terlambat (misalnya pinjaman `B018` yang jatuh tempo
   8 hari lalu); info denda muncul.
3. Pilih kondisi barang, klik **Kembalikan Barang**.
4. Konfirmasi menampilkan judul, anggota, jatuh tempo, dan denda.
5. Klik **Ya, kembalikan**; modal sukses menampilkan denda, stok bertambah 1,
   dan transaksi hilang dari daftar aktif.
6. Coba proses transaksi yang sama dua kali; aplikasi menolak karena sudah
   dikembalikan.
7. Denda dapat diverifikasi: keterlambatan 2 hari = `Rp2.000`.

### I. Riwayat & laporan
1. Tekan `6`.
2. Tab **Riwayat Transaksi**: 20 transaksi, urut tanggal terbaru.
3. Filter **Terlambat**; hanya pinjaman aktif yang lewat jatuh tempo tampil.
4. Cari `Rina`; tampil 3 transaksi miliknya.
5. Tab **Barang Terpopuler**: barang dengan jumlah peminjaman terbanyak di
   peringkat atas.
6. Tab **Anggota Paling Aktif**: anggota dengan transaksi terbanyak.
7. Tab **Daftar Keterlambatan**: hari terlambat dan denda estimasi, diurutkan
   dari keterlambatan terbesar.

### J. UI/UX, keyboard, mouse, responsif
1. Klik setiap tombol sidebar; panel berganti dan tombol aktif tersorot.
2. Tekan `1`–`6`; navigasi bekerja tanpa mouse.
3. Tekan `F1`; modal bantuan + maskot tampil.
4. Perkecil terminal hingga lebar < 100 kolom; sidebar menyempit otomatis dan
   toolbar filter berpindah baris agar tidak terpotong.
5. Klik baris tabel lalu gunakan tombol aksi; `Esc` menutup modal.
6. Tekan `Ctrl+R`; seluruh panel dimuat ulang.

---

## 10. Test Otomatis

```bash
pytest -q
```

Hasil yang diharapkan:

```text
41 passed
```

Cakupan test:

| File | Cakupan |
|------|---------|
| `test_algoritma.py` | merge sort naik/turun/stabil, binary search, lower bound, pencarian judul/kode/awalan, filter multi-kriteria, pencarian transaksi, peringkat |
| `test_logika.py` | denda, jatuh tempo, format Rupiah/tanggal, validasi barang/anggota/peminjaman/pengembalian, seed data, CRUD, batas 3 pinjaman, stok, transaksi atomik, pengembalian, larangan hapus, laporan, dashboard |
| `test_tampilan.py` | render dashboard + maskot, pencarian/filter tabel, navigasi keyboard & mouse, modal tambah barang, validasi inline, konfirmasi hapus, alur pinjam–kembali lewat UI, tab/filter laporan, terminal 80×24 |

Contoh menjalankan test tertentu:

```bash
pytest test_logika.py -q
pytest test_algoritma.py -q
pytest test_tampilan.py -q
pytest test_logika.py::test_pengembalian_menambah_stok_dan_hitung_denda -q
```

---

## 11. Troubleshooting

- **`ModuleNotFoundError: textual`** — pastikan virtual environment aktif dan
  `pip install -r requirements.txt` sudah dijalankan.
- **Tampilan terpotong** — perbesar terminal (disarankan minimal 100×30).
- **Karakter/emoji tidak rapi** — gunakan font monospace yang mendukung Unicode.
- **Ingin data bersih dari awal** — hapus folder `data/`, lalu jalankan ulang.
- **Database digunakan proses lain** — tutup instance aplikasi lain sebelum
  menjalankan kembali.
