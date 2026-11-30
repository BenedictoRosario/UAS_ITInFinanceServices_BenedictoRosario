"""Notifikasi (Verika, semua peran) — [UAS-BARU].

Dihitung dari data yang ada (status pengajuan, antrean berisiko tinggi, usulan
konfigurasi, kejadian keamanan akun). Tanda "dibaca" disimpan per sesi browser.
"""
import streamlit as st

import api_client as api
from komponen import TUJUAN_HALAMAN, html, ikon, item_notif

S = st.session_state
dibaca = S.setdefault("notif_dibaca", set())
try:
    semua = api.get("/akun/notifikasi")
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    st.stop()
belum = [n for n in semua if n["id"] not in dibaca]

kiri, kanan = st.columns([3, 1.2], vertical_alignment="bottom")
with kiri:
    html(f'<div class="dash-top" style="margin-bottom:8px"><div><div class="hdr-label">Akun</div>'
         f'<h1>Notifikasi</h1><p>{len(belum)} belum dibaca dari {len(semua)} pemberitahuan.</p></div></div>')
with kanan:
    if st.button("Tandai semua dibaca", icon=":material/done_all:", use_container_width=True,
                 disabled=not belum):
        dibaca.update(n["id"] for n in semua)
        st.rerun()

filter_ = st.segmented_control("Filter", ["Semua", "Belum dibaca", "Penting"], default="Semua",
                               label_visibility="collapsed", key="filter_notif") or "Semua"
tampil = [n for n in semua if filter_ == "Semua" or (filter_ == "Belum dibaca" and n["id"] not in dibaca)
          or (filter_ == "Penting" and n["tingkat"] == "bahaya")]

if not tampil:
    html(f'<div class="kartu kosong"><div class="ik">{ikon("bell", 24)}</div><b>Tidak ada notifikasi</b>'
         f'{"Semua sudah dibaca." if semua else "Pemberitahuan penting akan muncul di sini."}</div>')
    st.stop()

for n in tampil:
    with st.container(border=True):
        a, b = st.columns([6, 1], vertical_alignment="center")
        a.markdown(item_notif(n, n["id"] not in dibaca).replace('class="notif', 'style="border:none;padding:0" class="notif'),
                   unsafe_allow_html=True)
        tujuan = TUJUAN_HALAMAN.get(n["tujuan"])
        boleh = tujuan and not (n["tujuan"] == "konfigurasi" and api.pengguna()["role"] != "admin")
        if boleh and b.button("Buka", key=f"buka_{n['id']}", use_container_width=True):
            dibaca.add(n["id"])
            st.switch_page(tujuan)
