"""Riwayat & detail pengajuan nasabah (Verika) — [UAS-BARU].

Daftar dengan filter status; detail dibuka sebagai dialog berisi linimasa dan langkah
berikutnya. Nasabah tidak pernah melihat skor atau catatan internal petugas.
"""
import streamlit as st

import api_client as api
from komponen import (STATUS, STATUS_NASABAH, badge, html, ikon, item_pengajuan, lebar_nasabah,
                      linimasa, waktu_wib)

S = st.session_state
lebar_nasabah()
html('<div class="dash-top"><div><div class="hdr-label">Riwayat</div><h1>Pengajuan saya</h1>'
     '<p>Status setiap verifikasi identitas yang pernah Anda ajukan.</p></div></div>')

try:
    daftar = api.get("/pengajuan/saya")
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    if st.button("Coba lagi", icon=":material/refresh:"):
        st.rerun()
    st.stop()


@st.dialog("Detail pengajuan", width="medium")
def detail(p: dict) -> None:
    html(f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">'
         f'<div><div class="hdr-label">{p["id"]}</div><b style="font-size:18px">'
         f'{STATUS_NASABAH[p["status"]]}</b></div>{badge(p["status"], STATUS_NASABAH[p["status"]])}</div>')
    html(f'<dl class="ringkas" style="margin-top:16px"><dt>Nama</dt><dd>{p["nama"]}</dd>'
         f'<dt>NIK</dt><dd class="mono">{p["nik_masked"]}</dd>'
         f'<dt>Diajukan</dt><dd>{waktu_wib(p["dibuat_pada"])}</dd>'
         f'<dt>Diputuskan oleh</dt><dd>{"Petugas kepatuhan" if p["diputuskan_oleh"] == "analis" else "Sistem otomatis" if p["status"] != "TINJAU" else "—"}</dd></dl>')
    st.divider()
    html(linimasa(p["linimasa"]))
    html(f'<div class="lanjut"><span class="ik">{ikon("info", 18)}</span><div><b>Langkah berikutnya</b><br>'
         f'{p["langkah_berikutnya"]}</div></div>')
    if p["status"] == "TOLAK":
        st.write("")
        if st.button("Ajukan ulang", type="primary", use_container_width=True):
            st.switch_page("halaman/ajukan.py")


if not daftar:
    html(f'<div class="kartu kosong"><div class="ik">{ikon("receipt-text", 24)}</div>'
         f'<b>Belum ada pengajuan</b>Mulai verifikasi identitas untuk membuka rekening.</div>')
    if st.button("Mulai verifikasi", type="primary", icon=":material/arrow_forward:"):
        st.switch_page("halaman/ajukan.py")
    st.stop()

# ---------------------------------------------------------------- filter
jumlah = {k: sum(p["status"] == k for p in daftar) for k in STATUS}
pilihan = {"Semua": f"Semua · {len(daftar)}", "SETUJU": f"Disetujui · {jumlah['SETUJU']}",
           "TINJAU": f"Ditinjau · {jumlah['TINJAU']}", "TOLAK": f"Ditolak · {jumlah['TOLAK']}"}
a, b = st.columns([4, 1], vertical_alignment="center")
with a:
    f = st.segmented_control("Filter status", list(pilihan), format_func=pilihan.get,
                             default="Semua", label_visibility="collapsed", key="filter_riwayat")
with b:
    if st.button("Muat ulang", icon=":material/refresh:", use_container_width=True):
        st.rerun()
tampil = [p for p in daftar if f in (None, "Semua") or p["status"] == f]

if not tampil:
    html(f'<div class="kartu kosong"><div class="ik">{ikon("file-search", 24)}</div>'
         f'<b>Tidak ada pengajuan {pilihan[f].split(" ·")[0].lower()}</b>Pilih filter lain.</div>')

for p in tampil:
    with st.container(border=True):
        k1, k2 = st.columns([5, 1.3], vertical_alignment="center")
        k1.markdown(item_pengajuan(p).replace('class="pgj"', 'class="pgj" style="border:none;padding:0"'),
                    unsafe_allow_html=True)
        if k2.button("Detail", key=f"d_{p['id']}", use_container_width=True):
            detail(p)

# dibuka dari tombol "Lihat detail pengajuan" di beranda
if (buka := S.pop("buka_detail", None)) and (p := next((x for x in daftar if x["id"] == buka), None)):
    detail(p)
