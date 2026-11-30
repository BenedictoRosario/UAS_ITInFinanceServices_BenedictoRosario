"""Model tabel database — [UAS-BARU].

Delapan tabel sesuai rancangan Tahap 3. Data sensitif (NIK, embedding wajah)
hanya disimpan dalam bentuk terenkripsi (kolom *_enc) dan indeks buta (nik_hash).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary,
                        String, Text, UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def sekarang() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10))          # nasabah | analis | admin
    nama_lengkap: Mapped[str | None] = mapped_column(String(100))
    gagal_login: Mapped[int] = mapped_column(Integer, default=0)
    terkunci_sampai: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)


class ResetPassword(Base):
    """[UAS-BARU] Kode sekali pakai untuk lupa password. Hanya hash kode yang disimpan."""
    __tablename__ = "reset_password"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kode_hash: Mapped[str] = mapped_column(String(64))
    kedaluwarsa: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    percobaan: Mapped[int] = mapped_column(Integer, default=0)
    dipakai: Mapped[bool] = mapped_column(Boolean, default=False)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)


class Penduduk(Base):
    """Tiruan basis data kependudukan (pengganti integrasi resmi Dukcapil)."""
    __tablename__ = "penduduk"

    nik_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    nik_enc: Mapped[bytes] = mapped_column(LargeBinary)
    nama: Mapped[str] = mapped_column(String(100))
    tgl_lahir: Mapped[str] = mapped_column(String(10))
    jenis_kelamin: Mapped[str] = mapped_column(String(1))
    wilayah: Mapped[str] = mapped_column(String(6))
    emb_ktp_enc: Mapped[bytes] = mapped_column(LargeBinary)
    tahun_terbit_ktp: Mapped[int | None] = mapped_column(Integer)  # [UAS-BARU] umur foto KTP


class Pengajuan(Base):
    __tablename__ = "pengajuan"

    id: Mapped[str] = mapped_column(String(12), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    nik_hash: Mapped[str] = mapped_column(String(64), index=True)  # relasi logis ke penduduk
    nik_enc: Mapped[bytes] = mapped_column(LargeBinary)
    nik_4akhir: Mapped[str] = mapped_column(String(4))
    nama_isian: Mapped[str] = mapped_column(String(100))
    tgl_lahir_isian: Mapped[str] = mapped_column(String(10))
    id_perangkat: Mapped[str] = mapped_column(String(20), index=True)
    skor_liveness: Mapped[float] = mapped_column(Float)
    indikasi_replay: Mapped[int] = mapped_column(Integer)
    emb_selfie_enc: Mapped[bytes] = mapped_column(LargeBinary)
    sumber: Mapped[str] = mapped_column(String(10))        # dataset | aplikasi
    label: Mapped[str | None] = mapped_column(String(10))  # HANYA untuk evaluasi
    pola: Mapped[str | None] = mapped_column(String(20))   # HANYA untuk evaluasi
    split: Mapped[str | None] = mapped_column(String(5))   # train | test
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)

    hasil: Mapped[list["HasilVerifikasi"]] = relationship(back_populates="pengajuan")


class Konfigurasi(Base):
    """Kebijakan keputusan berversi (maker-checker)."""
    __tablename__ = "konfigurasi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nama: Mapped[str] = mapped_column(String(100))
    mode: Mapped[str] = mapped_column(String(15))          # aturan | skor_risiko
    ambang_wajah: Mapped[float] = mapped_column(Float)
    ambang_nama: Mapped[float] = mapped_column(Float)
    ambang_liveness: Mapped[float] = mapped_column(Float)
    ambang_perangkat: Mapped[int] = mapped_column(Integer)
    ambang_setuju: Mapped[float | None] = mapped_column(Float)
    ambang_tolak: Mapped[float | None] = mapped_column(Float)
    bobot_model: Mapped[str | None] = mapped_column(Text)  # JSON koefisien
    status: Mapped[str] = mapped_column(String(10), default="usulan")  # usulan | aktif | arsip
    dibuat_oleh: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    disahkan_oleh: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)


class HasilVerifikasi(Base):
    __tablename__ = "hasil_verifikasi"
    __table_args__ = (UniqueConstraint("pengajuan_id", "konfigurasi_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pengajuan_id: Mapped[str] = mapped_column(ForeignKey("pengajuan.id"), index=True)
    konfigurasi_id: Mapped[int] = mapped_column(ForeignKey("konfigurasi.id"), index=True)
    nik_struktur_ok: Mapped[bool] = mapped_column(Boolean)
    nik_ada: Mapped[bool] = mapped_column(Boolean)
    kemiripan_nama: Mapped[float] = mapped_column(Float)
    skor_wajah: Mapped[float | None] = mapped_column(Float)
    liveness_lolos: Mapped[bool] = mapped_column(Boolean)
    akun_per_perangkat: Mapped[int] = mapped_column(Integer)
    perangkat_mencurigakan: Mapped[bool] = mapped_column(Boolean)
    skor_risiko: Mapped[float | None] = mapped_column(Float)
    keputusan: Mapped[str] = mapped_column(String(10))     # SETUJU | TINJAU | TOLAK
    alasan: Mapped[str] = mapped_column(String(200))
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)

    pengajuan: Mapped[Pengajuan] = relationship(back_populates="hasil")
    tinjauan: Mapped["Tinjauan | None"] = relationship(back_populates="hasil")


class Tinjauan(Base):
    __tablename__ = "tinjauan"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hasil_id: Mapped[int] = mapped_column(ForeignKey("hasil_verifikasi.id"), unique=True)
    analis_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    keputusan_akhir: Mapped[str] = mapped_column(String(10))  # SETUJU | TOLAK
    catatan: Mapped[str] = mapped_column(Text)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)

    hasil: Mapped[HasilVerifikasi] = relationship(back_populates="tinjauan")


class Evaluasi(Base):
    __tablename__ = "evaluasi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    konfigurasi_id: Mapped[int] = mapped_column(ForeignKey("konfigurasi.id"))
    split: Mapped[str] = mapped_column(String(5))          # semua | test
    metrik: Mapped[str] = mapped_column(Text)              # JSON
    total_biaya: Mapped[int] = mapped_column(Integer)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)


class AuditLog(Base):
    """Log append-only dengan rantai hash: setiap baris mengunci baris sebelumnya."""
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    waktu: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=sekarang)
    aktor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    aksi: Mapped[str] = mapped_column(String(30), index=True)
    entitas: Mapped[str | None] = mapped_column(String(30))
    entitas_id: Mapped[str | None] = mapped_column(String(30))
    detail: Mapped[str | None] = mapped_column(Text)       # JSON, tanpa NIK utuh
    hash_sebelum: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))
