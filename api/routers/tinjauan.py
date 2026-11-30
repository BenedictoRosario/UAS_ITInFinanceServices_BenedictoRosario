"""Antrean tinjauan manual untuk analis — [UAS-BARU].

- Antrean diurutkan menurut prioritas risiko agar tim kecil menangani kasus
  paling berbahaya lebih dulu.
- Detail kasus menampilkan skor setiap lapisan berdampingan dengan ambangnya;
  NIK selalu termasking dan setiap pembukaan detail tercatat di audit.
- Keputusan analis wajib disertai catatan dan hanya boleh sekali per pengajuan.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_db, wajib_peran
from api.schemas import KasusDetail, KasusRingkas, Lapisan, TinjauanKeluar, TinjauanMasuk
from ekyc import audit
from ekyc import risk
from ekyc.db.models import HasilVerifikasi, Penduduk, Tinjauan, User
from ekyc.layanan import ambang_dari, konfigurasi_aktif, prioritas, query_antrean
from ekyc.pipeline import TINJAU
from ekyc.security import mask_nik

router = APIRouter(prefix="/tinjauan", tags=["Tinjauan (analis)"])


def _f(x: float | None) -> str:
    return "—" if x is None else f"{x:.3f}".replace(".", ",")


def _ringkas(h: HasilVerifikasi, a) -> dict:
    p = h.pengajuan
    return dict(hasil_id=h.id, pengajuan_id=p.id, nik_masked=mask_nik(p.nik_4akhir),
                nama=p.nama_isian, alasan=h.alasan, skor_wajah=h.skor_wajah,
                kemiripan_nama=h.kemiripan_nama, skor_liveness=p.skor_liveness,
                akun_per_perangkat=h.akun_per_perangkat, prioritas=prioritas(h, a),
                diajukan_pada=p.dibuat_pada)


@router.get("", response_model=list[KasusRingkas], summary="Antrean kasus yang menunggu tinjauan")
def antrean(urut: str = Query("risiko", pattern="^(risiko|waktu)$"),
            batas: int = Query(200, ge=1, le=1000), db: Session = Depends(get_db),
            _: User = Depends(wajib_peran("analis", "admin"))) -> list[dict]:
    k = konfigurasi_aktif(db)
    a = ambang_dari(k)
    kasus = [_ringkas(h, a) for h in db.scalars(query_antrean(k))]
    if urut == "risiko":
        kasus.sort(key=lambda x: (-x["prioritas"], x["pengajuan_id"]))
    else:
        kasus.sort(key=lambda x: x["diajukan_pada"], reverse=True)
    return kasus[:batas]


@router.get("/{hasil_id}", response_model=KasusDetail, summary="Detail satu kasus")
def detail(hasil_id: int, db: Session = Depends(get_db),
           user: User = Depends(wajib_peran("analis", "admin"))) -> dict:
    h = db.get(HasilVerifikasi, hasil_id)
    if h is None:
        raise HTTPException(404, "Kasus tidak ditemukan.")
    k = konfigurasi_aktif(db)
    a = ambang_dari(k)
    p = h.pengajuan
    # [UAS-BARU] Mode skor risiko: skor wajah dinilai terhadap yang wajar untuk umur foto KTP
    if k.mode == "skor_risiko":
        pdd = db.get(Penduduk, p.nik_hash)
        umur = risk.umur_foto(pdd.tahun_terbit_ktp if pdd else None)
        ambang_wajah = float(risk.wajah_wajar(umur))
        ket_wajah = f"{_f(ambang_wajah)} (foto KTP {int(umur)} th)"
    else:
        ambang_wajah, ket_wajah = a.wajah, _f(a.wajah)
    lapisan = [
        Lapisan(lapisan="Struktur NIK", nilai="valid" if h.nik_struktur_ok else "tidak valid",
                ambang="—", lolos=h.nik_struktur_ok),
        Lapisan(lapisan="Basis data kependudukan", nilai="terdaftar" if h.nik_ada else "tidak ada",
                ambang="—", lolos=h.nik_ada),
        Lapisan(lapisan="Kemiripan nama", nilai=_f(h.kemiripan_nama), ambang=_f(a.nama),
                lolos=h.kemiripan_nama >= a.nama),
        Lapisan(lapisan="Skor wajah", nilai=_f(h.skor_wajah), ambang=ket_wajah,
                lolos=h.skor_wajah is not None and h.skor_wajah >= ambang_wajah),
        Lapisan(lapisan="Liveness", nilai=_f(p.skor_liveness) + (" + replay" if p.indikasi_replay else ""),
                ambang=_f(a.liveness), lolos=h.liveness_lolos),
        Lapisan(lapisan="Akun per perangkat", nilai=str(h.akun_per_perangkat),
                ambang=f"< {a.perangkat}", lolos=not h.perangkat_mencurigakan),
    ]
    if k.mode == "skor_risiko" and h.skor_risiko is not None:
        lapisan.append(Lapisan(lapisan="Skor risiko gabungan", nilai=_f(h.skor_risiko),
                               ambang=f"< {_f(k.ambang_setuju)}",
                               lolos=h.skor_risiko < (k.ambang_setuju or 1)))
    sudah = db.scalar(select(Tinjauan).join(HasilVerifikasi)
                      .where(HasilVerifikasi.pengajuan_id == p.id)) is not None
    audit.catat(db, "LIHAT_DETAIL", aktor_id=user.id, entitas="hasil", entitas_id=h.id)
    return {**_ringkas(h, a), "lapisan": lapisan, "keputusan_sistem": h.keputusan,
            "sudah_ditinjau": sudah}


@router.post("/{hasil_id}", response_model=TinjauanKeluar, status_code=201,
             summary="Putuskan kasus (setujui atau tolak)")
def putuskan_kasus(hasil_id: int, data: TinjauanMasuk, db: Session = Depends(get_db),
                   user: User = Depends(wajib_peran("analis", "admin"))) -> Tinjauan:
    h = db.get(HasilVerifikasi, hasil_id)
    if h is None:
        raise HTTPException(404, "Kasus tidak ditemukan.")
    if h.keputusan != TINJAU:
        raise HTTPException(400, "Hanya kasus berstatus TINJAU yang bisa diputuskan analis.")
    sudah = db.scalar(select(Tinjauan).join(HasilVerifikasi)
                      .where(HasilVerifikasi.pengajuan_id == h.pengajuan_id))
    if sudah:
        raise HTTPException(409, "Kasus ini sudah diputuskan.")
    t = Tinjauan(hasil_id=h.id, analis_id=user.id, keputusan_akhir=data.keputusan,
                 catatan=data.catatan.strip())
    db.add(t)
    db.flush()
    audit.catat(db, "TINJAUAN", aktor_id=user.id, entitas="hasil", entitas_id=h.id,
                detail={"pengajuan": h.pengajuan_id, "keputusan": data.keputusan}, commit=False)
    db.commit()
    return t
