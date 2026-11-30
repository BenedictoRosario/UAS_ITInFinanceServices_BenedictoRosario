"""Akun pengguna: profil, keamanan, notifikasi, dan data pribadi — [UAS-BARU].

Berlaku untuk semua peran (nasabah, analis, admin).
- ganti password: wajib password lama, aturan kekuatan sama dengan register,
  semua kegagalan dan perubahan tercatat di jejak audit
- aktivitas: riwayat login/keamanan akun sendiri, diambil dari jejak audit
- notifikasi: dihitung dari data yang ada (tanpa tabel baru), sesuai peran
- data-saya: hak akses subjek data (UU PDP Pasal 7): salinan data pribadi milik
  pengguna dalam bentuk JSON; NIK tetap termasking
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from api.deps import get_db, pengguna_saat_ini
from ekyc import audit
from ekyc.db.models import AuditLog, HasilVerifikasi, Konfigurasi, Pengajuan, Tinjauan, User
from ekyc.layanan import (ambang_dari, konfigurasi_aktif, prioritas, query_antrean,
                          status_pengajuan)
from ekyc.security import cek_password, hash_password, mask_nik, masalah_password

router = APIRouter(prefix="/akun", tags=["Akun"])

AKSI_KEAMANAN = ("LOGIN", "LOGIN_GAGAL", "LOGIN_DITOLAK_TERKUNCI", "AKUN_TERKUNCI", "RESET_DIMINTA",
                 "RESET_GAGAL", "RESET_PASSWORD", "PASSWORD_DIGANTI", "PASSWORD_GAGAL_DIGANTI",
                 "PROFIL_DIUBAH", "DATA_DIEKSPOR")


class ProfilMasuk(BaseModel):
    nama_lengkap: str = Field(min_length=2, max_length=100, examples=["Budi Santoso"])


class GantiPasswordMasuk(BaseModel):
    password_lama: str = Field(min_length=1, max_length=128)
    password_baru: str = Field(min_length=1, max_length=128)
    ulangi_password: str = Field(min_length=1, max_length=128)


def _utc(w: datetime | None) -> datetime | None:
    if w is None:
        return None
    return w if w.tzinfo else w.replace(tzinfo=timezone.utc)


def _entri_keamanan(db: Session, user: User, batas: int = 30) -> list[AuditLog]:
    return list(db.scalars(
        select(AuditLog).where(AuditLog.aksi.in_(AKSI_KEAMANAN),
                               or_(AuditLog.aktor_id == user.id,
                                   (AuditLog.entitas == "user") & (AuditLog.entitas_id == str(user.id))))
        .order_by(AuditLog.id.desc()).limit(batas)))


def _statistik(db: Session, user: User) -> dict:
    if user.role == "nasabah":
        daftar = db.scalars(select(Pengajuan).where(Pengajuan.user_id == user.id)
                            .order_by(Pengajuan.dibuat_pada.desc())).all()
        status = [status_pengajuan(db, p)[0] for p in daftar]
        return {"pengajuan": len(daftar), "disetujui": status.count("SETUJU"),
                "status_terakhir": status[0] if status else None}
    keputusan = db.scalar(select(func.count()).select_from(Tinjauan).where(Tinjauan.analis_id == user.id))
    usulan = db.scalar(select(func.count()).select_from(Konfigurasi).where(Konfigurasi.dibuat_oleh == user.id))
    disahkan = db.scalar(select(func.count()).select_from(Konfigurasi)
                         .where(Konfigurasi.disahkan_oleh == user.id))
    return {"keputusan": keputusan, "usulan": usulan, "disahkan": disahkan}


@router.get("/profil", summary="Profil dan ringkasan aktivitas akun sendiri")
def profil(db: Session = Depends(get_db), user: User = Depends(pengguna_saat_ini)) -> dict:
    login = db.scalar(select(AuditLog).where(AuditLog.aksi == "LOGIN", AuditLog.aktor_id == user.id)
                      .order_by(AuditLog.id.desc()).offset(1).limit(1))   # sebelum sesi ini
    return {"id": user.id, "username": user.username, "role": user.role,
            "nama_lengkap": user.nama_lengkap, "dibuat_pada": user.dibuat_pada,
            "login_sebelumnya": login.waktu if login else None, "statistik": _statistik(db, user)}


@router.patch("/profil", summary="Ubah nama lengkap")
def ubah_profil(data: ProfilMasuk, db: Session = Depends(get_db),
                user: User = Depends(pengguna_saat_ini)) -> dict:
    user.nama_lengkap = data.nama_lengkap.strip()
    db.commit()
    audit.catat(db, "PROFIL_DIUBAH", aktor_id=user.id, entitas="user", entitas_id=user.id)
    return {"pesan": "Profil diperbarui.", "nama_lengkap": user.nama_lengkap}


@router.post("/ganti-password", summary="Ganti password (wajib password lama)")
def ganti_password(data: GantiPasswordMasuk, db: Session = Depends(get_db),
                   user: User = Depends(pengguna_saat_ini)) -> dict:
    if not cek_password(data.password_lama, user.password_hash):
        audit.catat(db, "PASSWORD_GAGAL_DIGANTI", aktor_id=user.id, entitas="user", entitas_id=user.id)
        raise HTTPException(400, "Password lama salah.")
    if data.password_baru != data.ulangi_password:
        raise HTTPException(422, "Ulangi password tidak sama.")
    if masalah := masalah_password(data.password_baru):
        raise HTTPException(422, "Password baru harus " + ", ".join(masalah) + ".")
    if cek_password(data.password_baru, user.password_hash):
        raise HTTPException(422, "Password baru harus berbeda dari password lama.")
    user.password_hash = hash_password(data.password_baru)
    db.commit()
    audit.catat(db, "PASSWORD_DIGANTI", aktor_id=user.id, entitas="user", entitas_id=user.id)
    return {"pesan": "Password diganti. Gunakan password baru saat masuk berikutnya."}


@router.get("/aktivitas", summary="Riwayat login dan aktivitas keamanan akun sendiri")
def aktivitas(db: Session = Depends(get_db), user: User = Depends(pengguna_saat_ini)) -> dict:
    entri = _entri_keamanan(db, user)
    terkunci = _utc(user.terkunci_sampai)
    return {"gagal_login_beruntun": user.gagal_login,
            "terkunci_sampai": terkunci if terkunci and terkunci > datetime.now(timezone.utc) else None,
            "entri": [{"id": e.id, "aksi": e.aksi, "waktu": e.waktu, "detail": e.detail} for e in entri]}


def _notif(id_, judul, isi, waktu, tingkat, tujuan=None) -> dict:
    return {"id": id_, "judul": judul, "isi": isi, "waktu": waktu, "tingkat": tingkat, "tujuan": tujuan}


@router.get("/notifikasi", summary="Notifikasi sesuai peran (dihitung dari data yang ada)")
def notifikasi(db: Session = Depends(get_db), user: User = Depends(pengguna_saat_ini)) -> list[dict]:
    hasil: list[dict] = []
    if user.role == "nasabah":
        for p in db.scalars(select(Pengajuan).where(Pengajuan.user_id == user.id)):
            st, _ = status_pengajuan(db, p)
            t = db.scalar(select(Tinjauan.dibuat_pada).join(HasilVerifikasi, Tinjauan.hasil_id == HasilVerifikasi.id)
                          .where(HasilVerifikasi.pengajuan_id == p.id))
            if st == "SETUJU":
                hasil.append(_notif(f"p-{p.id}", "Identitas terverifikasi",
                                    f"Pengajuan {p.id} disetujui. Rekening siap dibuka.", t or p.dibuat_pada,
                                    "ok", "riwayat"))
            elif st == "TOLAK":
                hasil.append(_notif(f"p-{p.id}", "Verifikasi belum berhasil",
                                    f"Pengajuan {p.id} tidak dapat diverifikasi. Anda dapat mengajukan ulang.",
                                    t or p.dibuat_pada, "bahaya", "riwayat"))
            else:
                hasil.append(_notif(f"p-{p.id}", "Pengajuan sedang ditinjau",
                                    f"Petugas memeriksa pengajuan {p.id}. Biasanya selesai dalam 1 hari kerja.",
                                    p.dibuat_pada, "peringatan", "riwayat"))
    else:
        k = konfigurasi_aktif(db)
        if k:
            a = ambang_dari(k)
            antrean = db.scalars(query_antrean(k)).all()
            tinggi = [h for h in antrean if prioritas(h, a) >= 0.9]
            if tinggi:
                terbaru = max(_utc(h.dibuat_pada) for h in tinggi)
                hasil.append(_notif("antrean-tinggi", f"{len(tinggi)} kasus berisiko tinggi menunggu",
                                    f"Dari {len(antrean)} kasus di antrean. Buka antrean untuk meninjau, "
                                    "urut skor risiko.", terbaru, "bahaya", "antrean"))
            baru = [h for h in antrean if h.pengajuan_id.startswith("A")]   # dari aplikasi, bukan dataset
            for h in sorted(baru, key=lambda h: h.id, reverse=True)[:5]:
                hasil.append(_notif(f"kasus-{h.id}", f"Kasus baru {h.pengajuan_id}",
                                    f"Pengajuan dari aplikasi masuk antrean (skor risiko "
                                    f"{prioritas(h, a):.2f})".replace(".", ",") + ".", h.dibuat_pada,
                                    "peringatan", "antrean"))
        for kf in db.scalars(select(Konfigurasi).where(Konfigurasi.status == "usulan")):
            if user.role == "admin":
                hasil.append(_notif(f"usulan-{kf.id}", "Usulan menunggu pengesahan",
                                    f"#{kf.id} {kf.nama}. Periksa dampaknya sebelum mengesahkan.",
                                    kf.dibuat_pada, "info", "konfigurasi"))
        for kf in db.scalars(select(Konfigurasi).where(Konfigurasi.dibuat_oleh == user.id,
                                                       Konfigurasi.status != "usulan")):
            hasil.append(_notif(f"usulan-{kf.id}-{kf.status}", "Usulan Anda disahkan" if kf.status == "aktif"
                                else "Usulan Anda diarsipkan",
                                f"#{kf.id} {kf.nama}.", kf.dibuat_pada,
                                "ok" if kf.status == "aktif" else "info", "konfigurasi"))
    # keamanan akun (semua peran)
    for e in _entri_keamanan(db, user, 40):
        if e.aksi in ("LOGIN_GAGAL", "AKUN_TERKUNCI", "LOGIN_DITOLAK_TERKUNCI"):
            hasil.append(_notif(f"a-{e.id}", "Percobaan masuk gagal" if e.aksi == "LOGIN_GAGAL"
                                else "Akun dikunci sementara",
                                "Jika ini bukan Anda, segera ganti password di halaman Keamanan.",
                                e.waktu, "bahaya", "keamanan"))
        elif e.aksi in ("PASSWORD_DIGANTI", "RESET_PASSWORD"):
            hasil.append(_notif(f"a-{e.id}", "Password diubah",
                                "Password akun Anda baru saja diubah. Jika bukan Anda, hubungi admin.",
                                e.waktu, "info", "keamanan"))
    hasil.sort(key=lambda n: _utc(n["waktu"]) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return hasil[:30]


@router.get("/data-saya", summary="Unduh salinan data pribadi (hak akses UU PDP)")
def data_saya(db: Session = Depends(get_db), user: User = Depends(pengguna_saat_ini)) -> dict:
    pengajuan = [{"id": p.id, "nik": mask_nik(p.nik_4akhir), "nama": p.nama_isian,
                  "tanggal_lahir": p.tgl_lahir_isian, "status": status_pengajuan(db, p)[0],
                  "diajukan": p.dibuat_pada.isoformat()}
                 for p in db.scalars(select(Pengajuan).where(Pengajuan.user_id == user.id))]
    audit.catat(db, "DATA_DIEKSPOR", aktor_id=user.id, entitas="user", entitas_id=user.id)
    return {"dibuat": datetime.now(timezone.utc).isoformat(),
            "catatan": ("Salinan data pribadi Anda (UU No. 27/2022 Pasal 7). NIK ditampilkan termasking; "
                        "data wajah tidak disertakan karena disimpan terenkripsi dan tidak dapat dibaca "
                        "sebagai gambar."),
            "akun": {"username": user.username, "nama_lengkap": user.nama_lengkap, "peran": user.role,
                     "dibuat_pada": user.dibuat_pada.isoformat()},
            "pengajuan": pengajuan,
            "aktivitas_keamanan": [{"aksi": e.aksi, "waktu": e.waktu.isoformat()}
                                   for e in _entri_keamanan(db, user, 100)]}
