"""Dependensi bersama API: sesi database, pengguna saat ini, dan RBAC — [UAS-BARU]."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ekyc.db.models import User
from ekyc.db.session import pabrik_sesi
from ekyc.security import baca_token

_bearer = HTTPBearer(auto_error=False)


def get_db() -> Iterator[Session]:
    with pabrik_sesi()() as s:
        yield s


def pengguna_saat_ini(
    kred: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    tidak_sah = HTTPException(status.HTTP_401_UNAUTHORIZED,
                              "Sesi Anda berakhir. Silakan masuk lagi.",
                              headers={"WWW-Authenticate": "Bearer"})
    if kred is None:
        raise tidak_sah
    isi = baca_token(kred.credentials)
    if not isi:
        raise tidak_sah
    user = db.get(User, int(isi["sub"]))
    if user is None:
        raise tidak_sah
    return user


def wajib_peran(*peran: str):
    """Membatasi endpoint untuk peran tertentu. Dipakai: Depends(wajib_peran("analis", "admin"))."""
    def _cek(user: User = Depends(pengguna_saat_ini)) -> User:
        if user.role not in peran:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                f"Halaman ini khusus {' atau '.join(peran)}.")
        return user
    return _cek
