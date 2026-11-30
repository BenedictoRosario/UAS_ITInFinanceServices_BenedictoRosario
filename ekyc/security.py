"""Keamanan dan perlindungan data pribadi — [UAS-BARU].

NIK dan embedding wajah tergolong data pribadi; biometrik termasuk data
pribadi yang bersifat spesifik menurut UU No. 27 Tahun 2022 (UU PDP).

Kontrol di modul ini:
1. Enkripsi saat disimpan (Fernet: AES-128-CBC + HMAC-SHA256).
2. Indeks buta (HMAC-SHA256) agar NIK bisa dicari tanpa membuka enkripsi.
3. Masking agar NIK tidak pernah tampil utuh di layar.
4. Hash password bcrypt dan aturan kekuatan password.
5. Token login JWT bertanda tangan dengan masa berlaku.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import bcrypt
import jwt
import numpy as np
from cryptography.fernet import Fernet

from ekyc import config
from ekyc.config import muat_pengaturan


# ---------------------------------------------------------------------------
# 1-3. Data pribadi
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    return Fernet(muat_pengaturan().fernet_key.encode())


@lru_cache(maxsize=1)
def _kunci_hmac() -> bytes:
    return muat_pengaturan().hmac_key.encode()


def hash_nik(nik: str) -> str:
    """Indeks buta: nilai tetap untuk NIK yang sama, tetapi tidak bisa dibalik."""
    return hmac.new(_kunci_hmac(), nik.encode(), hashlib.sha256).hexdigest()


def enkripsi_teks(teks: str) -> bytes:
    return _fernet().encrypt(teks.encode())


def dekripsi_teks(token: bytes) -> str:
    return _fernet().decrypt(token).decode()


def enkripsi_vektor(v: np.ndarray) -> bytes:
    """Mengenkripsi embedding wajah (float32)."""
    return _fernet().encrypt(np.asarray(v, dtype=np.float32).tobytes())


def dekripsi_vektor(token: bytes) -> np.ndarray:
    return np.frombuffer(_fernet().decrypt(token), dtype=np.float32)


def mask_nik(nik_atau_4akhir: str) -> str:
    """'3171012304900001' atau '0001' -> '•••• •••• •••• 0001'."""
    akhir = nik_atau_4akhir[-4:] if nik_atau_4akhir else "????"
    return f"•••• •••• •••• {akhir}"


# ---------------------------------------------------------------------------
# 4. Password
# ---------------------------------------------------------------------------
# Hash tiruan untuk menyamakan waktu respons saat username tidak ada,
# agar penyerang tidak bisa menebak username terdaftar dari lamanya respons.
_HASH_TIRUAN = bcrypt.hashpw(b"tidak-dipakai", bcrypt.gensalt()).decode()


def hash_kode(kode: str) -> str:
    """[UAS-BARU] HMAC kode reset: kode bocor dari database tidak bisa dipakai tanpa kunci."""
    return hmac.new(_kunci_hmac(), ("reset:" + kode).encode(), hashlib.sha256).hexdigest()


def hash_password(password: str) -> str:
    """bcrypt: lambat secara sengaja dan memakai salt acak per password."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def cek_password(password: str, hash_tersimpan: str | None) -> bool:
    cocok = bcrypt.checkpw(password.encode(), (hash_tersimpan or _HASH_TIRUAN).encode())
    return cocok and hash_tersimpan is not None


def masalah_password(password: str) -> list[str]:
    """Daftar syarat password yang belum terpenuhi (kosong = valid)."""
    masalah = []
    if len(password) < config.PASSWORD_MIN_PANJANG:
        masalah.append(f"minimal {config.PASSWORD_MIN_PANJANG} karakter")
    if not re.search(r"[A-Za-z]", password):
        masalah.append("mengandung huruf")
    if not re.search(r"\d", password):
        masalah.append("mengandung angka")
    return masalah


# ---------------------------------------------------------------------------
# 5. Token login
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _kunci_jwt() -> str:
    return muat_pengaturan().secret_key


def buat_token(user_id: int, role: str) -> str:
    kedaluwarsa = datetime.now(timezone.utc) + timedelta(minutes=config.JWT_BERLAKU_MENIT)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": kedaluwarsa},
                      _kunci_jwt(), algorithm=config.JWT_ALGORITMA)


def baca_token(token: str) -> dict | None:
    """Mengembalikan isi token, atau None bila tidak sah atau kedaluwarsa."""
    try:
        return jwt.decode(token, _kunci_jwt(), algorithms=[config.JWT_ALGORITMA])
    except jwt.PyJWTError:
        return None
