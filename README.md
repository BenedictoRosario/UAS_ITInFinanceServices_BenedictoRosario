# Portal e-KYC Onboarding

UAS IT in Financial Service (DBT-3204). Aplikasi verifikasi identitas nasabah digital
untuk bank kecil: keputusan berlapis **SETUJU / TINJAU / TOLAK**, antrean tinjauan
analis, simulator ambang, **skor risiko dengan umur foto KTP**, dan jejak audit
anti-ubah.

> Seluruh data **sintetis** (seed 42). Tidak memerlukan API key dan berjalan **offline**.

**Persona:** Rina Pratiwi, analis kepatuhan di BPR digital (fiktif) dengan tim tinjauan
dua orang. Masalahnya: dengan aturan e-KYC praktikum, 4,5% penipuan lolos otomatis
(±Rp450 juta per 1.200 pengajuan) sementara tim kecil tidak bisa meninjau lebih banyak kasus.

---

## 1. Menjalankan (satu perintah)

Kebutuhan: **Python 3.10–3.13**. Diuji di Windows (Python 3.13) dan Linux.

```bash
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# macOS/Linux:          source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

`run.py` menyiapkan data dan database (±20 detik saat pertama), menyalakan API
(port 8000) dan UI (port 8501), lalu membuka **http://127.0.0.1:8501** di browser.
Tekan **Ctrl+C** untuk berhenti.

### Akun demo

| Username | Password | Peran |
|---|---|---|
| `rina` | `Analis123` | analis (persona) |
| `andi` | `Analis456` | analis |
| `admin` | `Admin1234` | admin / kepala kepatuhan |
| `budi` | `Nasabah123` | nasabah |

Password hanya untuk demo lokal. Akun terkunci 15 menit setelah 5 kali gagal login.
Halaman masuk punya tombol **Analis / Admin / Nasabah** untuk mengisi akun demo, dan tautan
**Lupa password?**. Karena aplikasi offline (tanpa SMS/email), kode reset tampil di layar.

### Alur demo (±5 menit)

1. **Nasabah** `budi` → *Ajukan e-KYC* → **Isi identitas contoh (demo)** → pilih skenario
   (wajah asli, foto di layar, wajah orang lain, perangkat sindikat) → centang persetujuan
   UU PDP → Kirim.
2. **Analis** `rina` → *Dashboard* (KPI dan biaya) → *Antrean tinjauan* (detail lapisan,
   catatan wajib, setujui/tolak) → *Simulator ambang* (trade-off FAR/FRR, peringatan
   kapasitas, simpan usulan) → *Perbandingan model* (sebelum vs sesudah).
3. **Admin** `admin` → *Konfigurasi & pengesahan* → sahkan usulan skor risiko →
   *Jejak audit* (kartu "rantai audit utuh", hash tiap entri).
4. **Akun (semua peran)** → *Notifikasi* (status pengajuan, kasus berisiko tinggi, usulan,
   percobaan masuk gagal) · *Profil* · *Keamanan* (ganti password, riwayat login) ·
   *Pengaturan* (unduh salinan data pribadi). Di halaman masuk ada **Lupa password?**.

### Halaman

| Peran | Halaman |
|---|---|
| Semua | Splash, Masuk, Daftar, Lupa password, Notifikasi, Profil, Keamanan, Pengaturan |
| Nasabah | Beranda, Verifikasi e-KYC (3 langkah), Riwayat & detail pengajuan (linimasa) |
| Analis | Dashboard, Antrean & detail kasus, Simulator ambang, Perbandingan model, Jejak audit |
| Admin | semua halaman analis + Konfigurasi & pengesahan |

Tampilan memakai design system **Verika** (token warna, tipografi Inter, komponen, ikon);
palet grafik divalidasi untuk buta warna. Pratinjau design system:
https://claude.ai/artifact/6HN7Y3h6uvh9q45CofjZ86

### Perintah lain

```bash
python -m pytest -q              # 74 uji otomatis
python scripts/reproduksi.py     # cetak ulang semua angka laporan -> output/angka_laporan.json
python -m ekyc.db.seed --ulang   # hapus dan bangun ulang database dari nol
python -m api.main               # API saja; dokumentasi di http://127.0.0.1:8000/docs
```

Halaman `/docs` memuat tampilannya dari internet; API dan UI sendiri sepenuhnya offline.

### Bila ada kendala

| Gejala | Solusi |
|---|---|
| PowerShell menolak `Activate.ps1` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `Port 8000/8501 sudah dipakai` | Tutup terminal lain yang masih menjalankan aplikasi |
| Windows Firewall bertanya | Izinkan; aplikasi hanya mendengar di 127.0.0.1 |
| Angka berbeda dari laporan | `python -m ekyc.db.seed --ulang` lalu `python scripts/reproduksi.py` |

---

## 2. Angka utama (dapat diproduksi ulang)

Dari `python scripts/reproduksi.py`. Biaya: penipu lolos Rp50 jt, nasabah sah ditolak
Rp500 rb (praktikum, Refleksi 3), tinjauan manual Rp30 rb (**asumsi**).

**Baseline aturan praktikum (1.200 pengajuan):** penipu lolos 9/200 (4,5%), nasabah sah
disetujui 926/1.000, beban tinjauan 116, total biaya **Rp459.980.000**.

**Pengembangan lanjutan, data uji 360 pengajuan (tidak pernah dipakai melatih):**

| Kebijakan | Penipu lolos | Sah disetujui | Beban | Biaya |
|---|---|---|---|---|
| A. Aturan praktikum (wajah 0,85) | 4/60 | 276 | 42 | Rp201,8 jt |
| B. Aturan praktikum, ambang disetel ke kapasitas (0,89) | 3/60 | 244 | 73 | Rp153,2 jt |
| **C. Skor risiko + umur foto KTP** | **2/60** | **248** | **72** | **Rp102,7 jt** |

Antrean diurutkan skor risiko: **17 dari 19** penipu berada di 20 kasus teratas
(urut waktu masuk: 3).

**Uji ketahanan (20 pembagian data acak):** dibanding praktikum, rata-rata biaya turun
Rp123 jt → Rp67 jt; prioritas antrean unggul di **20/20** pembagian (15,8 vs 5,7 penipu di
20 teratas). Dibanding praktikum yang ambangnya disetel ulang (B), skor risiko **setara**
dalam menangkap penipu; sebagian besar penghematan berasal dari menyetel ambang sesuai
kapasitas tim. Rincian di halaman *Perbandingan model*.

---

## 3. Arsitektur dan struktur kode

```
Browser ─▶ Streamlit UI (8501) ─▶ FastAPI (8000, JWT + RBAC) ─▶ paket ekyc/ ─▶ SQLite
                                                                        ▲
                                                         data sintetis (seed 42)
```

UI tidak pernah membuka database secara langsung: otentikasi, RBAC, dan audit hanya
diterapkan di satu tempat (API).

```
ekyc/          inti: config, nik, pipeline, metrics, risk, security, audit, layanan, demo
  data/        generator data sintetis
  db/          model tabel, sesi, seed + migrasi
api/           FastAPI: auth, akun, pengajuan, tinjauan, analitik, konfigurasi, audit
ui/            Streamlit: app.py (navigasi per peran), komponen (design system Verika), halaman/
  static/      font Inter (OFL), disajikan lokal agar tetap offline
  aset/        logo Verika, ikon Lucide (ISC)
scripts/       reproduksi.py
tests/         74 uji otomatis
run.py         peluncur satu perintah
```

### Penanda kode

- `# [PRAKTIKUM]` — berasal dari petunjuk praktikum Pipeline e-KYC (Modul 1–5)
- `# [UAS-BARU]` — ditambahkan untuk UAS

Generator praktikum asli tidak tersedia, sehingga `ekyc/data/generator.py` ditulis ulang
dari deskripsi petunjuk. Komposisi pola sama persis (1.000 sah; 60 wajah berbeda, 50 NIK
karangan, 50 presentasi, 40 perangkat bersama); angka hasil mendekati petunjuk (penipu lolos
4,5% vs 5,0%; FAR/FRR di ambang 0,85: 16,7%/4,9% vs 16,7%/5,4%).

---

## 4. Pengembangan lanjutan (`ekyc/risk.py`)

1. **Sinyal baru: umur foto KTP.** Skor wajah dinilai relatif terhadap yang wajar untuk umur
   fotonya (0,95 − 0,012 × umur), bukan satu ambang untuk semua orang.
2. **Skor risiko gabungan** (regresi logistik) dilatih hanya pada data train (70%, seed 42).
   Bobot disimpan sebagai JSON yang dapat diaudit (bukan pickle).
3. **Ambang berbasis kapasitas**: ambang tinjau dipilih agar beban tinjauan tidak melebihi
   kapasitas 2 analis (240 kasus per 1.200 pengajuan).
4. **Antrean berbasis risiko**: kasus paling berisiko diperiksa lebih dulu.

Aturan keras praktikum tetap berlaku lebih dulu (NIK tidak valid/terdaftar, gagal liveness,
wajah jelas berbeda → TOLAK). Model **tidak pernah menolak otomatis**. Kemiripan nama sengaja
tidak dimasukkan ke model (pada data sintetis hanya nasabah sah yang salah ketik, sehingga
model akan belajar pola yang keliru); nama tetap diperiksa aturan praktikum.

---

## 5. Keamanan dan kepatuhan

| Kontrol | Implementasi | Diuji di |
|---|---|---|
| Enkripsi data pribadi saat disimpan | NIK dan embedding wajah dienkripsi Fernet (AES-128 + HMAC) | `test_security`, `test_db` |
| Pencarian tanpa membuka enkripsi | Indeks buta HMAC-SHA256 untuk NIK | `test_security` |
| Masking | NIK hanya tampil `•••• •••• •••• 1234` | `test_api_fitur` |
| Persetujuan pemrosesan data | Pengajuan ditolak tanpa centang persetujuan | `test_api_fitur` |
| Minimisasi data | NIK tidak diminta saat daftar akun; nasabah tidak melihat skor | `test_api_fitur` |
| Password | bcrypt + aturan kekuatan; pesan login generik | `test_api_auth` |
| Penguncian akun | 15 menit setelah 5 kali gagal | `test_api_auth` |
| Lupa password | Kode 6 digit acak (`secrets`), disimpan sebagai HMAC, berlaku 10 menit, sekali pakai, hangus setelah 5 kali salah; respons sama untuk akun ada/tidak. Mode demo offline menampilkan kode di layar (`TAMPILKAN_KODE_DEMO`) | `test_api_auth` |
| Ganti password | Wajib password lama, aturan kekuatan sama, harus berbeda; gagal/berhasil tercatat dan muncul di notifikasi pemilik akun | `test_api_akun` |
| Hak akses subjek data (UU PDP Pasal 7) | Unduh salinan data pribadi (JSON) dengan NIK tetap termasking; unduhan tercatat | `test_api_akun` |
| Kontrol akses berbasis peran | JWT + RBAC; nasabah → 403 di antrean/audit | `test_api_auth`, `test_api_fitur` |
| Maker-checker | Analis mengusulkan, admin mengesahkan, tidak boleh mengesahkan usulan sendiri | `test_api_fitur` |
| Jejak audit anti-ubah | Rantai hash SHA-256; perubahan langsung di database terdeteksi | `test_api_auth` |
| Kunci rahasia | Dibuat otomatis di `.env` (tidak di-commit), tidak ada kunci di kode | `test_config` |

### Regulasi rujukan

- **UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi** — dasar persetujuan,
  minimisasi, keamanan, dan perlakuan data biometrik sebagai data pribadi spesifik.
  https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022
- **POJK No. 8 Tahun 2023** tentang Penerapan Program APU, PPT, dan PPPSPM di Sektor Jasa
  Keuangan — mengatur verifikasi nasabah tatap muka dan tidak tatap muka melalui sarana
  elektronik (termasuk penyedia e-KYC pihak ketiga).
  https://ojk.go.id/id/regulasi/Pages/POJK-APU-PPT-dan-PPPSPM-di-SJK.aspx
- **POJK No. 11/POJK.03/2022** tentang Penyelenggaraan Teknologi Informasi oleh Bank Umum —
  dipakai sebagai **acuan praktik** pengamanan TI (berlaku untuk bank umum; BPR diatur
  ketentuan tersendiri).
  https://ojk.go.id/id/regulasi/Pages/Penyelenggaraan-Teknologi-Informasi-oleh-Bank-Umum.aspx

---

## 6. Asumsi dan keterbatasan

- Data sintetis; wajah berupa embedding 32 dimensi, bukan foto. Tidak ada kamera maupun
  model pengenalan wajah sungguhan; nasabah memilih **profil uji** wajah.
- Basis data kependudukan berupa tiruan, bukan integrasi Dukcapil.
- Liveness disederhanakan; deepfake dan injeksi kamera tidak dimodelkan.
- 1.200 pengajuan dianggap volume satu minggu; kapasitas 2 analis × 30 jam efektif / 15 menit
  = 240 tinjauan per minggu. Biaya tinjauan Rp30.000 per kasus adalah asumsi.
- Data uji kecil (±60 penipuan): selisih satu kasus ≈ Rp50 jt. Karena itu laporan memakai uji
  ketahanan 20 pembagian, bukan satu angka saja.
- Hubungan umur foto KTP dengan skor wajah dimodelkan secara sintetis; pada data nyata perlu
  divalidasi.
