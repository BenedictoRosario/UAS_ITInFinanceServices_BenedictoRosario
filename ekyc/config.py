"""Konfigurasi pusat Portal e-KYC.

[UAS-BARU] Seluruh angka yang memengaruhi hasil (seed, ambang, biaya) dikumpulkan
di satu tempat agar hasil bisa diproduksi ulang dan mudah dirujuk di laporan.

Jalankan `python -m ekyc.config` untuk memeriksa konfigurasi.
"""
from __future__ import annotations

import base64
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Lokasi berkas
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent  # folder ekyc-onboarding/
DATA_DIR = BASE_DIR / "data"        # dataset sintetis + database (tidak di-commit)
OUTPUT_DIR = BASE_DIR / "output"    # hasil ekspor, misalnya CSV audit
ENV_PATH = BASE_DIR / ".env"        # kunci rahasia lokal (dibuat otomatis)

# ---------------------------------------------------------------------------
# Reproduksibilitas
# ---------------------------------------------------------------------------
SEED = 42            # [PRAKTIKUM] seed tetap, sama dengan petunjuk praktikum e-KYC
TEST_SIZE = 0.30     # [UAS-BARU] porsi data uji untuk perbandingan model (Bagian 3)

# ---------------------------------------------------------------------------
# Ambang keputusan default — [PRAKTIKUM] sama dengan Modul 4 dan 5
# ---------------------------------------------------------------------------
AMBANG_WAJAH = 0.85          # di bawah ini -> TINJAU
MARGIN_TOLAK_WAJAH = 0.15    # di bawah (AMBANG_WAJAH - margin) -> TOLAK
AMBANG_NAMA = 0.80           # kemiripan nama minimum
AMBANG_LIVENESS = 0.65       # skor liveness minimum
AMBANG_PERANGKAT = 5         # akun per perangkat >= nilai ini -> mencurigakan

# ---------------------------------------------------------------------------
# Biaya per kasus (Rupiah)
# ---------------------------------------------------------------------------
BIAYA_PENIPU_LOLOS = 50_000_000   # [PRAKTIKUM] Pertanyaan refleksi 3
BIAYA_SAH_DITOLAK = 500_000       # [PRAKTIKUM] Pertanyaan refleksi 3 (biaya akuisisi)
BIAYA_TINJAUAN = 30_000           # [UAS-BARU] ASUMSI: +-15 menit waktu analis
JUMLAH_ANALIS = 2                 # [UAS-BARU] persona: tim tinjauan dua orang

# Kapasitas tim tinjauan — [UAS-BARU] ASUMSI, dinyatakan di laporan:
# 1.200 pengajuan dataset dianggap volume satu minggu kerja.
MENIT_PER_TINJAUAN = 15
JAM_EFEKTIF_ANALIS_PER_MINGGU = 30          # 6 jam efektif x 5 hari
KAPASITAS_TINJAUAN = JUMLAH_ANALIS * JAM_EFEKTIF_ANALIS_PER_MINGGU * 60 // MENIT_PER_TINJAUAN  # 240

# ---------------------------------------------------------------------------
# Keamanan — [UAS-BARU]
# ---------------------------------------------------------------------------
LOGIN_MAKS_GAGAL = 5          # gagal login berturut-turut sebelum akun dikunci
LOGIN_KUNCI_MENIT = 15        # lama penguncian akun
RESET_KODE_MENIT = 10         # [UAS-BARU] masa berlaku kode reset password
RESET_MAKS_PERCOBAAN = 5      # [UAS-BARU] salah kode sebanyak ini -> kode hangus
# [UAS-BARU] Aplikasi offline tidak bisa mengirim SMS/email, jadi kode reset ditampilkan di
# layar. Di produksi nilai ini False dan kode dikirim lewat kanal terdaftar nasabah.
TAMPILKAN_KODE_DEMO = True
JWT_ALGORITMA = "HS256"
JWT_BERLAKU_MENIT = 60        # masa berlaku token login
PASSWORD_MIN_PANJANG = 8

# ---------------------------------------------------------------------------
# Jaringan lokal
# ---------------------------------------------------------------------------
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))
UI_PORT = int(os.getenv("UI_PORT", "8501"))
API_URL = os.getenv("API_URL", f"http://{API_HOST}:{API_PORT}/api")


# ---------------------------------------------------------------------------
# Kunci rahasia: dibaca dari .env, dibuat otomatis bila belum ada
# ---------------------------------------------------------------------------
KUNCI_WAJIB = ("SECRET_KEY", "FERNET_KEY", "HMAC_KEY")


def _baca_env(path: Path) -> dict[str, str]:
    """Membaca file .env sederhana (KUNCI=nilai), mengabaikan komentar."""
    isi: dict[str, str] = {}
    if not path.exists():
        return isi
    for baris in path.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        isi[kunci.strip()] = nilai.strip()
    return isi


def _kunci_baru(nama: str) -> str:
    """Membuat kunci acak yang aman secara kriptografis."""
    if nama == "FERNET_KEY":
        # Fernet menerima 32 byte acak dalam base64 url-safe
        return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    return secrets.token_hex(32)


def pastikan_kunci(path: Path = ENV_PATH) -> dict[str, str]:
    """Memastikan semua kunci wajib ada di .env.

    Kunci yang sudah ada TIDAK pernah ditimpa, karena data yang sudah
    terenkripsi hanya bisa dibuka dengan kunci yang sama.
    """
    isi = _baca_env(path)
    kurang = [k for k in KUNCI_WAJIB if not isi.get(k)]
    if kurang:
        lama = path.read_text(encoding="utf-8") if path.exists() else ""
        if not lama:
            awalan = "# Dibuat otomatis. Jangan di-commit, jangan dibagikan.\n"
        elif not lama.endswith("\n"):
            awalan = "\n"
        else:
            awalan = ""
        baris_baru = "\n".join(f"{k}={_kunci_baru(k)}" for k in kurang)
        path.write_text(lama + awalan + baris_baru + "\n", encoding="utf-8")
        isi = _baca_env(path)
    return isi


@dataclass(frozen=True)
class Pengaturan:
    secret_key: str
    fernet_key: str
    hmac_key: str
    database_url: str


def muat_pengaturan(env_path: Path = ENV_PATH) -> Pengaturan:
    """Mengembalikan pengaturan lengkap. Variabel lingkungan menang atas .env."""
    isi = pastikan_kunci(env_path)
    DATA_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)
    default_db = f"sqlite:///{(DATA_DIR / 'ekyc.db').as_posix()}"
    return Pengaturan(
        secret_key=os.getenv("SECRET_KEY", isi["SECRET_KEY"]),
        fernet_key=os.getenv("FERNET_KEY", isi["FERNET_KEY"]),
        hmac_key=os.getenv("HMAC_KEY", isi["HMAC_KEY"]),
        database_url=os.getenv("DATABASE_URL", isi.get("DATABASE_URL", default_db)),
    )


if __name__ == "__main__":
    p = muat_pengaturan()
    print("Konfigurasi Portal e-KYC")
    print(f"  Folder proyek   : {BASE_DIR}")
    print(f"  Database        : {p.database_url}")
    print(f"  Seed            : {SEED}")
    print(f"  Ambang wajah    : {AMBANG_WAJAH}")
    print(f"  Biaya penipu    : Rp{BIAYA_PENIPU_LOLOS:,}".replace(",", "."))
    print(f"  API             : {API_URL}")
    print(f"  Kunci rahasia   : {', '.join(KUNCI_WAJIB)} tersedia di .env")
    print("OK")
