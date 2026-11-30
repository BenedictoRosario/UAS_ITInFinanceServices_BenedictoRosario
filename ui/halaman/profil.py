"""Profil (Verika, semua peran) — [UAS-BARU]."""
import streamlit as st

import api_client as api
from komponen import html, ikon, inisial, stat, waktu_wib

S = st.session_state
NAMA_PERAN = {"nasabah": "Nasabah", "analis": "Analis kepatuhan", "admin": "Admin"}

try:
    p = api.get("/akun/profil")
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    st.stop()

if pesan := S.pop("toast_profil", None):
    st.toast(pesan, icon=":material/check_circle:")

nama = p["nama_lengkap"] or p["username"]
login = f'{ikon("clock", 14)}Masuk sebelumnya {waktu_wib(p["login_sebelumnya"])}' if p["login_sebelumnya"] else ""
html(f"""<div class="dash-top" style="margin-bottom:12px"><div><div class="hdr-label">Akun</div><h1>Profil</h1></div></div>
<div class="profil-hero"><div class="av">{inisial(nama)}</div><div>
  <h2>{nama}</h2>
  <div class="meta"><span>{ikon("user", 14)}@{p['username']}</span>
    <span>{ikon("badge-check", 14)}{NAMA_PERAN[p['role']]}</span>
    <span>{ikon("history", 14)}Bergabung {waktu_wib(p['dibuat_pada']).rsplit(',', 1)[0]}</span>
    <span>{login}</span></div></div></div>""")

s = p["statistik"]
STATUS = {"SETUJU": "Terverifikasi", "TINJAU": "Ditinjau", "TOLAK": "Belum berhasil", None: "Belum ada"}
if p["role"] == "nasabah":
    kartu = [stat("Pengajuan e-KYC", str(s["pengajuan"]), "receipt-text"),
             stat("Disetujui", str(s["disetujui"]), "badge-check", "",
                  "background:var(--success-soft);color:var(--success)"),
             stat("Status terakhir", STATUS[s["status_terakhir"]], "scan-face")]
else:
    kartu = [stat("Keputusan tinjauan", str(s["keputusan"]), "user-check", "<span>kasus yang Anda putuskan</span>"),
             stat("Usulan konfigurasi", str(s["usulan"]), "sliders-horizontal", "<span>dibuat Anda</span>"),
             stat("Pengesahan", str(s["disahkan"]), "badge-check", "<span>usulan yang Anda sahkan</span>",
                  "background:var(--success-soft);color:var(--success)")]
html('<div class="stat-grid" style="grid-template-columns:repeat(3,minmax(0,1fr))">' + "".join(kartu) + "</div>")

with st.container(border=True):
    html('<div class="panel-hd"><h3>Ubah data akun</h3><small>username dan peran tidak dapat diubah</small></div>')
    with st.form("form_profil", border=False):
        baru = st.text_input("Nama lengkap", value=p["nama_lengkap"] or "", max_chars=100)
        st.text_input("Username", value=p["username"], disabled=True)
        simpan = st.form_submit_button("Simpan perubahan", type="primary", icon=":material/save:")
    if simpan:
        if len(baru.strip()) < 2:
            st.error("Nama lengkap minimal 2 karakter.", icon=":material/error:")
        elif baru.strip() == (p["nama_lengkap"] or ""):
            st.info("Tidak ada perubahan.", icon=":material/info:")
        else:
            try:
                r = api.patch("/akun/profil", {"nama_lengkap": baru.strip()})
                S["user"] = {**S["user"], "nama_lengkap": r["nama_lengkap"]}
                S["toast_profil"] = "Profil diperbarui."
                st.rerun()
            except api.ApiError as e:
                st.error(e.pesan, icon=":material/error:")
