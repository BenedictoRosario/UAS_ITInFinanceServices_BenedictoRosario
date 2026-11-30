"""Dashboard, simulator ambang, dan kurva FAR/FRR — [UAS-BARU].

Semua metrik dievaluasi pada pengajuan dataset berlabel (sintetis). Label
hanya dipakai untuk evaluasi, tidak pernah untuk memutuskan.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.deps import get_db, wajib_peran
from api.schemas import AmbangMasuk, KonfigurasiKeluar
from ekyc import config, metrics
from ekyc.db.models import User
from ekyc.layanan import (ambang_dari, konfigurasi_aktif, metrik_tersimpan, muat_sinyal,
                          query_antrean, simulasi)
from ekyc.pipeline import Ambang, terapkan_aturan

router = APIRouter(tags=["Analitik (analis)"])
ANALIS = wajib_peran("analis", "admin")


@router.get("/metrik", summary="Metrik konfigurasi aktif untuk dashboard")
def metrik(db: Session = Depends(get_db), _: User = Depends(ANALIS)) -> dict:
    k = konfigurasi_aktif(db)
    menunggu = db.scalar(select(func.count()).select_from(query_antrean(k).subquery()))
    return {
        "konfigurasi": KonfigurasiKeluar.model_validate(k).model_dump(),
        "metrik": metrik_tersimpan(db, k, "semua"),
        "antrean_menunggu": menunggu,
        "kapasitas_tinjauan": config.KAPASITAS_TINJAUAN,
        "asumsi": {
            "biaya_penipu_lolos": config.BIAYA_PENIPU_LOLOS,
            "biaya_sah_ditolak": config.BIAYA_SAH_DITOLAK,
            "biaya_tinjauan": config.BIAYA_TINJAUAN,
            "menit_per_tinjauan": config.MENIT_PER_TINJAUAN,
            "jumlah_analis": config.JUMLAH_ANALIS,
        },
    }


@router.get("/metrik/per-pola", summary="Keputusan per pola penipuan (evaluasi, label sintetis)")
def per_pola(db: Session = Depends(get_db), _: User = Depends(ANALIS)) -> dict:
    df = terapkan_aturan(muat_sinyal(db, hanya_dataset=True), ambang_dari(konfigurasi_aktif(db)))
    return metrics.per_pola(df[df["label"].notna()]).to_dict(orient="index")


@router.post("/simulasi", summary="Hitung dampak ambang usulan tanpa menyimpan")
def simulasikan(data: AmbangMasuk, db: Session = Depends(get_db), _: User = Depends(ANALIS)) -> dict:
    k = konfigurasi_aktif(db)
    usulan = simulasi(muat_sinyal(db, hanya_dataset=True), Ambang(wajah=data.wajah, nama=data.nama,
                                               liveness=data.liveness, perangkat=data.perangkat))
    aktif = metrik_tersimpan(db, k, "semua")
    kunci = ["penipu_lolos", "sah_setuju", "sah_tinjau", "sah_tolak", "beban_tinjauan", "total_biaya"]
    return {"usulan": usulan, "aktif": aktif,
            "selisih": {x: usulan[x] - aktif[x] for x in kunci}}


@router.get("/far-frr", summary="Kurva FAR dan FRR terhadap ambang wajah")
def far_frr(db: Session = Depends(get_db), _: User = Depends(ANALIS)) -> dict:
    sinyal = muat_sinyal(db, hanya_dataset=True)
    tabel = metrics.tabel_far_frr(sinyal[sinyal["label"].notna()])
    return {"tabel": tabel.round(4).to_dict(orient="records"), "eer": metrics.titik_eer(tabel)}


_cache_ketahanan: dict = {}


@router.get("/perbandingan", summary="Sebelum vs sesudah: aturan praktikum vs skor risiko")
def perbandingan(db: Session = Depends(get_db), _: User = Depends(ANALIS)) -> dict:
    """[UAS-BARU] Bagian 3 rubrik. Evaluasi pada data UJI (30%, seed 42) yang tidak
    pernah dipakai melatih model, ditambah uji ketahanan 20 pembagian data acak."""
    from ekyc import risk
    from ekyc.layanan import konfigurasi_model, model_risiko

    sinyal = muat_sinyal(db, hanya_dataset=True)
    m = model_risiko(db)
    if m is None:
        raise HTTPException(404, "Model skor risiko belum dilatih. Jalankan python -m ekyc.db.seed.")
    hasil = risk.bandingkan(sinyal, m)
    kunci = len(sinyal)
    if kunci not in _cache_ketahanan:
        _cache_ketahanan.clear()
        _cache_ketahanan[kunci] = risk.uji_ketahanan(sinyal)
    k = konfigurasi_model(db)
    return {**hasil, "ketahanan": _cache_ketahanan[kunci],
            "konfigurasi_model": {"id": k.id, "nama": k.nama, "status": k.status}}
