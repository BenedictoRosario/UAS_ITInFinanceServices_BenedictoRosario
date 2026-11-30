"""Register, login, dan profil — [UAS-BARU].

Kontrol keamanan yang diterapkan:
- password bcrypt + aturan kekuatan password
- pesan login generik (tidak membocorkan apakah username terdaftar)
- penguncian akun setelah 5 kali gagal berturut-turut selama 15 menit
- register hanya membuat peran nasabah (analis/admin tidak bisa didaftarkan sendiri)
- setiap login, kegagalan, dan penguncian tercatat di jejak audit
- [UAS-BARU] lupa password: kode 6 digit acak (secrets), hanya HMAC-nya disimpan,
  berlaku 10 menit, hangus setelah 5 kali salah, sekali pakai; respons sama untuk
  username yang ada maupun tidak (tidak membocorkan akun terdaftar)
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import get_db, pengguna_saat_ini
from api.schemas import (LoginMasuk, LupaPasswordKeluar, LupaPasswordMasuk, RegisterMasuk,
                         ResetPasswordMasuk, TokenKeluar, UserKeluar)
from ekyc import audit, config
import hmac
import secrets

from ekyc.db.models import ResetPassword, User
from ekyc.security import buat_token, cek_password, hash_kode, hash_password, masalah_password

router = APIRouter(prefix="/auth", tags=["Autentikasi"])

PESAN_LOGIN_GAGAL = "Username atau password salah."


def _utc(w: datetime | None) -> datetime | None:
    """SQLite mengembalikan waktu tanpa zona; anggap UTC."""
    if w is None:
        return None
    return w if w.tzinfo else w.replace(tzinfo=timezone.utc)


@router.post("/register", response_model=UserKeluar, status_code=status.HTTP_201_CREATED,
             summary="Daftar akun nasabah baru")
def register(data: RegisterMasuk, db: Session = Depends(get_db)) -> User:
    if data.password != data.ulangi_password:
        raise HTTPException(422, "Ulangi password tidak sama.")
    masalah = masalah_password(data.password)
    if masalah:
        raise HTTPException(422,
                            "Password harus " + ", ".join(masalah) + ".")
    if db.scalar(select(User).where(User.username == data.username)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username sudah dipakai. Coba yang lain.")

    user = User(username=data.username, password_hash=hash_password(data.password),
                role="nasabah", nama_lengkap=data.nama_lengkap)
    db.add(user)
    db.commit()
    audit.catat(db, "REGISTER", aktor_id=user.id, entitas="user", entitas_id=user.id)
    return user


@router.post("/login", response_model=TokenKeluar, summary="Masuk dan dapatkan token")
def login(data: LoginMasuk, db: Session = Depends(get_db)) -> TokenKeluar:
    user = db.scalar(select(User).where(User.username == data.username))
    kini = datetime.now(timezone.utc)

    if user and _utc(user.terkunci_sampai) and _utc(user.terkunci_sampai) > kini:
        sisa = int((_utc(user.terkunci_sampai) - kini).total_seconds() // 60) + 1
        audit.catat(db, "LOGIN_DITOLAK_TERKUNCI", aktor_id=user.id, entitas="user", entitas_id=user.id)
        raise HTTPException(status.HTTP_423_LOCKED,
                            f"Akun dikunci sementara. Coba lagi dalam {sisa} menit.")

    # cek_password tetap dijalankan walau user tidak ada, agar waktu respons sama
    if not cek_password(data.password, user.password_hash if user else None) or user is None:
        if user:
            user.gagal_login += 1
            detail = {"gagal_ke": user.gagal_login}
            if user.gagal_login >= config.LOGIN_MAKS_GAGAL:
                user.terkunci_sampai = kini + timedelta(minutes=config.LOGIN_KUNCI_MENIT)
                user.gagal_login = 0
                db.commit()
                audit.catat(db, "AKUN_TERKUNCI", aktor_id=user.id, entitas="user", entitas_id=user.id,
                            detail={"menit": config.LOGIN_KUNCI_MENIT})
                raise HTTPException(status.HTTP_423_LOCKED,
                                    f"Akun dikunci sementara. Coba lagi dalam "
                                    f"{config.LOGIN_KUNCI_MENIT} menit.")
            db.commit()
            audit.catat(db, "LOGIN_GAGAL", aktor_id=user.id, entitas="user", entitas_id=user.id,
                        detail=detail)
        else:
            audit.catat(db, "LOGIN_GAGAL", detail={"username_tidak_dikenal": True})
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, PESAN_LOGIN_GAGAL)

    user.gagal_login = 0
    user.terkunci_sampai = None
    db.commit()
    audit.catat(db, "LOGIN", aktor_id=user.id, entitas="user", entitas_id=user.id)
    return TokenKeluar(access_token=buat_token(user.id, user.role),
                       user=UserKeluar.model_validate(user))


@router.get("/me", response_model=UserKeluar, summary="Profil pengguna yang sedang masuk")
def saya(user: User = Depends(pengguna_saat_ini)) -> User:
    return user


PESAN_LUPA = ("Jika username terdaftar, kode verifikasi 6 digit telah dikirim ke nomor ponsel "
              "yang terdaftar.")
PESAN_KODE_SALAH = "Kode salah atau sudah kedaluwarsa. Minta kode baru bila perlu."


@router.post("/lupa-password", response_model=LupaPasswordKeluar, status_code=202,
             summary="Minta kode reset password (sekali pakai, 10 menit)")
def lupa_password(data: LupaPasswordMasuk, db: Session = Depends(get_db)) -> LupaPasswordKeluar:
    kode = f"{secrets.randbelow(10**6):06d}"
    user = db.scalar(select(User).where(User.username == data.username))
    if user:
        # kode lama yang belum dipakai dihanguskan: hanya satu kode aktif per akun
        for lama in db.scalars(select(ResetPassword).where(ResetPassword.user_id == user.id,
                                                           ResetPassword.dipakai.is_(False))):
            lama.dipakai = True
        db.add(ResetPassword(user_id=user.id, kode_hash=hash_kode(kode),
                             kedaluwarsa=datetime.now(timezone.utc)
                             + timedelta(minutes=config.RESET_KODE_MENIT)))
        db.commit()
        audit.catat(db, "RESET_DIMINTA", aktor_id=user.id, entitas="user", entitas_id=user.id)
    else:
        audit.catat(db, "RESET_DIMINTA", detail={"username_tidak_dikenal": True})
    return LupaPasswordKeluar(pesan=PESAN_LUPA, berlaku_menit=config.RESET_KODE_MENIT,
                              kode_demo=kode if config.TAMPILKAN_KODE_DEMO else None)


@router.post("/reset-password", status_code=200, summary="Atur password baru dengan kode reset")
def reset_password(data: ResetPasswordMasuk, db: Session = Depends(get_db)) -> dict:
    if data.password != data.ulangi_password:
        raise HTTPException(422, "Ulangi password tidak sama.")
    masalah = masalah_password(data.password)
    if masalah:
        raise HTTPException(422, "Password harus " + ", ".join(masalah) + ".")

    user = db.scalar(select(User).where(User.username == data.username))
    r = None
    if user:
        r = db.scalar(select(ResetPassword).where(ResetPassword.user_id == user.id,
                                                  ResetPassword.dipakai.is_(False))
                      .order_by(ResetPassword.id.desc()))
    if r is None or _utc(r.kedaluwarsa) < datetime.now(timezone.utc):
        raise HTTPException(400, PESAN_KODE_SALAH)
    if not hmac.compare_digest(r.kode_hash, hash_kode(data.kode)):
        r.percobaan += 1
        if r.percobaan >= config.RESET_MAKS_PERCOBAAN:
            r.dipakai = True                       # hangus
        db.commit()
        audit.catat(db, "RESET_GAGAL", aktor_id=user.id, entitas="user", entitas_id=user.id,
                    detail={"percobaan": r.percobaan})
        raise HTTPException(400, PESAN_KODE_SALAH)

    r.dipakai = True
    user.password_hash = hash_password(data.password)
    user.gagal_login = 0
    user.terkunci_sampai = None                    # reset juga membuka akun yang terkunci
    db.commit()
    audit.catat(db, "RESET_PASSWORD", aktor_id=user.id, entitas="user", entitas_id=user.id)
    return {"pesan": "Password diperbarui. Silakan masuk dengan password baru."}
