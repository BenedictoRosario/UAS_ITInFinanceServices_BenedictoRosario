"""Pengaturan (Verika, semua peran) — [UAS-BARU].

Preferensi tampilan (per sesi) dan privasi & data: unduh salinan data pribadi
(hak akses UU PDP), dengan penjelasan penyimpanan yang jujur.
"""
import json

import streamlit as st

import api_client as api
from komponen import html, ikon

S = st.session_state
html('<div class="dash-top"><div><div class="hdr-label">Akun</div><h1>Pengaturan</h1>'
     '<p>Preferensi tampilan serta privasi dan data pribadi Anda.</p></div></div>')

kiri, kanan = st.columns(2, gap="large")
with kiri:
    with st.container(border=True):
        html('<div class="panel-hd"><h3>Preferensi</h3><small>berlaku di sesi browser ini</small></div>')
        st.toggle("Tampilkan label “Data sintetis” di setiap halaman", value=S.get("pref_label", True),
                  key="_toggle_label", on_change=lambda: S.update(pref_label=S["_toggle_label"]),
                  help="Disarankan tetap aktif saat demo agar penonton tahu datanya bukan data asli.")
        st.selectbox("Bahasa", ["Bahasa Indonesia"], disabled=True,
                     help="Versi ini hanya tersedia dalam Bahasa Indonesia.")
        st.selectbox("Zona waktu", ["WIB (UTC+7)"], disabled=True,
                     help="Semua waktu ditampilkan dalam WIB; database menyimpan UTC.")
        st.caption("Tema mengikuti design system Verika (terang). Tema gelap sudah disiapkan di token "
                   "design system untuk versi berikutnya.")

with kanan:
    with st.container(border=True):
        html('<div class="panel-hd"><h3>Privasi dan data</h3><small>UU No. 27/2022</small></div>')
        html(f'<div class="daftar-ik teal">'
             f'<div><span class="ik">{ikon("lock", 18)}</span><div>Data sensitif terenkripsi'
             f'<small>NIK dan data wajah disimpan terenkripsi (Fernet); pencarian memakai hash HMAC.</small></div></div>'
             f'<div><span class="ik">{ikon("eye-off", 18)}</span><div>Minimisasi tampilan'
             f'<small>Petugas hanya melihat 4 digit terakhir NIK; nasabah tidak melihat skor internal.</small></div></div>'
             f'<div><span class="ik">{ikon("file-check", 18)}</span><div>Hak akses atas data'
             f'<small>Unduh salinan data pribadi Anda kapan saja (Pasal 7). Unduhan tercatat di jejak audit.</small>'
             f'</div></div></div>')
        st.write("")
        if "data_saya" in S:
            st.download_button("Unduh data_saya.json", json.dumps(S["data_saya"], indent=2, ensure_ascii=False),
                               file_name="data_saya.json", mime="application/json", type="primary",
                               icon=":material/download:", use_container_width=True)
        elif st.button("Siapkan salinan data saya", icon=":material/download:", use_container_width=True):
            try:
                S["data_saya"] = api.get("/akun/data-saya")
                st.rerun()
            except api.ApiError as e:
                st.error(e.pesan, icon=":material/error:")
        st.caption("Permintaan penghapusan data diajukan ke petugas pelindungan data bank, karena bank wajib "
                   "menyimpan data KYC paling singkat 5 tahun sejak hubungan usaha berakhir (POJK APU-PPT).")
