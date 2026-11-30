"""Koneksi database — [UAS-BARU].

Default SQLite (satu file, tanpa server). Untuk deploy cukup ganti DATABASE_URL,
misalnya ke PostgreSQL, tanpa mengubah kode lain.
"""
from __future__ import annotations

from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ekyc.config import muat_pengaturan
from ekyc.db.models import Base


def buat_engine(url: str) -> Engine:
    args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=args)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _aktifkan_fk(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")   # SQLite mematikan FK secara default
    return engine


@lru_cache(maxsize=1)
def engine_utama() -> Engine:
    return buat_engine(muat_pengaturan().database_url)


def buat_tabel(engine: Engine | None = None) -> None:
    Base.metadata.create_all(engine or engine_utama())


def pabrik_sesi(engine: Engine | None = None) -> sessionmaker[Session]:
    return sessionmaker(bind=engine or engine_utama(), expire_on_commit=False)
