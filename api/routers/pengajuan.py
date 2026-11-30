"""Pengajuan e-KYC oleh nasabah — [UAS-BARU].

Alur: nasabah mengisi NIK, nama, tanggal lahir, memilih profil uji wajah, dan
WAJIB menyetujui pemrosesan data pribadi (UU PDP). Pipeline langsung memutuskan.
Nasabah hanya melihat status dan pesan awam, tidak pernah skor per lapisan,
agar penipu tidak bisa mempelajari cara melewati sistem.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.deps import get_db, wajib_peran
from api.schemas import IdentitasContoh, PengajuanKeluar, PengajuanMasuk, ProfilUji, Tahap
from ekyc.db.models import HasilVerifikasi, Pengajuan, Penduduk, Tinjauan, User
from ekyc.demo import PROFIL, daftar_profil
from ekyc.layanan import PESAN_NASABAH, proses_pengajuan_baru, status_pengajuan
from ekyc.security import dekripsi_teks, mask_nik

router = APIRouter(tags=["Pengajuan e-KYC (nasabah)"])


LANGKAH_BERIKUTNYA = {
    "SETUJU": "Lanjutkan pembukaan rekening di aplikasi. Tidak ada dokumen lain yang perlu dikirim.",
    "TINJAU": "Tidak perlu melakukan apa pun. Kami kabari begitu petugas selesai meninjau.",
    "TOLAK": "Periksa kembali NIK dan nama sesuai KTP lalu ajukan ulang, atau kunjungi kantor "
             "cabang dengan KTP asli.",
}


def _linimasa(db: Session, p: Pengajuan, status: str) -> list[Tahap]:
    """[UAS-BARU] Linimasa untuk nasabah. Sengaja tanpa skor, alasan teknis, atau catatan
    analis: nasabah cukup tahu tahapnya (minimisasi informasi yang bisa dipakai penipu
    untuk menyetel ulang serangannya)."""
    h = db.scalar(select(HasilVerifikasi).where(HasilVerifikasi.pengajuan_id == p.id)
                  .order_by(HasilVerifikasi.id).limit(1))
    t = db.scalar(select(Tinjauan).join(HasilVerifikasi)
                  .where(HasilVerifikasi.pengajuan_id == p.id)) if h else None
    otomatis = h.keputusan if h else "TINJAU"
    tahap = [Tahap(judul="Pengajuan diterima", keterangan="Data diri dan persetujuan tersimpan terenkripsi.",
                   waktu=p.dibuat_pada, keadaan="selesai")]
    ket_otomatis = {"SETUJU": "Data KTP, wajah, dan perangkat cocok.",
                    "TINJAU": "Sebagian data perlu dicek petugas.",
                    "TOLAK": "Data tidak dapat diverifikasi."}[otomatis]
    tahap.append(Tahap(judul="Pemeriksaan otomatis", keterangan=ket_otomatis,
                       waktu=p.dibuat_pada, keadaan="selesai"))
    if otomatis == "TINJAU":
        if t:
            tahap.append(Tahap(judul="Ditinjau petugas", keterangan="Petugas kepatuhan memeriksa pengajuan Anda.",
                               waktu=t.dibuat_pada, keadaan="selesai"))
        else:
            tahap.append(Tahap(judul="Ditinjau petugas", keterangan="Sedang dalam antrean petugas kepatuhan.",
                               keadaan="aktif"))
    akhir = {"SETUJU": ("Identitas terverifikasi", "Rekening siap dibuka."),
             "TOLAK": ("Verifikasi belum berhasil", "Anda dapat mengajukan ulang."),
             "TINJAU": ("Keputusan akhir", "Menunggu hasil tinjauan.")}[status]
    tahap.append(Tahap(judul=akhir[0], keterangan=akhir[1],
                       waktu=(t.dibuat_pada if t else p.dibuat_pada) if status != "TINJAU" else None,
                       keadaan="menunggu" if status == "TINJAU" else "selesai"))
    return tahap


def _keluaran(db: Session, p: Pengajuan) -> PengajuanKeluar:
    status, oleh = status_pengajuan(db, p)
    return PengajuanKeluar(id=p.id, nik_masked=mask_nik(p.nik_4akhir), nama=p.nama_isian,
                           status=status, diputuskan_oleh=oleh, pesan=PESAN_NASABAH[status],
                           dibuat_pada=p.dibuat_pada, langkah_berikutnya=LANGKAH_BERIKUTNYA[status],
                           linimasa=_linimasa(db, p, status))


@router.get("/profil-uji", response_model=list[ProfilUji], summary="Daftar profil uji wajah")
def profil_uji(_: User = Depends(wajib_peran("nasabah"))) -> list[dict]:
    return daftar_profil()


@router.get("/demo/identitas-contoh", response_model=IdentitasContoh,
            summary="Identitas sintetis untuk mencoba pengajuan (khusus demo)")
def identitas_contoh(db: Session = Depends(get_db),
                     user: User = Depends(wajib_peran("nasabah"))) -> IdentitasContoh:
    """Mengambil satu penduduk sintetis yang belum pernah dipakai mengajukan.

    Endpoint ini hanya ada karena data kependudukan di demo bersifat sintetis;
    sistem nyata tidak pernah memberikan data kependudukan kepada pengguna.
    """
    dipakai = select(Pengajuan.nik_hash)
    q = select(Penduduk).where(Penduduk.nik_hash.not_in(dipakai)).order_by(Penduduk.nik_hash)
    jumlah = db.scalar(select(func.count()).select_from(q.subquery()))
    if not jumlah:
        raise HTTPException(404, "Identitas contoh sudah habis.")
    p = db.scalar(q.offset(user.id % jumlah).limit(1))
    return IdentitasContoh(nik=dekripsi_teks(p.nik_enc), nama=p.nama, tgl_lahir=p.tgl_lahir,
                           catatan="Data sintetis untuk demo, bukan data kependudukan nyata.")


@router.post("/pengajuan", response_model=PengajuanKeluar, status_code=201,
             summary="Kirim pengajuan e-KYC")
def ajukan(data: PengajuanMasuk, db: Session = Depends(get_db),
           user: User = Depends(wajib_peran("nasabah"))) -> PengajuanKeluar:
    if not data.persetujuan:
        raise HTTPException(422, "Persetujuan pemrosesan data pribadi wajib diberikan.")
    if data.profil_wajah not in PROFIL:
        raise HTTPException(422, "Profil uji wajah tidak dikenal.")
    p, _ = proses_pengajuan_baru(db, user.id, data.nik, data.nama.strip(), data.tgl_lahir,
                                 data.profil_wajah)
    return _keluaran(db, p)


@router.get("/pengajuan/saya", response_model=list[PengajuanKeluar],
            summary="Riwayat pengajuan saya")
def pengajuan_saya(db: Session = Depends(get_db),
                   user: User = Depends(wajib_peran("nasabah"))) -> list[PengajuanKeluar]:
    daftar = db.scalars(select(Pengajuan).where(Pengajuan.user_id == user.id)
                        .order_by(Pengajuan.dibuat_pada.desc(), Pengajuan.id.desc()))
    return [_keluaran(db, p) for p in daftar]
