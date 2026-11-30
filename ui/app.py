"""Titik masuk UI Streamlit Portal e-KYC — [UAS-BARU].

Navigasi berbasis peran: sidebar hanya menampilkan halaman yang boleh dibuka
peran tersebut. API tetap menolak akses yang tidak berhak (403), jadi
keamanan tidak bergantung pada menu yang disembunyikan.

Dijalankan oleh run.py, atau manual: streamlit run ui/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "ui"))

import streamlit as st  # noqa: E402

import api_client as api  # noqa: E402
import komponen  # noqa: E402


def _muat_ulang_bila_berubah(modul):
    """Streamlit hanya menjalankan ulang halaman, bukan modul yang diimpor. Bila file
    modul berubah saat server berjalan, muat ulang agar halaman tidak memakai versi
    lama dari memori (penyebab ImportError setelah pembaruan kode)."""
    import importlib
    waktu = Path(modul.__file__).stat().st_mtime
    if getattr(modul, "_WAKTU_FILE", waktu) != waktu:
        modul = importlib.reload(modul)
    modul._WAKTU_FILE = waktu
    return modul


komponen = _muat_ulang_bila_berubah(komponen)
api = _muat_ulang_bila_berubah(api)
from komponen import banner_data, gaya_global, notif_belum_dibaca, splash  # noqa: E402

ASET = AKAR / "ui" / "aset"
st.set_page_config(page_title="Verika · Portal e-KYC", page_icon=str(ASET / "ikon.svg"), layout="wide")
gaya_global()
if not st.session_state.get("splash_tampil"):      # splash sekali per sesi browser
    st.session_state["splash_tampil"] = True
    splash()

H = AKAR / "ui" / "halaman"
NAMA_PERAN = {"nasabah": "Nasabah", "analis": "Analis kepatuhan", "admin": "Admin"}

user = api.pengguna()

if user is None:
    halaman = st.navigation([
        st.Page(H / "masuk.py", title="Masuk", icon=":material/login:", default=True),
        st.Page(H / "daftar.py", title="Daftar", icon=":material/person_add:"),
        st.Page(H / "lupa_password.py", title="Lupa password", icon=":material/lock_reset:"),
    ], position="hidden")
else:
    peran = user["role"]
    if peran == "nasabah":
        menu = {"Nasabah": [
            st.Page(H / "beranda.py", title="Beranda", icon=":material/home:", default=True),
            st.Page(H / "ajukan.py", title="Verifikasi e-KYC", icon=":material/badge:"),
            st.Page(H / "pengajuan_saya.py", title="Riwayat pengajuan", icon=":material/receipt_long:"),
        ]}
    else:
        menu = {"Analis": [
            st.Page(H / "dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True),
            st.Page(H / "antrean.py", title="Antrean tinjauan", icon=":material/fact_check:"),
            st.Page(H / "simulator.py", title="Simulator ambang", icon=":material/tune:"),
            st.Page(H / "perbandingan.py", title="Perbandingan model", icon=":material/compare_arrows:"),
            st.Page(H / "audit.py", title="Jejak audit", icon=":material/shield_lock:"),
        ]}
        if peran == "admin":
            menu["Admin"] = [st.Page(H / "konfigurasi.py", title="Konfigurasi & pengesahan",
                                     icon=":material/approval:")]
    belum = len(notif_belum_dibaca())
    menu["Akun"] = [
        st.Page(H / "notifikasi.py", title=f"Notifikasi · {belum}" if belum else "Notifikasi",
                icon=":material/notifications:", url_path="notifikasi"),
        st.Page(H / "profil.py", title="Profil", icon=":material/person:"),
        st.Page(H / "keamanan.py", title="Keamanan", icon=":material/lock:"),
        st.Page(H / "pengaturan.py", title="Pengaturan", icon=":material/settings:"),
    ]
    halaman = st.navigation(menu)

    st.logo(str(ASET / "logo.svg"), icon_image=str(ASET / "ikon.svg"), size="large")
    with st.sidebar:
        st.divider()
        nama = user.get("nama_lengkap") or user["username"]
        inisial = "".join(b[0] for b in nama.split()[:2]).upper()
        st.markdown(f'<div class="side-user"><div class="side-avatar">{inisial}</div>'
                    f'<div><div class="side-nama">{nama}</div>'
                    f'<div class="side-peran">{NAMA_PERAN[peran]}</div></div></div>',
                    unsafe_allow_html=True)
        if st.button("Keluar", icon=":material/logout:", use_container_width=True):
            api.keluar()
    if st.session_state.get("pref_label", True):
        banner_data()

halaman.run()
