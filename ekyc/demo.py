"""Profil uji wajah untuk demo pengajuan nasabah — [UAS-BARU].

Aplikasi tidak memakai kamera atau model pengenalan wajah (di luar lingkup).
Sebagai gantinya, nasabah memilih satu profil uji yang menentukan embedding
selfie sintetis dan sinyal liveness. Dengan begitu setiap jalur keputusan
(setuju, tinjau, tolak) bisa didemonstrasikan secara jujur dan berulang.
"""
from __future__ import annotations

import hashlib

import numpy as np

DIM = 32

# kode: (label, keterangan, sigma derau wajah | None = wajah orang lain,
#        skor liveness, indikasi replay, perangkat bersama sindikat?)
PROFIL = {
    "asli_terang": ("Wajah sendiri, cahaya terang",
                    "Kondisi ideal: selfie pemilik NIK dengan kamera baik.", 0.05, 0.93, 0, False),
    "asli_redup": ("Wajah sendiri, cahaya redup",
                   "Pemilik NIK, tetapi foto kurang jelas sehingga skor wajah turun.", 0.115, 0.80, 0, False),
    "foto_layar": ("Simulasi serangan: foto di layar",
                   "Penyerang menunjukkan foto pemilik NIK ke kamera.", 0.05, 0.38, 1, False),
    "wajah_lain": ("Simulasi serangan: wajah orang lain",
                   "Penyerang memakai NIK dan nama orang lain dengan wajahnya sendiri.", None, 0.90, 0, False),
    "perangkat_sindikat": ("Simulasi serangan: perangkat sindikat",
                           "Wajah cocok, tetapi diajukan dari perangkat yang dipakai banyak akun.",
                           0.05, 0.90, 0, True),
}

PERANGKAT_SINDIKAT = "S003"


def _rng(kunci: str) -> np.random.Generator:
    """Generator acak deterministik per (NIK, profil) agar demo bisa diulang."""
    return np.random.default_rng(int(hashlib.sha256(kunci.encode()).hexdigest()[:16], 16))


def buat_selfie(profil: str, nik: str, emb_ktp: np.ndarray | None) -> np.ndarray:
    label, _, sigma, *_ = PROFIL[profil]
    rng = _rng(f"{nik}|{profil}")
    if sigma is None or emb_ktp is None:
        v = rng.normal(0, 1, DIM)
    else:
        v = emb_ktp + rng.normal(0, sigma, DIM)
    return (v / np.linalg.norm(v)).astype(np.float32)


def daftar_profil() -> list[dict]:
    return [{"kode": k, "label": v[0], "keterangan": v[1]} for k, v in PROFIL.items()]
