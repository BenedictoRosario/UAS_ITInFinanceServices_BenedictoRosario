"""Klien HTTP dari UI ke API — [UAS-BARU].

UI tidak pernah membuka database secara langsung. Semua aksi lewat API agar
otentikasi, RBAC, dan audit hanya diterapkan di satu tempat.
"""
from __future__ import annotations

import httpx
import streamlit as st

from ekyc.config import API_URL


class ApiError(Exception):
    def __init__(self, status: int, pesan: str):
        super().__init__(pesan)
        self.status = status
        self.pesan = pesan


def _pesan_error(r: httpx.Response) -> str:
    try:
        detail = r.json().get("detail")
    except ValueError:
        return f"Terjadi kesalahan ({r.status_code})."
    if isinstance(detail, list):          # error validasi Pydantic
        return "Data belum lengkap atau formatnya salah: " + "; ".join(
            str(d.get("loc", [""])[-1]) + " " + d.get("msg", "") for d in detail)
    return str(detail)


def panggil(metode: str, path: str, **kwargs):
    """Memanggil API dengan token sesi. Sesi habis (401) -> kembali ke halaman masuk."""
    headers = kwargs.pop("headers", {})
    token = st.session_state.get("token")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        r = httpx.request(metode, f"{API_URL}{path}", headers=headers, timeout=30, **kwargs)
    except httpx.HTTPError:
        raise ApiError(0, "Layanan verifikasi tidak merespons. Pastikan server API berjalan, "
                          "lalu coba lagi.") from None
    if r.status_code == 401 and token:
        keluar(pesan="Sesi Anda berakhir. Silakan masuk lagi.")
    if r.status_code >= 400:
        raise ApiError(r.status_code, _pesan_error(r))
    if r.headers.get("content-type", "").startswith("application/json"):
        return r.json()
    return r.content


def get(path: str, **params):
    return panggil("GET", path, params=params or None)


def post(path: str, data: dict | None = None):
    return panggil("POST", path, json=data or {})


def patch(path: str, data: dict | None = None):
    return panggil("PATCH", path, json=data or {})


def masuk(username: str, password: str) -> dict:
    hasil = panggil("POST", "/auth/login", json={"username": username, "password": password})
    st.session_state["token"] = hasil["access_token"]
    st.session_state["user"] = hasil["user"]
    return hasil["user"]


def keluar(pesan: str | None = None) -> None:
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    if pesan:
        st.session_state["pesan_masuk"] = pesan
    st.rerun()


def pengguna() -> dict | None:
    return st.session_state.get("user")
