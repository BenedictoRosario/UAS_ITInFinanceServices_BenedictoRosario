"""Keamanan akun (Verika, semua peran) — [UAS-BARU].

Ganti password (wajib password lama) dan riwayat aktivitas keamanan dari jejak audit.
"""
import streamlit as st

import api_client as api
from komponen import AKSI_AUDIT, checklist_password, entri_audit, html, ikon, waktu_wib
from ekyc.security import masalah_password

S = st.session_state
html('<div class="dash-top"><div><div class="hdr-label">Akun</div><h1>Keamanan</h1>'
     '<p>Kelola password dan periksa siapa yang masuk ke akun Anda.</p></div></div>')

try:
    a = api.get("/akun/aktivitas")
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    st.stop()

gagal = sum(e["aksi"] == "LOGIN_GAGAL" for e in a["entri"])
if a["terkunci_sampai"]:
    html(f'<div class="integritas rusak"><span class="ik">{ikon("lock", 22)}</span><div><b>Akun sedang dikunci</b>'
         f'<small>Sampai {waktu_wib(a["terkunci_sampai"])} karena terlalu banyak percobaan masuk gagal.</small></div></div>')
elif gagal:
    html(f'<div class="integritas netral" style="background:var(--warning-soft);border-color:#FEDF89">'
         f'<span class="ik" style="background:var(--warning);color:#FFF">{ikon("triangle-alert", 22)}</span><div>'
         f'<b>{gagal} percobaan masuk gagal tercatat</b><small>Jika itu bukan Anda, ganti password sekarang. '
         f'Akun dikunci 15 menit setelah 5 kali gagal berturut-turut.</small></div></div>')
else:
    html(f'<div class="integritas utuh"><span class="ik">{ikon("shield-check", 22)}</span><div><b>Akun aman</b>'
         f'<small>Tidak ada percobaan masuk gagal dalam riwayat terbaru.</small></div></div>')

kiri, kanan = st.columns([1, 1.15], gap="large")
with kiri:
    with st.container(border=True):
        html('<div class="panel-hd"><h3>Ganti password</h3></div>')
        lama = st.text_input("Password lama", type="password", autocomplete="current-password", key="pw_lama")
        baru = st.text_input("Password baru", type="password", autocomplete="new-password", key="pw_baru")
        checklist_password(baru)
        ulangi = st.text_input("Ulangi password baru", type="password", autocomplete="new-password",
                               key="pw_ulangi")
        if st.button("Ganti password", type="primary", icon=":material/key:", use_container_width=True):
            if not lama:
                st.error("Isi password lama.", icon=":material/error:")
            elif masalah_password(baru):
                st.error("Password baru belum memenuhi ketiga syarat.", icon=":material/error:")
            elif baru != ulangi:
                st.error("Ulangi password tidak sama.", icon=":material/error:")
            else:
                try:
                    r = api.post("/akun/ganti-password", {"password_lama": lama, "password_baru": baru,
                                                          "ulangi_password": ulangi})
                    for k in ("pw_lama", "pw_baru", "pw_ulangi"):
                        S.pop(k, None)
                    S["toast_keamanan"] = r["pesan"]
                    st.rerun()
                except api.ApiError as e:
                    st.error(e.pesan, icon=":material/error:")
        html(f'<div class="aman">{ikon("lock", 14)}Disimpan sebagai hash bcrypt · tercatat di jejak audit</div>')

with kanan:
    with st.container(border=True):
        html(f'<div class="panel-hd"><h3>Aktivitas terbaru</h3><small>{len(a["entri"])} entri dari jejak audit</small></div>')
        if a["entri"]:
            with st.container(height=430, border=False):
                html("".join(entri_audit({**e, "aktor_id": None, "entitas": None, "hash": None})
                             .replace('<div class="rinci">sistem</div>', "")
                             for e in a["entri"]))
        else:
            html(f'<div class="kosong"><div class="ik">{ikon("history", 24)}</div><b>Belum ada aktivitas</b></div>')

if pesan := S.pop("toast_keamanan", None):
    st.toast(pesan, icon=":material/check_circle:")
