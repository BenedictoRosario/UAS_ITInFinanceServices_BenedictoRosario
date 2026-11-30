"""Konfigurasi kebijakan keputusan dengan prinsip maker-checker — [UAS-BARU].

Analis MENGUSULKAN konfigurasi (biasanya dari simulator). Admin MENGESAHKAN.
Orang yang sama tidak boleh mengusulkan sekaligus mengesahkan.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_db, wajib_peran
from api.schemas import KonfigurasiKeluar, KonfigurasiMasuk
from ekyc import audit
from ekyc.db.models import Konfigurasi, User
from ekyc.layanan import (ambang_dari, konfigurasi_aktif, metrik_tersimpan, muat_sinyal,
                          simulasi, terapkan_konfigurasi)

router = APIRouter(prefix="/konfigurasi", tags=["Konfigurasi kebijakan"])


@router.get("", response_model=list[KonfigurasiKeluar], summary="Semua versi konfigurasi")
def daftar(db: Session = Depends(get_db),
           _: User = Depends(wajib_peran("analis", "admin"))) -> list[Konfigurasi]:
    return list(db.scalars(select(Konfigurasi).order_by(Konfigurasi.id.desc())))


@router.post("", response_model=KonfigurasiKeluar, status_code=201,
             summary="Usulkan konfigurasi baru (belum aktif)")
def usulkan(data: KonfigurasiMasuk, db: Session = Depends(get_db),
            user: User = Depends(wajib_peran("analis", "admin"))) -> Konfigurasi:
    k = Konfigurasi(nama=data.nama_konfigurasi, mode="aturan", ambang_wajah=data.wajah,
                    ambang_nama=data.nama, ambang_liveness=data.liveness,
                    ambang_perangkat=data.perangkat, status="usulan", dibuat_oleh=user.id)
    db.add(k)
    db.flush()
    audit.catat(db, "KONFIG_DIUSULKAN", aktor_id=user.id, entitas="konfigurasi", entitas_id=k.id,
                detail={"wajah": data.wajah, "nama": data.nama, "liveness": data.liveness,
                        "perangkat": data.perangkat}, commit=False)
    db.commit()
    return k


@router.get("/{konfig_id}/dampak", summary="Perkiraan dampak konfigurasi bila disahkan")
def dampak(konfig_id: int, db: Session = Depends(get_db),
           _: User = Depends(wajib_peran("analis", "admin"))) -> dict:
    """Aturan: disimulasikan ulang. Skor risiko: evaluasi yang dihitung saat model dilatih."""
    k = db.get(Konfigurasi, konfig_id)
    if k is None:
        raise HTTPException(404, "Konfigurasi tidak ditemukan.")
    if k.mode == "skor_risiko":
        return metrik_tersimpan(db, k, "semua")
    return simulasi(muat_sinyal(db, hanya_dataset=True), ambang_dari(k))


@router.post("/{konfig_id}/aktifkan", response_model=KonfigurasiKeluar,
             summary="Sahkan dan aktifkan konfigurasi (admin)")
def aktifkan(konfig_id: int, db: Session = Depends(get_db),
             user: User = Depends(wajib_peran("admin"))) -> Konfigurasi:
    k = db.get(Konfigurasi, konfig_id)
    if k is None:
        raise HTTPException(404, "Konfigurasi tidak ditemukan.")
    if k.status != "usulan":
        raise HTTPException(400, "Hanya konfigurasi berstatus usulan yang bisa disahkan.")
    if k.dibuat_oleh == user.id:
        raise HTTPException(403, "Konfigurasi harus disahkan oleh orang lain selain pembuatnya.")

    lama = konfigurasi_aktif(db)
    if lama:
        lama.status = "arsip"
    k.status, k.disahkan_oleh = "aktif", user.id
    db.flush()
    audit.catat(db, "KONFIG_AKTIF", aktor_id=user.id, entitas="konfigurasi", entitas_id=k.id,
                detail={"menggantikan": lama.id if lama else None}, commit=False)
    db.commit()
    terapkan_konfigurasi(db, k)
    return k
