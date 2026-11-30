"""Lupa password (Verika) — [UAS-BARU].

Dua langkah: minta kode -> atur password baru. Aplikasi ini offline sehingga tidak
bisa mengirim SMS/email; dalam mode demo kode ditampilkan di layar (config.
TAMPILKAN_KODE_DEMO). Pesan untuk username terdaftar dan tidak terdaftar sama.
"""
import streamlit as st

import api_client as api
from ekyc.security import masalah_password
from komponen import (PANEL_MEREK, catatan_aman, checklist_password, html, ikon, kepala_auth,
                      stepper)

S = st.session_state
info = S.get("reset_info")            # None = langkah 1

kiri, kanan = st.columns([1.1, 1], gap="large")
with kiri:
    html(PANEL_MEREK)

with kanan:
    st.write("")
    kepala_auth("Pemulihan akun", "Atur ulang password",
                "Kami kirim kode 6 digit untuk memastikan ini benar-benar Anda.")
    stepper(["Minta kode", "Password baru"], 2 if info else 1)

    if info is None:
        with st.form("form_lupa", border=False):
            username = st.text_input("Username", placeholder="mis. budi", autocomplete="username")
            minta = st.form_submit_button("Kirim kode", type="primary", use_container_width=True)
        if minta:
            if not username.strip():
                st.error("Isi username akun Anda.", icon=":material/error:")
            else:
                try:
                    S["reset_info"] = api.post("/auth/lupa-password", {"username": username.strip()})
                    S["reset_user"] = username.strip()
                    st.rerun()
                except api.ApiError as e:
                    st.error(e.pesan, icon=":material/error:")
    else:
        st.info(f"{info['pesan']} Berlaku {info['berlaku_menit']} menit.", icon=":material/sms:")
        if info.get("kode_demo"):
            k = info["kode_demo"]
            html(f'<div class="kode-demo"><span class="ik">{ikon("smartphone", 20)}</span><div>'
                 f'<small>Mode demo offline: SMS tidak dikirim, kode tampil di sini</small>'
                 f'<b>{k[:3]} {k[3:]}</b></div></div>')

        kode = st.text_input("Kode verifikasi", max_chars=6, placeholder="6 digit",
                             autocomplete="one-time-code")
        baru = st.text_input("Password baru", type="password", autocomplete="new-password")
        checklist_password(baru)
        ulangi = st.text_input("Ulangi password baru", type="password", autocomplete="new-password")

        if st.button("Simpan password baru", type="primary", use_container_width=True):
            if not (kode.isdigit() and len(kode) == 6):
                st.error("Kode berisi 6 digit angka.", icon=":material/error:")
            elif masalah_password(baru):
                st.error("Password baru belum memenuhi ketiga syarat.", icon=":material/error:")
            elif baru != ulangi:
                st.error("Ulangi password tidak sama.", icon=":material/error:")
            else:
                try:
                    hasil = api.post("/auth/reset-password", {
                        "username": S["reset_user"], "kode": kode, "password": baru,
                        "ulangi_password": ulangi})
                    S["pesan_masuk"] = hasil["pesan"]
                    S["in_user"] = S.pop("reset_user")
                    S.pop("reset_info", None)
                    st.switch_page("halaman/masuk.py")
                except api.ApiError as e:
                    st.error(e.pesan, icon=":material/error:")

        a, b = st.columns(2)
        if a.button("Kirim ulang kode", icon=":material/refresh:", use_container_width=True):
            S["reset_info"] = api.post("/auth/lupa-password", {"username": S["reset_user"]})
            st.toast("Kode baru dikirim. Kode lama tidak berlaku lagi.", icon=":material/sms:")
            st.rerun()
        if b.button("Ganti username", icon=":material/edit:", use_container_width=True):
            S.pop("reset_info", None)
            st.rerun()

    st.page_link("halaman/masuk.py", label="Kembali ke halaman masuk", icon=":material/arrow_back:")
    catatan_aman("Kode sekali pakai · berlaku 10 menit · hangus setelah 5 kali salah")
