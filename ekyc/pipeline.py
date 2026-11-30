"""Pipeline keputusan e-KYC berlapis.

[PRAKTIKUM] Modul 1-5: struktur NIK, pencocokan basis data, kemiripan nama,
face matching (cosine similarity), liveness, sinyal perangkat, lalu aturan
keputusan berurutan SETUJU / TINJAU / TOLAK.

[UAS-BARU] Ambang dibungkus dalam objek `Ambang` agar bisa disimulasikan dan
disimpan sebagai konfigurasi; alasan keputusan dibuat spesifik (menyebut skor
dan ambang) agar analis tahu mengapa kasus masuk tinjauan.

Semua fungsi di sini murni (tanpa database), sehingga mudah diuji.
Kolom label dan pola TIDAK PERNAH dibaca oleh fungsi keputusan.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from ekyc import config
from ekyc.nik import struktur_nik_valid

SETUJU, TINJAU, TOLAK = "SETUJU", "TINJAU", "TOLAK"
TAHUN_ACUAN = 2026          # [UAS-BARU] tahun acuan umur foto KTP
UMUR_FOTO_DEFAULT = 5.0     # [UAS-BARU] bila tahun terbit KTP tidak diketahui


@dataclass(frozen=True)
class Ambang:
    wajah: float = config.AMBANG_WAJAH
    nama: float = config.AMBANG_NAMA
    liveness: float = config.AMBANG_LIVENESS
    perangkat: int = config.AMBANG_PERANGKAT
    margin_tolak_wajah: float = config.MARGIN_TOLAK_WAJAH

    def ke_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# Modul 2 — kemiripan nama dengan jarak edit (Levenshtein)
# ---------------------------------------------------------------------------
def jarak_edit(a: str, b: str) -> int:
    """Jumlah minimum sisip/hapus/ganti huruf untuk mengubah a menjadi b."""
    if len(a) < len(b):
        a, b = b, a
    sebelumnya = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        kini = [i]
        for j, cb in enumerate(b, 1):
            kini.append(min(sebelumnya[j] + 1, kini[j - 1] + 1,
                            sebelumnya[j - 1] + (ca != cb)))
        sebelumnya = kini
    return sebelumnya[-1]


def kemiripan_nama(a: str | None, b: str | None) -> float:
    """1,0 = identik; 0,0 = sama sekali berbeda. Tidak peka huruf besar/kecil."""
    if not a or not b:
        return 0.0
    a, b = " ".join(a.lower().split()), " ".join(b.lower().split())
    return 1.0 - jarak_edit(a, b) / max(len(a), len(b))


# ---------------------------------------------------------------------------
# Modul 3 — face matching
# ---------------------------------------------------------------------------
def cosine(u: np.ndarray, v: np.ndarray) -> float:
    return float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v)))


# ---------------------------------------------------------------------------
# Menghitung semua sinyal untuk setiap pengajuan
# ---------------------------------------------------------------------------
def hitung_sinyal(pengajuan: pd.DataFrame, penduduk: dict[str, dict]) -> pd.DataFrame:
    """Menambahkan kolom sinyal ke tabel pengajuan.

    pengajuan: kolom nik, nama_isian, id_perangkat, skor_liveness,
               indikasi_replay, emb_selfie (np.ndarray)
    penduduk : {nik: {"nama": ..., "emb_ktp": np.ndarray, "tahun_terbit": int (opsional)}}
    """
    df = pengajuan.copy()
    df["nik_struktur_ok"] = df["nik"].map(struktur_nik_valid)          # Modul 1.1
    df["nik_ada"] = df["nik"].map(lambda n: n in penduduk)             # Modul 1.2
    df["kemiripan_nama"] = [                                           # Modul 2
        kemiripan_nama(penduduk[n]["nama"], nama) if n in penduduk else 0.0
        for n, nama in zip(df["nik"], df["nama_isian"])
    ]
    df["skor_wajah"] = [                                               # Modul 3
        cosine(penduduk[n]["emb_ktp"], e) if n in penduduk else np.nan
        for n, e in zip(df["nik"], df["emb_selfie"])
    ]
    # [UAS-BARU] umur foto KTP (tahun) dari data kependudukan, bila tersedia
    df["umur_foto"] = [
        float(TAHUN_ACUAN - penduduk[n]["tahun_terbit"])
        if n in penduduk and penduduk[n].get("tahun_terbit") is not None else UMUR_FOTO_DEFAULT
        for n in df["nik"]
    ]
    # Modul 4.2: berapa identitas (NIK) berbeda diajukan dari perangkat yang sama.
    # [UAS-BARU] dihitung per NIK unik, bukan per pengajuan: satu orang yang mengajukan
    # ulang dari ponselnya sendiri bukan sindikat. Pada dataset hasilnya identik.
    df["akun_per_perangkat"] = df.groupby("id_perangkat")["nik"].transform("nunique").astype(int)
    return df


# ---------------------------------------------------------------------------
# Modul 5 — aturan keputusan berlapis
# ---------------------------------------------------------------------------
def _fmt(x: float) -> str:
    return f"{x:.3f}".replace(".", ",")


def putuskan(r: dict | pd.Series, a: Ambang) -> tuple[str, str]:
    """Aturan dievaluasi dari bukti terkuat ke terlemah. Mengembalikan (keputusan, alasan)."""
    if not r["nik_struktur_ok"]:
        return TOLAK, "NIK tidak valid secara struktur"
    if not r["nik_ada"]:
        return TOLAK, "NIK tidak terdaftar di basis data kependudukan"
    if r["indikasi_replay"] or r["skor_liveness"] < a.liveness:
        return TOLAK, f"gagal liveness ({_fmt(r['skor_liveness'])} < {_fmt(a.liveness)}) atau indikasi replay"
    if r["skor_wajah"] < a.wajah - a.margin_tolak_wajah:
        return TOLAK, f"wajah tidak cocok dengan foto KTP ({_fmt(r['skor_wajah'])})"

    ragu = []
    if r["skor_wajah"] < a.wajah:
        ragu.append(f"wajah {_fmt(r['skor_wajah'])} < {_fmt(a.wajah)}")
    if r["kemiripan_nama"] < a.nama:
        ragu.append(f"nama {_fmt(r['kemiripan_nama'])} < {_fmt(a.nama)}")
    if r["akun_per_perangkat"] >= a.perangkat:
        ragu.append(f"perangkat dipakai {int(r['akun_per_perangkat'])} akun")
    if ragu:
        return TINJAU, "perlu verifikasi manual: " + "; ".join(ragu)
    return SETUJU, "semua pemeriksaan lolos"


def terapkan_aturan(sinyal: pd.DataFrame, a: Ambang) -> pd.DataFrame:
    """Menambahkan kolom keputusan, alasan, liveness_lolos, perangkat_mencurigakan."""
    df = sinyal.copy()
    df["liveness_lolos"] = (df["skor_liveness"] >= a.liveness) & (df["indikasi_replay"] == 0)
    df["perangkat_mencurigakan"] = df["akun_per_perangkat"] >= a.perangkat
    hasil = [putuskan(r, a) for r in df.to_dict("records")]
    df["keputusan"] = [h[0] for h in hasil]
    df["alasan"] = [h[1] for h in hasil]
    return df
