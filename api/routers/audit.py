"""Jejak audit — [UAS-BARU]. Lihat: analis dan admin. Verifikasi integritas: admin."""
from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_db, wajib_peran
from api.schemas import AuditKeluar, VerifikasiAuditKeluar
from ekyc import audit
from ekyc.db.models import AuditLog, User

router = APIRouter(prefix="/audit", tags=["Jejak audit"])


@router.get("", response_model=list[AuditKeluar], summary="Daftar entri audit terbaru")
def daftar(aksi: str | None = None, batas: int = Query(100, ge=1, le=1000),
           db: Session = Depends(get_db),
           _: User = Depends(wajib_peran("analis", "admin"))) -> list[AuditLog]:
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(batas)
    if aksi:
        q = q.where(AuditLog.aksi == aksi)
    return list(db.scalars(q))


@router.get("/verifikasi", response_model=VerifikasiAuditKeluar,
            summary="Periksa apakah rantai audit utuh")
def verifikasi(db: Session = Depends(get_db),
               _: User = Depends(wajib_peran("admin"))) -> dict:
    return audit.verifikasi(db)


@router.get("/ekspor", summary="Unduh seluruh jejak audit sebagai CSV",
            response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def ekspor(db: Session = Depends(get_db),
           user: User = Depends(wajib_peran("analis", "admin"))) -> Response:
    audit.catat(db, "EKSPOR_AUDIT", aktor_id=user.id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "waktu_utc", "aktor_id", "aksi", "entitas", "entitas_id", "detail",
                "hash_sebelum", "hash"])
    for e in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        w.writerow([e.id, e.waktu.isoformat(), e.aktor_id, e.aksi, e.entitas, e.entitas_id,
                    e.detail, e.hash_sebelum, e.hash])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="jejak_audit.csv"'})
