"""Konfigurasi & pengesahan (Verika, admin) — [UAS-BARU].

Maker-checker: usulan dari analis ditampilkan bersama dampaknya dibanding kebijakan
aktif (dihitung ulang lewat simulator), lalu admin mengesahkan dengan konfirmasi.
Pembuat usulan tidak boleh mengesahkan usulannya sendiri (dicek juga di API).
"""
import pandas as pd
import streamlit as st

import api_client as api
from komponen import angka, delta, html, ikon, juta, persen, waktu_wib

html('<div class="dash-top"><div><div class="hdr-label">Admin · maker-checker</div>'
     '<h1>Konfigurasi & pengesahan</h1><p>Usulan ambang dari analis baru berlaku setelah disahkan '
     'admin. Pembuat usulan tidak boleh mengesahkan usulannya sendiri.</p></div></div>')

if pesan := st.session_state.pop("toast_konfig", None):
    st.toast(pesan, icon=":material/check_circle:")

try:
    semua = api.get("/konfigurasi")
    aktif_m = api.get("/metrik")["metrik"]
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    st.stop()
saya = api.pengguna()["id"]


def rincian(k: dict) -> str:
    if k["mode"] == "skor_risiko":
        return (f"Skor risiko + umur foto KTP · ambang skor {angka(k['ambang_setuju'], 2)} · "
                f"nama {angka(k['ambang_nama'], 2)} · liveness {angka(k['ambang_liveness'], 2)}")
    return (f"Wajah {angka(k['ambang_wajah'], 2)} · nama {angka(k['ambang_nama'], 2)} · "
            f"liveness {angka(k['ambang_liveness'], 2)} · perangkat ≥ {k['ambang_perangkat']}")


def pengusul(k: dict) -> str:
    if not k["dibuat_oleh"]:
        return "sistem (model dilatih pada data train)"
    return "Anda" if k["dibuat_oleh"] == saya else f"pengguna #{k['dibuat_oleh']}"


aktif = next((k for k in semua if k["status"] == "aktif"), None)
if aktif:
    html(f'<div class="konfig"><span class="ik">{ikon("shield-check", 20)}</span><div>'
         f'<b>Aktif sekarang: {aktif["nama"]}</b><small>{rincian(aktif)}</small></div>'
         f'<span class="tag vk-badge" style="background:var(--success-soft);color:var(--success)">'
         f'{ikon("badge-check", 14, 2.25)}Aktif #{aktif["id"]}</span></div>')


@st.dialog("Sahkan konfigurasi?")
def konfirmasi(k: dict) -> None:
    html(f'<div style="display:flex;gap:14px;align-items:flex-start"><span style="width:44px;height:44px;'
         f'border-radius:12px;background:var(--primary-soft);color:var(--primary);display:flex;'
         f'align-items:center;justify-content:center;flex:none">{ikon("badge-check", 22)}</span><div>'
         f'<b>{k["nama"]}</b> menjadi kebijakan aktif. Pengajuan baru langsung diputuskan dengan ambang '
         f'ini, dan konfigurasi aktif sekarang diarsipkan.</div></div>')
    st.write("")
    x, y = st.columns(2)
    if x.button("Batal", use_container_width=True):
        st.rerun()
    if y.button("Ya, sahkan", type="primary", use_container_width=True, icon=":material/check:"):
        try:
            api.post(f"/konfigurasi/{k['id']}/aktifkan")
            st.session_state["toast_konfig"] = f"{k['nama']} sekarang aktif."
            st.rerun()
        except api.ApiError as e:
            st.error(e.pesan, icon=":material/error:")


def _d(baru, lama, turun_baik, fmt):
    s = baru - lama
    if abs(s) < 1e-9:
        return delta("sama", "sama", True)
    return delta(fmt(abs(s)), "turun" if s < 0 else "naik", (s < 0) == turun_baik)


usulan = [k for k in semua if k["status"] == "usulan"]
html(f'<div class="panel-hd" style="margin-top:8px"><h3>Menunggu pengesahan</h3>'
     f'<small>{len(usulan)} usulan</small></div>')
if not usulan:
    html(f'<div class="kartu kosong"><div class="ik">{ikon("sliders-horizontal", 24)}</div><b>Tidak ada usulan</b>'
         f'Analis membuat usulan dari halaman Simulator ambang.</div>')

for k in usulan:
    with st.container(border=True):
        try:
            sim = api.get(f"/konfigurasi/{k['id']}/dampak")
        except api.ApiError as e:
            st.error(e.pesan, icon=":material/error:")
            continue
        kiri, kanan = st.columns([3.2, 1], vertical_alignment="top")
        with kiri:
            html(f'<div class="hdr-label">Usulan #{k["id"]} · {waktu_wib(k["dibuat_pada"])} · oleh {pengusul(k)}</div>'
                 f'<div class="judul-usulan">{k["nama"]}</div>'
                 f'<small style="color:var(--text-2)">{rincian(k)}</small>')
            baris = [("Penipu lolos", aktif_m["penipu_lolos"], sim["penipu_lolos"], True, str, str),
                     ("Sah lolos otomatis", aktif_m["persen_sah_setuju"], sim["persen_sah_setuju"], False,
                      persen, lambda x: f"{x * 100:.1f} pp".replace(".", ",")),
                     ("Beban tinjauan", aktif_m["beban_tinjauan"], sim["beban_tinjauan"], True, str, str),
                     ("Total biaya risiko", aktif_m["total_biaya"], sim["total_biaya"], True, juta, juta)]
            sel = ('<div class="h">Metrik</div><div class="h n">Aktif sekarang</div>'
                   '<div class="h n">Bila disahkan</div><div class="h"></div>')
            for nm, lama, baru, turun_baik, fmt, fmt_d in baris:
                sel += (f'<div>{nm}</div><div class="n">{fmt(lama)}</div><div class="n b">{fmt(baru)}</div>'
                        f'<div>{_d(baru, lama, turun_baik, fmt_d)}</div>')
            html(f'<div class="dampak">{sel}</div>')
            if k["mode"] == "skor_risiko":
                st.caption("Dihitung pada seluruh data berlabel (termasuk data latih). Evaluasi adil pada "
                           "data uji ada di halaman Perbandingan model.")
            if sim["melebihi_kapasitas"]:
                st.warning("Beban tinjauan melebihi kapasitas tim 2 analis.", icon=":material/warning:")
        with kanan:
            sendiri = k["dibuat_oleh"] == saya
            if st.button("Sahkan", key=f"sahkan_{k['id']}", type="primary", icon=":material/approval:",
                         use_container_width=True, disabled=sendiri):
                konfirmasi(k)
            if sendiri:
                st.caption("Usulan Anda sendiri harus disahkan admin lain.")

# ---------------------------------------------------------------- riwayat
html('<div class="panel-hd" style="margin-top:16px"><h3>Riwayat konfigurasi</h3>'
     f'<small>{len(semua)} versi</small></div>')
STATUS = {"aktif": "Aktif", "usulan": "Usulan", "arsip": "Arsip"}
df = pd.DataFrame(semua)
df["status"] = df["status"].map(lambda s: STATUS.get(s, s))
df["mode"] = df["mode"].map({"aturan": "Aturan", "skor_risiko": "Skor risiko"})
df["dibuat_pada"] = df["dibuat_pada"].map(waktu_wib)
for kol in ("dibuat_oleh", "disahkan_oleh"):
    df[kol] = df[kol].map(lambda x: "sistem" if kol == "dibuat_oleh" and pd.isna(x)
                          else "—" if pd.isna(x) else f"#{int(x)}")
st.dataframe(df[["id", "status", "nama", "mode", "ambang_wajah", "ambang_nama", "ambang_liveness",
                 "ambang_perangkat", "dibuat_oleh", "disahkan_oleh", "dibuat_pada"]],
             hide_index=True, use_container_width=True,
             column_config={"id": "#", "status": "Status", "nama": "Nama", "mode": "Mode",
                            "ambang_wajah": st.column_config.NumberColumn("Wajah", format="%.2f"),
                            "ambang_nama": st.column_config.NumberColumn("Nama", format="%.2f"),
                            "ambang_liveness": st.column_config.NumberColumn("Liveness", format="%.2f"),
                            "ambang_perangkat": "Perangkat", "dibuat_oleh": "Pengusul",
                            "disahkan_oleh": "Pengesah", "dibuat_pada": "Dibuat"})
