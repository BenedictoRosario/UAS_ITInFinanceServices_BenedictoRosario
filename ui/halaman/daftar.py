"""Halaman daftar akun nasabah (Verika) — [UAS-BARU].

NIK sengaja TIDAK diminta di sini (minimisasi data, UU PDP): NIK baru diminta
saat e-KYC, setelah ada persetujuan pemrosesan data.
"""
import re

import streamlit as st

import api_client as api
from ekyc.security import masalah_password
from komponen import PANEL_MEREK, catatan_aman, checklist_password, html, kepala_auth

kiri, kanan = st.columns([1.1, 1], gap="large")
with kiri:
    html(PANEL_MEREK)

with kanan:
    st.write("")
    kepala_auth("Akun nasabah baru", "Buat akun Anda",
                "Butuh satu menit. NIK baru diminta saat verifikasi e-KYC, setelah Anda "
                "menyetujui pemrosesan data.")

    nama = st.text_input("Nama lengkap", placeholder="Siti Nurhaliza", autocomplete="name")
    username = st.text_input("Username", placeholder="siti.nurhaliza", autocomplete="username",
                             help="3–30 karakter: huruf kecil, angka, titik, atau garis bawah.")
    password = st.text_input("Password", type="password", autocomplete="new-password")
    checklist_password(password)
    ulangi = st.text_input("Ulangi password", type="password", autocomplete="new-password")
    if ulangi and password and ulangi != password:
        st.caption(":red[Ulangi password belum sama.]")

    if st.button("Buat akun", type="primary", use_container_width=True):
        if not re.fullmatch(r"[a-z0-9_.]{3,30}", username or ""):
            st.error("Username 3–30 karakter: huruf kecil, angka, titik, atau garis bawah.",
                     icon=":material/error:")
        elif masalah_password(password):
            st.error("Password belum memenuhi ketiga syarat di atas.", icon=":material/error:")
        elif password != ulangi:
            st.error("Ulangi password tidak sama.", icon=":material/error:")
        else:
            try:
                with st.spinner("Membuat akun…"):
                    api.post("/auth/register", {"username": username, "password": password,
                                                "ulangi_password": ulangi,
                                                "nama_lengkap": nama.strip() or None})
                st.session_state["pesan_masuk"] = f"Akun {username} dibuat. Masuk untuk mulai verifikasi."
                st.session_state["in_user"] = username
                st.switch_page("halaman/masuk.py")
            except api.ApiError as e:
                st.error(e.pesan, icon=":material/error:")

    st.page_link("halaman/masuk.py", label="Sudah punya akun? Masuk", icon=":material/login:")
    catatan_aman()
