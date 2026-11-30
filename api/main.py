"""Aplikasi FastAPI Portal e-KYC — [UAS-BARU].

Jalankan sendiri (untuk pengembangan):
    python -m api.main
lalu buka http://127.0.0.1:8000/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.routers import akun, analitik, audit, auth, konfigurasi, pengajuan, tinjauan
from ekyc import __version__, config
from ekyc.db.seed import siapkan


@asynccontextmanager
async def lifespan(app: FastAPI):
    siapkan()          # data, database, konfigurasi default, dan akun demo
    yield


app = FastAPI(
    title="Portal e-KYC Onboarding API",
    version=__version__,
    description="UAS IT in Financial Service. Seluruh data sintetis (seed 42).",
    lifespan=lifespan,
)

for r in (auth, akun, pengajuan, tinjauan, analitik, konfigurasi, audit):
    app.include_router(r.router, prefix="/api")


@app.get("/api/health", tags=["Sistem"], summary="Cek layanan hidup")
def health() -> dict:
    return {"status": "ok", "versi": __version__, "data": "sintetis", "seed": config.SEED}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api.main:app", host=config.API_HOST, port=config.API_PORT)
