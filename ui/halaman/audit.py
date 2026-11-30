"""Jejak audit (Verika) — [UAS-BARU].

Kartu integritas (admin) menunjukkan apakah rantai hash utuh. Entri ditampilkan
sebagai linimasa berbahasa manusia (default) atau tabel mentah. Ekspor CSV juga
tercatat sebagai aksi audit.
"""
import json

import pandas as pd
import streamlit as st

import api_client as api
from komponen import AKSI_AUDIT, entri_audit, html, ikon, ribuan, waktu_wib

S = st.session_state
html('<div class="dash-top"><div><div class="hdr-label">Kepatuhan</div><h1>Jejak audit</h1>'
     '<p>Setiap login, keputusan, dan perubahan kebijakan tercatat dan saling terkunci dengan hash '
     'SHA-256: mengubah satu entri merusak semua entri sesudahnya.</p></div></div>')

peran = api.pengguna()["role"]
if peran == "admin":
    try:
        v = api.get("/audit/verifikasi")
        if v["utuh"]:
            html(f'<div class="integritas utuh"><span class="ik">{ikon("shield-check", 22)}</span><div>'
                 f'<b>Rantai audit utuh</b><small>{ribuan(v["jumlah_entri"])} entri diverifikasi ulang '
                 f'barusan: setiap hash cocok dengan isi entri dan hash entri sebelumnya.</small></div></div>')
        else:
            html(f'<div class="integritas rusak"><span class="ik">{ikon("triangle-alert", 22)}</span><div>'
                 f'<b>Rantai audit rusak mulai entri #{v["rusak_mulai_id"]}</b><small>Ada entri yang diubah '
                 f'di luar aplikasi. Laporkan ke tim keamanan sebelum melanjutkan.</small></div></div>')
    except api.ApiError as e:
        st.error(e.pesan, icon=":material/error:")
else:
    html(f'<div class="integritas netral"><span class="ik">{ikon("lock", 22)}</span><div>'
         f'<b>Verifikasi integritas khusus admin</b><small>Analis dapat membaca dan mengekspor jejak, '
         f'tetapi pemeriksaan rantai hash dijalankan admin.</small></div></div>')

# ---------------------------------------------------------------- filter
AKSI = ["semua", *AKSI_AUDIT]
a, b, c, d = st.columns([2, 1.3, 1.3, 1.6], vertical_alignment="bottom")
aksi = a.selectbox("Jenis aksi", AKSI,
                   format_func=lambda x: "Semua aksi" if x == "semua" else AKSI_AUDIT[x][0])
batas = b.selectbox("Tampilkan", [50, 200, 1000], format_func=lambda x: f"{x} terbaru")
tampilan = c.segmented_control("Tampilan", ["Linimasa", "Tabel"], default="Linimasa",
                               key="tampilan_audit") or "Linimasa"
with d:
    if "csv_audit" in S:
        st.download_button("Unduh jejak_audit.csv", S["csv_audit"], file_name="jejak_audit.csv",
                           mime="text/csv", type="primary", use_container_width=True,
                           icon=":material/download:")
    elif st.button("Siapkan CSV", icon=":material/download:", use_container_width=True,
                   help="Ekspor juga tercatat sebagai entri audit."):
        try:
            S["csv_audit"] = api.get("/audit/ekspor")
            st.rerun()
        except api.ApiError as e:
            st.error(e.pesan, icon=":material/error:")

try:
    entri = api.get("/audit", batas=batas, **({} if aksi == "semua" else {"aksi": aksi}))
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    st.stop()

if not entri:
    html(f'<div class="kartu kosong"><div class="ik">{ikon("history", 24)}</div>'
         f'<b>Belum ada entri</b>Belum ada aktivitas untuk jenis aksi ini.</div>')
    st.stop()

if tampilan == "Linimasa":
    with st.container(border=True, height=620):
        html("".join(entri_audit(e) for e in entri))
else:
    df = pd.DataFrame(entri)
    df["waktu"] = df["waktu"].map(waktu_wib)
    df["aksi"] = df["aksi"].map(lambda x: AKSI_AUDIT.get(x, (x,))[0])
    df["detail"] = df["detail"].map(lambda x: ", ".join(f"{k}={v}" for k, v in json.loads(x).items())
                                    if isinstance(x, str) and x else "")
    df["hash"] = df["hash"].map(lambda h: (h or "")[:16])
    st.dataframe(df[["id", "waktu", "aktor_id", "aksi", "entitas", "entitas_id", "detail", "hash"]],
                 hide_index=True, use_container_width=True, height=620,
                 column_config={"id": "#", "waktu": "Waktu", "aktor_id": "Aktor", "aksi": "Aksi",
                                "entitas": "Entitas", "entitas_id": "ID entitas", "detail": "Detail",
                                "hash": "Hash (16 karakter awal)"})
html(f'<div class="aman">{ikon("eye-off", 14)}{len(entri)} entri ditampilkan · detail audit tidak pernah '
     f'memuat NIK utuh · waktu dalam WIB</div>')
