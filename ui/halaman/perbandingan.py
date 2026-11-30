"""Perbandingan sebelum vs sesudah (Verika) — [UAS-BARU] pengembangan lanjutan (Bagian 3 rubrik).

Tiga kebijakan dievaluasi pada data UJI yang sama (30%, seed 42), yang tidak pernah
dipakai melatih model. Hasil satu pembagian bisa kebetulan karena penipu di data uji
sedikit, sehingga uji ketahanan 20 pembagian acak ikut ditampilkan dan klaim ditulis
apa adanya.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import api_client as api
from komponen import (BASELINE, SERI, angka, gaya_grafik, html, ikon, juta, persen, tampil_grafik)

html('<div class="dash-top"><div><div class="hdr-label">Analitik · pengembangan lanjutan</div>'
     '<h1>Perbandingan sebelum vs sesudah</h1><p>Aturan praktikum dibandingkan dengan pengembangan '
     'lanjutan pada data uji yang sama, yang tidak pernah dipakai melatih model.</p></div></div>')

with st.spinner("Menghitung perbandingan dan uji ketahanan (sekali, ±10 detik)…"):
    try:
        d = api.get("/perbandingan")
    except api.ApiError as e:
        st.error(e.pesan, icon=":material/error:")
        st.stop()

A, B, C = d["kebijakan"]
r = d["ketahanan"]["rata_rata"]
m = d["ketahanan"]["menang"]
pr = d["prioritas"]
turun = 1 - C["total_biaya"] / A["total_biaya"]

html(f'<div class="konfig"><span class="ik">{ikon("trending-down", 20)}</span><div>'
     f'<b>Biaya risiko turun {persen(turun, 0)}: {juta(A["total_biaya"])} → {juta(C["total_biaya"])}</b>'
     f'<small>Pada {d["jumlah_uji"]} pengajuan uji · penipu lolos {A["penipu_lolos"]} → {C["penipu_lolos"]} · '
     f'kapasitas tim untuk data uji {d["kapasitas_uji"]:.0f} tinjauan · label hanya dipakai untuk evaluasi'
     f'</small></div></div>')

# ---------------------------------------------------------------- tiga kebijakan
LABEL = {"A": "Sebelum", "B": "Pembanding", "C": "Sesudah"}
kartu = []
for k in (A, B, C):
    unggul = k["kode"] == "C"
    tag = (f'<span class="vk-badge" style="background:var(--primary-soft);color:var(--primary)">'
           f'{ikon("sparkles", 12, 2.25)}Pengembangan lanjutan</span>' if unggul else
           f'<span class="vk-badge" style="background:var(--surface-2);color:var(--text-2)">{LABEL[k["kode"]]}</span>')
    kartu.append(f"""<div class="kbj{' unggul' if unggul else ''}">
<div class="kd"><span class="kode">{k['kode']}</span>{tag}</div>
<h4>{k['nama']}</h4><div class="biaya">{juta(k['total_biaya'])}</div>
<small style="color:var(--text-3)">total biaya risiko</small>
<dl><dt>Penipu lolos</dt><dd>{k['penipu_lolos']} dari {k['jumlah_penipuan']}</dd>
<dt>Sah lolos otomatis</dt><dd>{persen(k['persen_sah_setuju'])}</dd>
<dt>Sah ditolak</dt><dd>{k['sah_tolak']}</dd>
<dt>Beban tinjauan</dt><dd>{k['beban_tinjauan']}</dd></dl></div>""")
html('<div class="kebijakan">' + "".join(kartu) + "</div>")

# ---------------------------------------------------------------- dua grafik
kiri, kanan = st.columns(2, gap="medium")
with kiri:
    with st.container(border=True):
        html('<div class="panel-hd"><h3>Dari mana penghematannya</h3><small>Rp juta, data uji</small></div>')
        fig = go.Figure()
        kode = [k["kode"] for k in (A, B, C)]
        for (label, kunci), warna in zip((("Penipu lolos", "biaya_penipu_lolos"),
                                          ("Sah ditolak", "biaya_sah_ditolak"),
                                          ("Tinjauan manual", "biaya_tinjauan")), SERI):
            fig.add_bar(x=kode, y=[k[kunci] / 1e6 for k in (A, B, C)], name=label, marker_color=warna,
                        marker_line=dict(color="#FFFFFF", width=2),
                        hovertemplate=label + ": Rp%{y:.1f} jt<extra></extra>")
        gaya_grafik(fig, 300)
        fig.update_layout(barmode="stack", legend_traceorder="normal", hovermode="x unified")
        fig.update_yaxes(title=None, ticksuffix=" jt", tickprefix="Rp")
        tampil_grafik(fig)
        st.caption("Hampir seluruh biaya berasal dari penipu yang lolos (asumsi Rp50 jt per kasus); "
                   "biaya tinjauan dan nasabah sah ditolak kecil sekali. Angka lengkap di tabel bawah.")

with kanan:
    with st.container(border=True):
        html(f'<div class="panel-hd"><h3>Penipu ditemukan lebih awal</h3>'
             f'<small>{pr["k"]} kasus pertama yang diperiksa</small></div>')
        fig2 = go.Figure()
        fig2.add_bar(y=["Urut waktu masuk", "Urut skor risiko"],
                     x=[pr["urut_waktu_masuk"], pr["urut_skor_risiko"]], orientation="h",
                     marker_color=[BASELINE, SERI[0]], width=0.5,
                     text=[f"{pr['urut_waktu_masuk']} penipu", f"{pr['urut_skor_risiko']} penipu"],
                     textposition="outside", textfont=dict(color="#0B1324", size=13),
                     hovertemplate="%{y}: %{x} penipu<extra></extra>")
        gaya_grafik(fig2, 300, legenda=False)
        fig2.update_xaxes(range=[0, max(pr["penipu_di_antrean"], 1) + 4], showgrid=True,
                          gridcolor="#F2F4F7", title=f"dari {pr['penipu_di_antrean']} penipu di antrean")
        fig2.update_yaxes(showgrid=False)
        tampil_grafik(fig2)
        st.caption("Dengan skor risiko, analis memeriksa kasus paling berbahaya lebih dulu.")

# ---------------------------------------------------------------- ketahanan
html('<div class="panel-hd" style="margin-top:8px"><h3>Uji ketahanan: 20 pembagian data acak</h3>'
     '<small>apakah hasilnya kebetulan?</small></div>')
html(f"""<div class="temuan">
<div><span class="ik" style="background:var(--success-soft);color:var(--success)">{ikon("shield-check", 18)}</span>
  <b>{m['c_lolos_lebih_sedikit_dari_a']}/20</b><p>pembagian: skor risiko meloloskan lebih sedikit penipu
  daripada aturan praktikum (A). Rata-rata biaya {juta(r['A_total_biaya'])} → {juta(r['C_total_biaya'])}.</p></div>
<div><span class="ik" style="background:var(--primary-soft);color:var(--primary)">{ikon("inbox", 18)}</span>
  <b>{m['prioritas_lebih_baik']}/20</b><p>pembagian: urutan skor risiko menemukan lebih banyak penipu di
  {pr['k']} kasus teratas (rata-rata {angka(r['top_skor'], 1)} vs {angka(r['top_waktu'], 1)}).</p></div>
<div><span class="ik" style="background:var(--surface-2);color:var(--text-2)">{ikon("git-compare", 18)}</span>
  <b>Setara</b><p>dengan praktikum yang ambangnya disetel ulang (B): penipu lolos
  {angka(r['C_penipu_lolos'], 2)} vs {angka(r['B_penipu_lolos'], 2)}. Keunggulan khas skor risiko
  adalah urutan antrean.</p></div></div>""")
st.write("")
with st.expander("Tabel rata-rata 20 pembagian"):
    tabel = pd.DataFrame({
        "Rata-rata per 360 pengajuan uji": ["Penipu lolos", "Sah disetujui otomatis", "Beban tinjauan",
                                            "Total biaya"],
        "A. Praktikum": [r["A_penipu_lolos"], r["A_sah_setuju"], r["A_beban_tinjauan"], juta(r["A_total_biaya"])],
        "B. Praktikum disetel": [r["B_penipu_lolos"], r["B_sah_setuju"], r["B_beban_tinjauan"],
                                 juta(r["B_total_biaya"])],
        "C. Skor risiko": [r["C_penipu_lolos"], r["C_sah_setuju"], r["C_beban_tinjauan"], juta(r["C_total_biaya"])],
    }).astype(str)
    st.dataframe(tabel, hide_index=True, use_container_width=True)

with st.expander("Data grafik biaya (tabel)"):
    st.dataframe(pd.DataFrame([{"Kebijakan": f"{k['kode']}. {k['nama']}",
                                "Penipu lolos": juta(k["biaya_penipu_lolos"]),
                                "Sah ditolak": juta(k["biaya_sah_ditolak"]),
                                "Tinjauan manual": juta(k["biaya_tinjauan"]),
                                "Total": juta(k["total_biaya"])} for k in (A, B, C)]),
                 hide_index=True, use_container_width=True)

with st.expander("Sinyal yang dipakai model dan pengaruhnya"):
    st.dataframe(pd.DataFrame(d["pengaruh"]), hide_index=True, use_container_width=True,
                 column_config={"fitur": "Sinyal", "koefisien": "Koefisien terstandar", "arah": "Arah"})
    st.caption(f"Regresi logistik dilatih hanya pada data train (70%, seed 42). Ambang tinjau "
               f"{angka(d['ambang_tinjau_c'], 2)} dipilih agar beban tinjauan di data train tidak melebihi "
               "kapasitas 2 analis. Kemiripan nama tetap diperiksa aturan praktikum, tidak dimasukkan ke "
               "model. Model tidak pernah menolak otomatis.")

km = d["konfigurasi_model"]
status = {"aktif": "sedang aktif", "usulan": "menunggu pengesahan admin", "arsip": "diarsipkan"}
st.info(f"Konfigurasi **{km['nama']}** (#{km['id']}) {status.get(km['status'], km['status'])}. "
        "Admin mengesahkannya di halaman Konfigurasi & pengesahan.", icon=":material/info:")
