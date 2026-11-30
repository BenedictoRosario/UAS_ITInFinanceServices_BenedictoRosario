"""Metrik evaluasi dan biaya.

[PRAKTIKUM] Modul 3.2 (FAR, FRR, EER) dan Modul 5.2 (metrik bisnis).
[UAS-BARU] Biaya dalam Rupiah dan beban tinjauan dibanding kapasitas tim.

Label hanya dipakai di sini, untuk EVALUASI, bukan untuk memutuskan.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ekyc import config
from ekyc.pipeline import SETUJU, TINJAU, TOLAK


def metrik_bisnis(df: pd.DataFrame) -> dict:
    """df membutuhkan kolom label dan keputusan."""
    sah, tipu = df["label"] == "sah", df["label"] == "penipuan"
    setuju, tinjau, tolak = (df["keputusan"] == k for k in (SETUJU, TINJAU, TOLAK))

    n_sah, n_tipu = int(sah.sum()), int(tipu.sum())
    m = {
        "jumlah_pengajuan": len(df),
        "jumlah_sah": n_sah,
        "jumlah_penipuan": n_tipu,
        "penipu_lolos": int((tipu & setuju).sum()),
        "penipu_dicegat": int((tipu & ~setuju).sum()),
        "sah_setuju": int((sah & setuju).sum()),
        "sah_tinjau": int((sah & tinjau).sum()),
        "sah_tolak": int((sah & tolak).sum()),
        "beban_tinjauan": int(tinjau.sum()),
        "jumlah_setuju": int(setuju.sum()),
        "jumlah_tolak": int(tolak.sum()),
    }
    m["persen_penipu_lolos"] = m["penipu_lolos"] / n_tipu if n_tipu else 0.0
    m["persen_sah_setuju"] = m["sah_setuju"] / n_sah if n_sah else 0.0
    m["persen_sah_tinjau"] = m["sah_tinjau"] / n_sah if n_sah else 0.0
    m["persen_sah_tolak"] = m["sah_tolak"] / n_sah if n_sah else 0.0
    m["persen_beban_tinjauan"] = m["beban_tinjauan"] / len(df) if len(df) else 0.0
    m.update(biaya(m))
    return m


def biaya(m: dict) -> dict:
    """[UAS-BARU] Biaya dalam Rupiah dari jumlah kasus."""
    b_lolos = m["penipu_lolos"] * config.BIAYA_PENIPU_LOLOS
    b_tolak = m["sah_tolak"] * config.BIAYA_SAH_DITOLAK
    b_tinjau = m["beban_tinjauan"] * config.BIAYA_TINJAUAN
    return {
        "biaya_penipu_lolos": b_lolos,
        "biaya_sah_ditolak": b_tolak,
        "biaya_tinjauan": b_tinjau,
        "total_biaya": b_lolos + b_tolak + b_tinjau,
    }


def per_pola(df: pd.DataFrame) -> pd.DataFrame:
    """[PRAKTIKUM] Tabel silang pola x keputusan (Modul 5.1)."""
    t = pd.crosstab(df["pola"], df["keputusan"])
    for k in (SETUJU, TINJAU, TOLAK):
        if k not in t.columns:
            t[k] = 0
    return t[[SETUJU, TINJAU, TOLAK]]


def tabel_far_frr(df: pd.DataFrame, ambang=np.arange(0.30, 0.96, 0.01)) -> pd.DataFrame:
    """[PRAKTIKUM] Modul 3.2. Hanya pengajuan dengan skor wajah (NIK ditemukan).

    FAR = proporsi wajah orang lain (pola wajah_berbeda) yang diterima pada ambang t.
    FRR = proporsi nasabah sah yang skornya di bawah t.
    """
    v = df.dropna(subset=["skor_wajah"])
    tipu = v.loc[v["pola"] == "wajah_berbeda", "skor_wajah"]
    sah = v.loc[v["pola"] == "sah", "skor_wajah"]
    return pd.DataFrame([
        {"ambang": round(float(t), 2), "FAR": float((tipu >= t).mean()),
         "FRR": float((sah < t).mean())}
        for t in ambang
    ])


def titik_eer(tabel: pd.DataFrame) -> dict:
    baris = tabel.iloc[(tabel["FAR"] - tabel["FRR"]).abs().argmin()]
    return {"ambang": float(baris["ambang"]), "FAR": float(baris["FAR"]), "FRR": float(baris["FRR"])}


def rupiah(x: float) -> str:
    """Rp1.234.567"""
    return "Rp" + f"{int(round(x)):,}".replace(",", ".")


def persen(x: float, desimal: int = 1) -> str:
    """0.05 -> '5,0%'"""
    return f"{x * 100:.{desimal}f}%".replace(".", ",")
