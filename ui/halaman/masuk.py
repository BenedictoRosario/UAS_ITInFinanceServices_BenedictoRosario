"""Halaman masuk (Verika) — [UAS-BARU].

Panel merek di kiri (desktop), form di kanan. Tombol akun demo mengisi kolom lewat
callback (nilai widget ber-key harus ditulis sebelum widget dibuat). Pesan login
selalu generik; akun terkunci ditampilkan sebagai peringatan terpisah (423).
"""
import streamlit as st

import api_client as api
from komponen import PANEL_MEREK, catatan_aman, html, kepala_auth

S = st.session_state
DEMO = {"Analis": ("rina", "Analis123"), "Admin": ("admin", "Admin1234"), "Nasabah": ("budi", "Nasabah123")}


def isi_demo(peran: str) -> None:
    S["in_user"], S["in_pass"] = DEMO[peran]


kiri, kanan = st.columns([1.1, 1], gap="large")
with kiri:
    html(PANEL_MEREK)
    html('<div class="merek-catatan" style="color:var(--text-3);font-size:12px;margin-top:8px">'
         '*Pada data uji sintetis, dibanding aturan praktikum. Rincian di laporan.</div>')

with kanan:
    st.write("")
    kepala_auth("Portal e-KYC", "Selamat datang kembali",
                "Masuk untuk melanjutkan verifikasi atau meninjau pengajuan.")
    if pesan := S.pop("pesan_masuk", None):
        st.success(pesan, icon=":material/check_circle:")

    with st.form("form_masuk", border=False):
        username = st.text_input("Username", placeholder="mis. budi", key="in_user",
                                 autocomplete="username")
        password = st.text_input("Password", type="password", key="in_pass",
                                 autocomplete="current-password")
        kirim = st.form_submit_button("Masuk", type="primary", use_container_width=True)

    if kirim:
        if not username or not password:
            st.error("Isi username dan password.", icon=":material/error:")
        else:
            try:
                with st.spinner("Memeriksa…"):
                    api.masuk(username.strip(), password)
                st.rerun()
            except api.ApiError as e:
                if e.status == 423:
                    st.warning(e.pesan, icon=":material/lock_clock:")
                else:
                    st.error(e.pesan, icon=":material/error:")

    a, b = st.columns(2)
    a.page_link("halaman/daftar.py", label="Buat akun nasabah", icon=":material/person_add:")
    b.page_link("halaman/lupa_password.py", label="Lupa password?", icon=":material/lock_reset:")

    html('<div class="pemisah">atau isi dengan akun demo</div>')
    c = st.columns(3)
    for kol, peran in zip(c, DEMO):
        kol.button(peran, on_click=isi_demo, args=(peran,), use_container_width=True,
                   key=f"demo_{peran}", help=f"Isi kolom dengan akun {peran.lower()} demo")
    catatan_aman()
