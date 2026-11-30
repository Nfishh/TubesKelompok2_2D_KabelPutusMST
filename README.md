# Palapa Link — Dynamic MST Simulator (Case 24: Kabel Putus)
## Kelompok 2
- **Arif Habibi Simamora - 251524095**
- **Muhammad Nafis Idris - 251524116**
- **Muhammad Rifki Aunur Rahman - 251524116**
- **Rusdya Setiyo Aji - 251524122**

### Fitur Utama
- **4 Algoritma MST**: `Static Kruskal`, `Static Prim`, `Subtree Repair`, dan `Dynamic HDT`.
- **Simulasi Bencana Acak (memutus tepat 1 edge aktif)**:
  - **Aktivitas Nelayan** (jangkar / penangkapan ikan) → hanya memengaruhi kabel laut (`OSP Laut, Selat/Pulau` & `OSP Laut, pesisir`).
  - **Proyek Galian** (pertambangan / pengerukan) → hanya memengaruhi kabel darat (`OSP Darat`).
  - **Gempa Bumi** → dapat memengaruhi seluruh jenis koneksi (`OSP Laut`, `OSP Darat`, dan `Radio Microwave`).
- **Kontrol Edge Manual**: memutus dan memulihkan edge mana saja secara bebas, plus tombol **Reset** ke kondisi awal.
- **Playback `execution_plan`**: menjalankan skenario resmi 6 langkah pada `case_24_kabel_putus.yaml` secara bertahap.
- **Benchmark Multi-Algoritma**: perbandingan performa *real-time* di setiap aksi serta *benchmark* penuh seluruh `execution_plan` dalam satu tabel.

---

## 1. Setup Lingkungan

### Prasyarat
- **Python 3.12+** (lihat `.python-version`)
- **Git** (opsional, untuk clone repositori)

### Langkah 1 — Clone & Masuk ke Folder Proyek
```bash
git clone https://github.com/Nfishh/TubesKelompok2_2D_KabelPutusMST.git
cd TubesKelompok2_2D_KabelPutusMST
```

### Langkah 2 — Buat dan Aktifkan Virtual Environment (`.venv`)

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Langkah 3 — Install Dependensi

```bash
pip install -r requirements.txt
pip install -r ui/requirements-ui.txt
```

---

## 2. Tutorial Menggunakan Aplikasi GUI

### Menjalankan Aplikasi
Pastikan `.venv` sudah aktif, lalu jalankan dari *root* proyek:

```bash
python -m ui.main
```

*(Atau tanpa mengaktifkan venv di Windows PowerShell: `.venv\Scripts\python.exe -m ui.main`)*

### Panduan Langkah demi Langkah di GUI

#### 1. Memulai Sesi Simulasi
1. Pada sidebar kiri (**Konfigurasi simulasi**), pilih algoritma utama pada dropdown **Algoritma MST** (`Static Kruskal`, `Static Prim`, `Subtree Repair`, atau `Dynamic HDT`).
2. Biarkan switch **Bandingkan semua algoritma** aktif jika ingin melihat perbandingan performa keempat algoritma secara langsung di setiap aksi.
3. Klik **Mulai Sesi Simulasi**. Peta topologi 44 node Palapa Ring Timur dan MST awalnya akan tampil di panel tengah.

#### 2. Membaca Peta Topologi & Status Konektivitas
- Anda dapat melakukan **zoom** dan **geser (pan)** langsung pada area peta.
- **Arti warna dan gaya garis**:
  - **Biru solid** — `MST · OSP Laut`
  - **Hijau solid** — `MST · OSP Darat`
  - **Kuning titik-titik** — `MST · Radio Microwave`
  - **Abu-abu solid / kuning redup titik-titik** — Jalur cadangan aktif (*Non-MST*)
  - **Merah putus-putus** — Kabel / menara yang sedang putus
- **Badge Konektivitas** (pojok kanan atas panel peta):
  - **Hijau (`Terhubung (44 node)`)**: seluruh jaringan masih berada dalam satu komponen utuh.
  - **Merah (`Terpecah: N komponen [...]`)**: *bridge* putus dan jaringan terpecah menjadi *Spanning Forest* (mis. `[34, 10]` node).

#### 3. Simulasi Bencana Acak
Pada seksi **Simulasi bencana acak** di sidebar, klik salah satu tombol untuk memutus **1 edge aktif secara acak**:
- **Aktivitas Nelayan** — hanya memilih edge `OSP Laut`.
- **Proyek Galian** — hanya memilih edge `OSP Darat`.
- **Gempa Bumi** — memilih dari seluruh edge aktif (`OSP Laut`, `OSP Darat`, `Radio Microwave`).

Jika seluruh kabel pada kategori tersebut sudah terputus, sistem akan menampilkan pemberitahuan di panel **STATUS SISTEM** tanpa crash.

#### 4. Memutus & Memulihkan Edge Secara Bebas (Manual)
1. Pada seksi **Kontrol edge manual**, buka dropdown **Pilih Edge**. Setiap edge ditandai status `[AKTIF]` atau `[PUTUS]` beserta jenis koneksinya.
2. Klik **Putus** untuk memutus edge yang dipilih, atau klik **Pulihkan** untuk menyambungkannya kembali ke bobot aslinya.
3. Klik **Reset** pada seksi **Kontrol simulasi** untuk memulihkan seluruh edge ke kondisi awal.

#### 5. Menjalankan `execution_plan` & Benchmark Multi-Algoritma
- **Playback Step-by-Step**: klik **Jalankan Event Berikutnya** secara bertahap untuk menjalankan 6 skenario resmi di [case_24_kabel_putus.yaml](cases/scenarios/case_24_kabel_putus.yaml) (Step 1–3 pemutusan hingga terpecah 2 komponen `[34, 10]`, Step 4–6 pemulihan bertahap hingga pulih total).
- **Benchmark Real-Time**: perhatikan bagian **Benchmark Real-Time** di panel kanan untuk melihat perbandingan `Waktu (ms)` dan `Steps` keempat algoritma pada aksi terakhir.
- **Benchmark Full Plan**: klik **Benchmark Full Plan** di sidebar untuk menjalankan seluruh 6 event pada semua algoritma secara terisolasi. Dialog tabel akan menampilkan `Init (ms)`, `Reroute (ms)`, `Total (ms)`, `Steps`, `Final Cost`, dan `Speedup` tanpa mengganggu kondisi peta yang sedang Anda simulasi.
- **Export Trace JSON**: klik **Export Trace JSON** untuk menyimpan log jejak eksekusi ke folder `output/`.

