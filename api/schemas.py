"""Bentuk data masuk dan keluar API (divalidasi otomatis oleh Pydantic) — [UAS-BARU]."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RegisterMasuk(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[a-z0-9_.]+$",
                          examples=["siti.nurhaliza"])
    password: str = Field(min_length=1, max_length=128, examples=["Rahasia123"])
    ulangi_password: str = Field(min_length=1, max_length=128, examples=["Rahasia123"])
    nama_lengkap: str | None = Field(default=None, max_length=100, examples=["Siti Nurhaliza"])


class LoginMasuk(BaseModel):
    username: str = Field(min_length=1, max_length=30, examples=["rina"])
    password: str = Field(min_length=1, max_length=128, examples=["Analis123"])


class LupaPasswordMasuk(BaseModel):
    username: str = Field(min_length=1, max_length=30, examples=["budi"])


class LupaPasswordKeluar(BaseModel):
    pesan: str
    berlaku_menit: int
    kode_demo: str | None = Field(None, description="Hanya di mode demo offline; produksi: None")


class ResetPasswordMasuk(BaseModel):
    username: str = Field(min_length=1, max_length=30, examples=["budi"])
    kode: str = Field(pattern=r"^\d{6}$", examples=["482913"])
    password: str = Field(min_length=1, max_length=128, examples=["Baru12345"])
    ulangi_password: str = Field(min_length=1, max_length=128, examples=["Baru12345"])


class UserKeluar(BaseModel):
    id: int
    username: str
    role: str
    nama_lengkap: str | None

    model_config = {"from_attributes": True}


class TokenKeluar(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserKeluar


class AuditKeluar(BaseModel):
    id: int
    waktu: datetime
    aktor_id: int | None
    aksi: str
    entitas: str | None
    entitas_id: str | None
    detail: str | None
    hash_sebelum: str | None = None   # [UAS-BARU] ditampilkan agar rantai hash terlihat
    hash: str | None = None

    model_config = {"from_attributes": True}


class VerifikasiAuditKeluar(BaseModel):
    utuh: bool
    jumlah_entri: int
    rusak_mulai_id: int | None


# ---------------------------------------------------------------------------
# Pengajuan e-KYC (nasabah)
# ---------------------------------------------------------------------------
class ProfilUji(BaseModel):
    kode: str
    label: str
    keterangan: str


class PengajuanMasuk(BaseModel):
    nik: str = Field(pattern=r"^\d{15,16}$", examples=["3171012304900001"])
    nama: str = Field(min_length=2, max_length=100, examples=["Budi Santoso"])
    tgl_lahir: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$", examples=["1990-04-23"])
    profil_wajah: str = Field(examples=["asli_terang"])
    persetujuan: bool = Field(description="Persetujuan pemrosesan data pribadi (UU PDP)")


class Tahap(BaseModel):
    """Satu titik di linimasa pengajuan yang dilihat nasabah (tanpa skor)."""
    judul: str
    keterangan: str
    waktu: datetime | None = None
    keadaan: str = Field(description="selesai | aktif | menunggu")


class PengajuanKeluar(BaseModel):
    id: str
    nik_masked: str
    nama: str
    status: str
    diputuskan_oleh: str
    pesan: str
    dibuat_pada: datetime
    langkah_berikutnya: str = ""
    linimasa: list[Tahap] = []


class IdentitasContoh(BaseModel):
    nik: str
    nama: str
    tgl_lahir: str
    catatan: str


# ---------------------------------------------------------------------------
# Tinjauan (analis)
# ---------------------------------------------------------------------------
class KasusRingkas(BaseModel):
    hasil_id: int
    pengajuan_id: str
    nik_masked: str
    nama: str
    alasan: str
    skor_wajah: float | None
    kemiripan_nama: float
    skor_liveness: float
    akun_per_perangkat: int
    prioritas: float
    diajukan_pada: datetime


class Lapisan(BaseModel):
    lapisan: str
    nilai: str
    ambang: str
    lolos: bool


class KasusDetail(KasusRingkas):
    lapisan: list[Lapisan]
    keputusan_sistem: str
    sudah_ditinjau: bool


class TinjauanMasuk(BaseModel):
    keputusan: str = Field(pattern=r"^(SETUJU|TOLAK)$", examples=["SETUJU"])
    catatan: str = Field(min_length=5, max_length=1000,
                         examples=["Wajah cocok setelah dicek manual dengan foto KTP."])


class TinjauanKeluar(BaseModel):
    id: int
    hasil_id: int
    keputusan_akhir: str
    catatan: str
    dibuat_pada: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Analitik dan konfigurasi
# ---------------------------------------------------------------------------
class AmbangMasuk(BaseModel):
    wajah: float = Field(0.85, ge=0.5, le=0.99)
    nama: float = Field(0.80, ge=0.0, le=1.0)
    liveness: float = Field(0.65, ge=0.0, le=1.0)
    perangkat: int = Field(5, ge=2, le=50)


class KonfigurasiMasuk(AmbangMasuk):
    nama_konfigurasi: str = Field(min_length=3, max_length=100,
                                  examples=["Ambang wajah 0,87 untuk tim kecil"])


class KonfigurasiKeluar(BaseModel):
    id: int
    nama: str
    mode: str
    ambang_setuju: float | None = None
    ambang_wajah: float
    ambang_nama: float
    ambang_liveness: float
    ambang_perangkat: int
    status: str
    dibuat_oleh: int | None
    disahkan_oleh: int | None
    dibuat_pada: datetime

    model_config = {"from_attributes": True}
