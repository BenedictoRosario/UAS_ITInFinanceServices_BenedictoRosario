"""Beranda nasabah (Verika) — [UAS-BARU].

Satu pertanyaan dijawab di layar ini: "status verifikasi saya apa, dan apa langkah
berikutnya?" Kartu status besar di atas, satu tombol utama, lalu riwayat singkat dan
penjelasan perlindungan data.
"""
import streamlit as st

import api_client as api
from komponen import (STATUS, html, ikon, item_pengajuan, lebar_nasabah, linimasa, sapaan)

lebar_nasabah()
user = api.pengguna()
nama = (user.get("nama_lengkap") or user["username"]).split()[0].capitalize()

try:
    daftar = api.get("/pengajuan/saya")
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    if st.button("Coba lagi", icon=":material/refresh:"):
        st.rerun()
    st.stop()

terakhir = daftar[0] if daftar else None
status = terakhir["status"] if terakhir else None

html(f'<div class="dash-top"><div><div class="hdr-label">Beranda</div><h1>{sapaan()}, {nama}</h1>'
     f'<p>Pembukaan rekening digital BPR Nusantara Digital.</p></div></div>')

# ---------------------------------------------------------------- kartu status
PIL = {"SETUJU": ("badge-check", "Terverifikasi", "#47CD89", "rgba(71,205,137,.16)"),
       "TINJAU": ("clock", "Sedang ditinjau", "#FDB022", "rgba(253,176,34,.16)"),
       "TOLAK": ("x", "Belum berhasil", "#F97066", "rgba(249,112,102,.16)")}
if status is None:
    html(f"""<div class="hero"><div class="over">Status akun</div>
<h2>Verifikasi identitas Anda</h2>
<p>Satu langkah lagi sebelum rekening dibuka. Siapkan KTP; prosesnya sekitar 3 menit.</p>
<div class="prog"><span></span><span></span><span></span></div>
<div class="baris"><div>{ikon("id-card", 16)}<b>Data diri</b></div><div>{ikon("scan-face", 16)}<b>Wajah</b></div>
<div>{ikon("file-check", 16)}<b>Persetujuan</b></div></div></div>""")
else:
    ik, teks, fg, bg = PIL[status]
    judul_hero = {"SETUJU": "Identitas Anda terverifikasi", "TINJAU": "Pengajuan sedang ditinjau petugas",
                  "TOLAK": "Verifikasi belum berhasil"}[status]
    sub_hero = {"SETUJU": "Rekening tabungan Anda siap dibuka. Tidak ada dokumen lain yang perlu dikirim.",
                "TINJAU": "Biasanya selesai dalam 1 hari kerja. Anda tidak perlu melakukan apa pun.",
                "TOLAK": "Periksa kembali NIK dan nama sesuai KTP, lalu ajukan ulang."}[status]
    prog = {"SETUJU": 3, "TINJAU": 2, "TOLAK": 3}[status]
    html(f"""<div class="hero"><span class="pil" style="background:{bg};color:{fg}">{ikon(ik, 14, 2.25)}{teks}</span>
<h2>{judul_hero}</h2><p>{sub_hero}</p>
<div class="prog">{"".join(f'<span class="{"on" if i < prog else ""}"></span>' for i in range(3))}</div>
<div class="baris"><div>{ikon("receipt-text", 16)}Pengajuan <b>{terakhir["id"]}</b></div>
<div>{ikon("lock", 16)}NIK <b class="mono">{terakhir["nik_masked"]}</b></div></div></div>""")

if status in (None, "TOLAK"):
    label = "Mulai verifikasi" if status is None else "Ajukan ulang"
    if st.button(label, type="primary", icon=":material/arrow_forward:", use_container_width=True):
        st.switch_page("halaman/ajukan.py")
else:
    if st.button("Lihat detail pengajuan", type="primary", icon=":material/arrow_forward:",
                 use_container_width=True):
        st.session_state["buka_detail"] = terakhir["id"]
        st.switch_page("halaman/pengajuan_saya.py")
st.write("")

# ---------------------------------------------------------------- dua kolom
kiri, kanan = st.columns(2, gap="medium")
with kiri:
    if status == "SETUJU":
        html(f'<div class="kartu"><h3>Langkah berikutnya</h3><div class="daftar-ik teal">'
             f'<div><span class="ik">{ikon("badge-check", 18)}</span><div>Identitas terverifikasi'
             f'<small>Tidak perlu mengirim dokumen lagi.</small></div></div>'
             f'<div><span class="ik">{ikon("wallet", 18)}</span><div>Buka rekening tabungan'
             f'<small>{terakhir["langkah_berikutnya"]}</small></div></div></div></div>')
    elif status == "TINJAU":
        html(f'<div class="kartu"><h3>Perjalanan pengajuan</h3>{linimasa(terakhir["linimasa"])}</div>')
    else:
        html(f'<div class="kartu"><h3>Sebelum mulai</h3><div class="daftar-ik">'
             f'<div><span class="ik">{ikon("id-card", 18)}</span><div>KTP elektronik asli'
             f'<small>NIK dan nama ditulis persis seperti di KTP.</small></div></div>'
             f'<div><span class="ik">{ikon("sun", 18)}</span><div>Tempat terang'
             f'<small>Cahaya redup bisa membuat wajah sulit dicocokkan.</small></div></div>'
             f'<div><span class="ik">{ikon("smartphone", 18)}</span><div>Ponsel Anda sendiri'
             f'<small>Jangan memakai perangkat milik orang lain.</small></div></div></div></div>')

with kanan:
    html(f'<div class="kartu"><h3>Data Anda terlindungi</h3><div class="daftar-ik teal">'
         f'<div><span class="ik">{ikon("lock", 18)}</span><div>Terenkripsi saat disimpan'
         f'<small>NIK dan data wajah tidak tersimpan sebagai teks biasa.</small></div></div>'
         f'<div><span class="ik">{ikon("eye-off", 18)}</span><div>Selalu disamarkan'
         f'<small>Petugas hanya melihat 4 digit terakhir NIK.</small></div></div>'
         f'<div><span class="ik">{ikon("shield-check", 18)}</span><div>Dengan persetujuan Anda'
         f'<small>Diproses sesuai UU No. 27/2022 tentang Pelindungan Data Pribadi.</small></div></div>'
         f'</div></div>')

if daftar:
    isi = "".join(item_pengajuan(p) for p in daftar[:3])
    html(f'<div class="kartu"><div class="panel-hd"><h3 style="margin:0 !important">Pengajuan terakhir</h3>'
         f'<small>{len(daftar)} total</small></div>{isi}</div>')
    if len(daftar) > 3 and st.button("Lihat semua riwayat", icon=":material/history:"):
        st.switch_page("halaman/pengajuan_saya.py")
