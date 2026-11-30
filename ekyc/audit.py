"""Jejak audit berantai hash — [UAS-BARU].

Setiap entri menyimpan hash dirinya sendiri yang dihitung dari isi entri dan
hash entri sebelumnya. Bila satu entri lama diubah diam-diam (misalnya langsung
lewat database), hash-nya tidak cocok lagi dan verifikasi menunjukkan entri
pertama yang rusak. Ini memenuhi kebutuhan jejak audit yang dapat dipercaya
untuk auditor dan regulator (prinsip kehati-hatian, APU PPT).

Detail audit TIDAK PERNAH memuat NIK utuh.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ekyc.db.models import AuditLog

HASH_AWAL = "0" * 64


def _waktu_baku(w: datetime) -> str:
    """Waktu UTC tanpa zona, agar hash sama di SQLite (naif) dan PostgreSQL (sadar zona)."""
    if w.tzinfo is not None:
        w = w.astimezone(timezone.utc).replace(tzinfo=None)
    return w.isoformat(timespec="microseconds")


def _hitung_hash(hash_sebelum: str, e: AuditLog) -> str:
    isi = json.dumps({
        "waktu": _waktu_baku(e.waktu), "aktor_id": e.aktor_id, "aksi": e.aksi,
        "entitas": e.entitas, "entitas_id": e.entitas_id, "detail": e.detail,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256((hash_sebelum + isi).encode()).hexdigest()


def catat(s: Session, aksi: str, aktor_id: int | None = None, entitas: str | None = None,
          entitas_id: str | int | None = None, detail: dict | None = None,
          commit: bool = True) -> AuditLog:
    """Menambahkan satu entri audit di ujung rantai."""
    terakhir = s.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    sebelum = terakhir.hash if terakhir else HASH_AWAL
    e = AuditLog(
        waktu=datetime.now(timezone.utc).replace(tzinfo=None), aktor_id=aktor_id, aksi=aksi,
        entitas=entitas, entitas_id=None if entitas_id is None else str(entitas_id),
        detail=json.dumps(detail, ensure_ascii=False, sort_keys=True) if detail else None,
        hash_sebelum=sebelum, hash="",
    )
    e.hash = _hitung_hash(sebelum, e)
    s.add(e)
    if commit:
        s.commit()
    else:
        s.flush()
    return e


def verifikasi(s: Session) -> dict:
    """Memeriksa seluruh rantai. Mengembalikan status dan entri pertama yang rusak."""
    sebelum, jumlah = HASH_AWAL, 0
    for e in s.scalars(select(AuditLog).order_by(AuditLog.id)):
        jumlah += 1
        if e.hash_sebelum != sebelum or _hitung_hash(sebelum, e) != e.hash:
            return {"utuh": False, "jumlah_entri": jumlah, "rusak_mulai_id": e.id}
        sebelum = e.hash
    return {"utuh": True, "jumlah_entri": jumlah, "rusak_mulai_id": None}
