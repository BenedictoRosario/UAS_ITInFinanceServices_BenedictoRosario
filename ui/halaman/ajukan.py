"""Ajukan e-KYC (nasabah): tiga langkah lalu hasil — [UAS-BARU].

1. Data diri  2. Verifikasi wajah (profil uji)  3. Persetujuan UU PDP  -> hasil
Nasabah hanya melihat status dan pesan awam, tidak pernah skor per lapisan.
"""
from datetime import date

import streamlit as st

import api_client as api
from ekyc.nik import struktur_nik_valid
from ekyc.security import mask_nik
from komponen import STATUS_NASABAH, html, ikon, kartu_hasil, lebar_nasabah, linimasa, stepper

S = st.session_state
S.setdefault("langkah", 1)
S.setdefault("form", {"nik": "", "nama": "", "tgl_lahir": date(1990, 1, 1), "profil": None})
F = S["form"]

LANGKAH = ["Data diri", "Verifikasi wajah", "Persetujuan"]


def mulai_ulang() -> None:
    for k in ("in_nik", "in_nama", "in_tgl"):
        S.pop(k, None)
    S["langkah"] = 1
    S["form"] = {"nik": "", "nama": "", "tgl_lahir": date(1990, 1, 1), "profil": None}
    S.pop("hasil", None)


lebar_nasabah()
html('<div class="dash-top"><div><div class="hdr-label">Verifikasi e-KYC</div><h1>Verifikasi identitas</h1>'
     '<p>Tiga langkah singkat untuk membuka rekening secara digital.</p></div></div>')

# ---------------------------------------------------------------- hasil
if "hasil" in S:
    h = S["hasil"]
    kartu_hasil(h["status"], STATUS_NASABAH[h["status"]], h["pesan"],
                f"Nomor pengajuan {h['id']} · NIK {h['nik_masked']}")
    st.write("")
    with st.container(border=True):
        html('<div class="panel-hd"><h3>Perjalanan pengajuan</h3></div>' + linimasa(h["linimasa"])
             + f'<div class="lanjut"><span class="ik">{ikon("info", 18)}</span><div><b>Langkah berikutnya</b>'
               f'<br>{h["langkah_berikutnya"]}</div></div>')
    a, b = st.columns(2)
    if a.button("Ke beranda", type="primary", use_container_width=True, icon=":material/home:"):
        mulai_ulang()
        st.switch_page("halaman/beranda.py")
        mulai_ulang()
        st.switch_page("halaman/pengajuan_saya.py")
    if b.button("Ajukan lagi", use_container_width=True, icon=":material/refresh:"):
        mulai_ulang()
        st.rerun()
    st.stop()

stepper(LANGKAH, S["langkah"])
st.write("")

# ---------------------------------------------------------------- langkah 1
def isi_contoh() -> None:
    """Callback tombol: mengisi kolom SEBELUM kolomnya digambar ulang.

    Nilai ditulis langsung ke session_state milik widget (in_nik, in_nama, in_tgl).
    Mengubah parameter value= tidak cukup, karena browser menyimpan nilai widget
    ber-key dan akan menimpanya kembali.
    """
    try:
        c = api.get("/demo/identitas-contoh")
    except api.ApiError as e:
        S["error_contoh"] = e.pesan
        return
    S["in_nik"], S["in_nama"] = c["nik"], c["nama"]
    S["in_tgl"] = date.fromisoformat(c["tgl_lahir"])


if S["langkah"] == 1:
    # Nilai awal kolom diambil dari form tersimpan (mis. saat kembali dari langkah 2)
    S.setdefault("in_nik", F["nik"])
    S.setdefault("in_nama", F["nama"])
    S.setdefault("in_tgl", F["tgl_lahir"])

    with st.container(border=True):
        st.subheader("Data diri sesuai KTP")
        st.caption("Tulis persis seperti di KTP elektronik Anda.")
        st.button("Isi identitas contoh (demo)", icon=":material/auto_fix_high:",
                  on_click=isi_contoh,
                  help="Mengambil penduduk sintetis yang belum pernah mengajukan.")
        if err := S.pop("error_contoh", None):
            st.error(err)

        nik = st.text_input("NIK (16 digit)", max_chars=16, key="in_nik")
        if nik and not (nik.isdigit() and len(nik) == 16):
            st.caption(":red[NIK harus 16 digit angka.]")
        elif nik and not struktur_nik_valid(nik):
            st.caption(":orange[Struktur NIK tampak tidak biasa. Periksa kembali sesuai KTP.]")
        nama = st.text_input("Nama sesuai KTP", key="in_nama")
        tgl = st.date_input("Tanggal lahir", min_value=date(1940, 1, 1),
                            max_value=date.today(), format="DD/MM/YYYY", key="in_tgl")

        if st.button("Lanjut", type="primary", use_container_width=True, icon=":material/arrow_forward:"):
            if not (nik.isdigit() and len(nik) == 16):
                st.error("Isi NIK 16 digit angka.")
            elif len(nama.strip()) < 2:
                st.error("Isi nama sesuai KTP.")
            else:
                F.update(nik=nik, nama=nama.strip(), tgl_lahir=tgl)
                S["langkah"] = 2
                st.rerun()

# ---------------------------------------------------------------- langkah 2
elif S["langkah"] == 2:
    with st.container(border=True):
        st.subheader("Verifikasi wajah")
        st.caption("Wajah Anda dicocokkan dengan foto KTP di data kependudukan, lalu diperiksa "
                   "bahwa yang di depan kamera adalah orang sungguhan (liveness).")
        st.info("Mode demo: kamera tidak dipakai dan tidak ada foto yang diproses. "
                "Pilih skenario untuk mensimulasikan hasil kamera.", icon=":material/photo_camera:")
        try:
            profil = api.get("/profil-uji")
        except api.ApiError as e:
            st.error(e.pesan)
            st.stop()
        kode = [p["kode"] for p in profil]
        label = {p["kode"]: p for p in profil}
        pilih = st.radio("Skenario selfie", kode,
                         index=kode.index(F["profil"]) if F["profil"] in kode else 0,
                         format_func=lambda k: label[k]["label"],
                         captions=[p["keterangan"] for p in profil], key="pilih_profil",
                         label_visibility="collapsed")
        a, b = st.columns(2)
        if a.button("Kembali", use_container_width=True, icon=":material/arrow_back:"):
            S["langkah"] = 1
            st.rerun()
        if b.button("Lanjut", type="primary", use_container_width=True, icon=":material/arrow_forward:"):
            F["profil"] = pilih
            S["langkah"] = 3
            st.rerun()

# ---------------------------------------------------------------- langkah 3
else:
    with st.container(border=True):
        st.subheader("Periksa dan setujui")
        nama_profil = {p["kode"]: p["label"] for p in api.get("/profil-uji")}.get(F["profil"], F["profil"])
        html(f'<dl class="ringkas"><dt>NIK</dt><dd class="mono">{mask_nik(F["nik"])}</dd>'
             f'<dt>Nama</dt><dd>{F["nama"]}</dd><dt>Tanggal lahir</dt><dd>{F["tgl_lahir"]:%d/%m/%Y}</dd>'
             f'<dt>Wajah (demo)</dt><dd>{nama_profil}</dd></dl>')
        html(f'<div class="lanjut" style="margin:4px 0 14px"><span class="ik">{ikon("lock", 18)}</span><div>'
             f'<b>Untuk apa data ini dipakai?</b><br>Hanya untuk mencocokkan identitas Anda dengan data '
             f'kependudukan. NIK dan data wajah disimpan terenkripsi, petugas hanya melihat 4 digit '
             f'terakhir NIK, dan setiap akses tercatat.</div></div>')
        setuju = st.checkbox(
            "Saya menyetujui pemrosesan data kependudukan dan biometrik saya untuk verifikasi "
            "identitas, sesuai UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi.")
        a, b = st.columns(2)
        if a.button("Kembali", use_container_width=True, icon=":material/arrow_back:"):
            S["langkah"] = 2
            st.rerun()
        if b.button("Kirim verifikasi", type="primary", use_container_width=True, icon=":material/send:"):
            if not setuju:
                st.error("Centang persetujuan pemrosesan data untuk melanjutkan.")
            else:
                with st.spinner("Mencocokkan NIK, wajah, dan perangkat…"):
                    try:
                        S["hasil"] = api.post("/pengajuan", {
                            "nik": F["nik"], "nama": F["nama"],
                            "tgl_lahir": F["tgl_lahir"].isoformat(),
                            "profil_wajah": F["profil"], "persetujuan": True})
                        st.rerun()
                    except api.ApiError as e:
                        st.error(e.pesan)
