"""Antrean tinjauan dan detail kasus (Verika) — [UAS-BARU].

Layout dua kolom: daftar di kiri, detail di kanan, agar tim kecil tidak bolak-balik
halaman. Detail menjawab tiga pertanyaan analis secara berurutan:
  1. seberapa berisiko?        -> skor risiko + tingkat
  2. mengapa ditahan?          -> poin alasan dalam bahasa jelas
  3. lapisan mana yang gagal?  -> daftar lapisan, yang gagal disorot merah
lalu keputusan: catatan wajib (ada templat cepat), Setujui, atau Tolak lewat dialog.
NIK selalu termasking; membuka detail tercatat di jejak audit.
"""
import pandas as pd
import streamlit as st

import api_client as api
from komponen import (alasan_poin, angka, daftar_lapisan, html, ikon, ribuan, tingkat_risiko,
                      waktu_wib)

S = st.session_state
S.setdefault("versi_antrean", 0)

if pesan := S.pop("toast", None):
    st.toast(pesan, icon=":material/check_circle:")

try:
    semua = api.get("/tinjauan", urut="risiko", batas=1000)
    kapasitas = api.get("/metrik")["kapasitas_tinjauan"]
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    if st.button("Coba lagi", icon=":material/refresh:"):
        st.rerun()
    st.stop()

tinggi = sum(k["prioritas"] >= 0.9 for k in semua)
html(f'<div class="dash-top"><div><div class="hdr-label">Analis · tinjauan manual</div>'
     f'<h1>Antrean tinjauan</h1><p>{ribuan(len(semua))} kasus menunggu keputusan · '
     f'<b>{tinggi}</b> berisiko tinggi · kapasitas tim {kapasitas}/minggu.</p></div></div>')

if not semua:
    html(f'<div class="kartu kosong"><div class="ik">{ikon("inbox", 24)}</div><b>Antrean kosong</b>'
         'Semua kasus sudah diputuskan. Kasus baru akan muncul di sini.</div>')
    if st.button("Ke dashboard", icon=":material/dashboard:"):
        st.switch_page("halaman/dashboard.py")
    st.stop()

# ---------------------------------------------------------------- filter
JENIS = {"semua": "Semua", "wajah": "Wajah", "nama": "Nama", "perangkat": "Perangkat",
         "liveness": "Liveness"}
hitung = {j: len(semua) if j == "semua" else sum(j in k["alasan"] for k in semua) for j in JENIS}
f1, f2, f3 = st.columns([2.2, 3, 1.4], vertical_alignment="bottom")
cari = f1.text_input("Cari", placeholder="ID atau nama nasabah", label_visibility="collapsed",
                     icon=":material/search:")
jenis = f2.segmented_control("Alasan", [j for j in JENIS if hitung[j]], default="semua",
                             format_func=lambda j: f"{JENIS[j]} · {hitung[j]}",
                             label_visibility="collapsed", key="filter_alasan") or "semua"
urut = f3.selectbox("Urutkan", ["risiko", "waktu"], label_visibility="collapsed",
                    format_func={"risiko": "Risiko tertinggi", "waktu": "Terbaru"}.get)

kasus = [k for k in semua if jenis == "semua" or jenis in k["alasan"]]
if cari.strip():
    q = cari.strip().lower()
    kasus = [k for k in kasus if q in k["pengajuan_id"].lower() or q in k["nama"].lower()]
if urut == "waktu":
    kasus = sorted(kasus, key=lambda k: k["diajukan_pada"], reverse=True)


@st.dialog("Tolak pengajuan?")
def konfirmasi_tolak(hasil_id: int, pengajuan_id: str, catatan: str) -> None:
    html(f'<div style="display:flex;gap:14px;align-items:flex-start"><span style="width:44px;height:44px;'
         f'border-radius:12px;background:var(--danger-soft);color:var(--danger);display:flex;'
         f'align-items:center;justify-content:center;flex:none">{ikon("triangle-alert", 22)}</span><div>'
         f'Pengajuan <b>{pengajuan_id}</b> akan ditolak dan nasabah diberi tahu bahwa verifikasinya '
         f'belum berhasil. <b>Keputusan tidak bisa diubah.</b><div style="margin-top:10px;color:var(--text-2);'
         f'font-size:13px">Catatan: “{catatan}”</div></div></div>')
    st.write("")
    x, y = st.columns(2)
    if x.button("Batal", use_container_width=True):
        st.rerun()
    if y.button("Ya, tolak", use_container_width=True, key="ya_tolak", icon=":material/close:"):
        kirim(hasil_id, pengajuan_id, "TOLAK", catatan)


def kirim(hasil_id: int, pengajuan_id: str, keputusan: str, catatan: str) -> None:
    try:
        api.post(f"/tinjauan/{hasil_id}", {"keputusan": keputusan, "catatan": catatan})
    except api.ApiError as e:
        st.error(e.pesan, icon=":material/error:")
        return
    S["toast"] = (f"{pengajuan_id} {'disetujui' if keputusan == 'SETUJU' else 'ditolak'}. "
                  "Kasus berikutnya dibuka.")
    S["versi_antrean"] += 1        # reset pilihan -> kasus teratas berikutnya terbuka
    st.rerun()


TEMPLAT = {
    "Wajah cocok": "Wajah cocok setelah dibandingkan manual dengan foto KTP.",
    "KTP lama": "Selisih wajah wajar karena foto KTP lama; ciri utama cocok.",
    "Sindikat": "Perangkat dipakai banyak akun berbeda; indikasi sindikat.",
    "Data beda": "Nama/NIK tidak sesuai data kependudukan.",
}


def pakai_templat(hasil_id: int, teks: str) -> None:
    S[f"catatan_{hasil_id}"] = teks


kiri, kanan = st.columns([11, 13], gap="medium")

with kiri:
    if not kasus:
        html(f'<div class="kartu kosong"><div class="ik">{ikon("file-search", 24)}</div>'
             f'<b>Tidak ada kasus yang cocok</b>Ubah kata kunci atau filter alasan.</div>')
        st.stop()
    df = pd.DataFrame(kasus)
    df["Alasan"] = [" · ".join(p.split(" ")[0] for p in alasan_poin(a) if not p.startswith("Skor risiko"))
                    for a in df["alasan"]]
    pilihan = st.dataframe(
        df[["pengajuan_id", "nama", "prioritas", "Alasan"]], hide_index=True,
        use_container_width=True, height=620, on_select="rerun", selection_mode="single-row",
        key=f"tabel_{S['versi_antrean']}_{jenis}_{urut}_{cari}",
        column_config={"pengajuan_id": st.column_config.TextColumn("ID", width=64),
                       "nama": st.column_config.TextColumn("Nasabah", width=124),
                       "prioritas": st.column_config.ProgressColumn(
                           "Risiko", format="%.2f", min_value=0, max_value=1, width=84),
                       "Alasan": st.column_config.TextColumn("Alasan", width=120)})
    baris = pilihan.selection.rows[0] if pilihan.selection.rows else 0
    st.caption(f"{len(kasus)} kasus ditampilkan · klik baris untuk membuka.")

terpilih = kasus[min(baris, len(kasus) - 1)]

with kanan:
    # Detail diambil sekali per kasus, agar audit LIHAT_DETAIL tidak tercatat di setiap rerun
    cache = S.setdefault("detail_kasus", {})
    if terpilih["hasil_id"] not in cache:
        try:
            cache[terpilih["hasil_id"]] = api.get(f"/tinjauan/{terpilih['hasil_id']}")
        except api.ApiError as e:
            st.error(e.pesan, icon=":material/error:")
            st.stop()
    d = cache[terpilih["hasil_id"]]
    tingkat, warna = tingkat_risiko(d["prioritas"])

    with st.container(border=True):
        html(f"""<div class="kasus-kepala"><div>
  <div class="hdr-label">{d['pengajuan_id']} · diajukan {waktu_wib(d['diajukan_pada'])}</div>
  <h2>{d['nama']}</h2>
  <div class="meta"><span>{ikon("lock", 14)}NIK <span class="mono">{d['nik_masked']}</span></span>
    <span class="vk-badge" style="background:var(--warning-soft);color:var(--warning)">
      {ikon("clock", 14, 2.25)}Menunggu keputusan</span></div></div>
  <div class="skor-risiko"><small>Skor risiko</small><b style="color:{warna}">{angka(d['prioritas'], 2)}</b>
    <div class="pita"><span style="width:{d['prioritas'] * 100:.0f}%;background:{warna}"></span></div>
    <small>{tingkat}</small></div></div>""")

        poin = "".join(f"<li>{p}</li>" for p in alasan_poin(d["alasan"]))
        html(f'<div class="mengapa"><div class="jdl">{ikon("triangle-alert", 16)}Mengapa kasus ini ditahan'
             f'</div><ul>{poin}</ul></div>')

        gagal = sum(not l["lolos"] for l in d["lapisan"])
        html(f'<div class="panel-hd"><h3>Lapisan pemeriksaan</h3><small>{gagal} dari '
             f'{len(d["lapisan"])} perlu perhatian</small></div>' + daftar_lapisan(d["lapisan"]))
        st.write("")

        st.markdown("**Catatan keputusan**")
        t = st.columns(len(TEMPLAT))
        for i, (kol, (label, teks)) in enumerate(zip(t, TEMPLAT.items())):
            kol.button(label, key=f"tpl_{d['hasil_id']}_{i}", on_click=pakai_templat,
                       args=(d["hasil_id"], teks), use_container_width=True,
                       help=teks)
        catatan = st.text_area("Catatan keputusan", key=f"catatan_{d['hasil_id']}", height=90,
                               label_visibility="collapsed",
                               placeholder="Wajib diisi: alasan keputusan untuk jejak audit.")
        x, y = st.columns(2)
        setujui = x.button("Setujui", type="primary", icon=":material/check:", use_container_width=True)
        tolak = y.button("Tolak", icon=":material/close:", use_container_width=True, key="btn_tolak")
        if setujui or tolak:
            if len(catatan.strip()) < 5:
                st.error("Tulis alasan keputusan untuk jejak audit (minimal 5 karakter).",
                         icon=":material/edit_note:")
            elif setujui:
                kirim(d["hasil_id"], d["pengajuan_id"], "SETUJU", catatan.strip())
            else:
                konfirmasi_tolak(d["hasil_id"], d["pengajuan_id"], catatan.strip())
        html(f'<div class="aman">{ikon("shield-check", 14)}Pembukaan kasus ini tercatat di jejak audit. '
             f'NIK utuh tidak pernah ditampilkan.</div>')
