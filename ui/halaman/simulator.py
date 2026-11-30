"""Simulator ambang (Verika) — [UAS-BARU].

Menjawab "kalau ambangnya diubah, apa yang terjadi?" tanpa coding. Hasil
dibandingkan dengan konfigurasi aktif (delta), diberi peringatan kapasitas,
dan bisa disimpan sebagai USULAN yang harus disahkan admin (maker-checker).
"""
import plotly.graph_objects as go
import streamlit as st

import api_client as api
from komponen import (SERI, TINTA, angka, bar_kapasitas, delta, gaya_grafik, html, ikon, juta,
                      persen, stat, tampil_grafik)

S = st.session_state
html('<div class="dash-top"><div><div class="hdr-label">Analitik</div><h1>Simulator ambang</h1>'
     '<p>Uji dampak perubahan ambang sebelum mengusulkannya. Tidak ada yang berubah sampai '
     'admin mengesahkan.</p></div></div>')

try:
    aktif = api.get("/metrik")["konfigurasi"]
    kurva = api.get("/far-frr")
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    st.stop()

NILAI_AKTIF = {"sim_wajah": aktif["ambang_wajah"], "sim_nama": aktif["ambang_nama"],
               "sim_live": aktif["ambang_liveness"], "sim_perangkat": aktif["ambang_perangkat"]}
for k, v in NILAI_AKTIF.items():
    S.setdefault(k, v)


def kembalikan() -> None:
    S.update(NILAI_AKTIF)


catatan_mode = (" Simulator menguji ambang <b>aturan praktikum</b>; pembandingnya kebijakan skor "
                "risiko yang sedang aktif." if aktif["mode"] == "skor_risiko" else "")
html(f'<div class="konfig"><span class="ik">{ikon("git-compare", 20)}</span><div><b>Dibandingkan dengan: '
     f'{aktif["nama"]}</b><small>Semua angka dihitung ulang pada 1.200 pengajuan sintetis.{catatan_mode}'
     f'</small></div></div>')

kiri, kanan = st.columns([1, 2.3], gap="large")

with kiri:
    with st.container(border=True):
        html('<div class="panel-hd"><h3>Ambang aturan</h3></div>')
        wajah = st.slider("Skor wajah minimum", 0.70, 0.95, step=0.01, key="sim_wajah",
                          help="Di bawah ambang → TINJAU. Di bawah (ambang − 0,15) → TOLAK.")
        nama = st.slider("Kemiripan nama minimum", 0.50, 1.00, step=0.01, key="sim_nama")
        live = st.slider("Liveness minimum", 0.30, 0.90, step=0.01, key="sim_live")
        perangkat = st.slider("Perangkat ditahan bila dipakai ≥ … akun", 2, 15, key="sim_perangkat")
        baru = {"sim_wajah": wajah, "sim_nama": nama, "sim_live": live, "sim_perangkat": perangkat}
        label = {"sim_wajah": "Wajah", "sim_nama": "Nama", "sim_live": "Liveness",
                 "sim_perangkat": "Perangkat"}
        ubah = [k for k in baru if baru[k] != NILAI_AKTIF[k]]
        if ubah:
            fmt = lambda k, v: str(v) if k == "sim_perangkat" else angka(v, 2)  # noqa: E731
            html('<div class="ubah">' + "".join(
                f'<div><span>{label[k]}</span><span><b>{fmt(k, NILAI_AKTIF[k])}</b> → '
                f'<b style="color:var(--primary)">{fmt(k, baru[k])}</b></span></div>' for k in ubah)
                + "</div>")
        else:
            st.caption("Belum ada perubahan dari konfigurasi aktif.")
        st.button("Kembalikan", on_click=kembalikan, icon=":material/restart_alt:",
                  use_container_width=True, disabled=not ubah)

try:
    sim = api.post("/simulasi", {"wajah": wajah, "nama": nama, "liveness": live, "perangkat": perangkat})
except api.ApiError as e:
    st.error(e.pesan, icon=":material/error:")
    st.stop()
u, a = sim["usulan"], sim["aktif"]


def _d(baru, lama, turun_baik, fmt):
    s = baru - lama
    if abs(s) < 1e-9:
        return delta("sama", "sama", True)
    return delta(fmt(abs(s)), "turun" if s < 0 else "naik", (s < 0) == turun_baik)


with kanan:
    html('<div class="stat-grid dua">' + "".join([
        stat("Penipu lolos otomatis", f'{u["penipu_lolos"]} <small style="font-size:15px;color:var(--text-3);'
             f'font-weight:500">dari {u["jumlah_penipuan"]}</small>', "shield-alert",
             _d(u["penipu_lolos"], a["penipu_lolos"], True, str) + "<span>vs kebijakan aktif</span>",
             "background:var(--danger-soft);color:var(--danger)"),
        stat("Sah lolos otomatis", persen(u["persen_sah_setuju"]), "user-check",
             _d(u["persen_sah_setuju"], a["persen_sah_setuju"], False,
                lambda x: f"{x * 100:.1f} pp".replace(".", ",")) + "<span>vs kebijakan aktif</span>",
             "background:var(--success-soft);color:var(--success)"),
        stat("Beban tinjauan", str(u["beban_tinjauan"]), "inbox",
             bar_kapasitas(u["beban_tinjauan"], u["kapasitas_tinjauan"])
             + f'<span>{"melebihi" if u["melebihi_kapasitas"] else "dari"} kapasitas '
               f'{u["kapasitas_tinjauan"]}/minggu</span>'),
        stat("Total biaya risiko", juta(u["total_biaya"]), "wallet",
             _d(u["total_biaya"], a["total_biaya"], True, juta) + "<span>vs kebijakan aktif</span>",
             "background:var(--accent-soft);color:var(--accent)"),
    ]) + "</div>")
    if u["melebihi_kapasitas"]:
        st.warning(f"Beban tinjauan {u['beban_tinjauan']} kasus melebihi kapasitas tim "
                   f"({u['kapasitas_tinjauan']} per minggu untuk 2 analis). Kasus akan menumpuk dan "
                   "nasabah sah menunggu lebih lama.", icon=":material/warning:")

    with st.container(border=True):
        eer = kurva["eer"]
        html(f'<div class="panel-hd"><h3>Trade-off FAR dan FRR skor wajah</h3>'
             f'<small>EER ≈ ambang {angka(eer["ambang"], 2)}</small></div>')
        t = kurva["tabel"]
        x = [r["ambang"] for r in t]
        fig = go.Figure()
        fig.add_scatter(x=x, y=[r["FAR"] * 100 for r in t], name="FAR · wajah orang lain diterima",
                        line=dict(color=SERI[2], width=2),
                        hovertemplate="ambang %{x:.2f}<br>FAR %{y:.1f}%<extra></extra>")
        fig.add_scatter(x=x, y=[r["FRR"] * 100 for r in t], name="FRR · nasabah sah tertahan",
                        line=dict(color=SERI[0], width=2),
                        hovertemplate="ambang %{x:.2f}<br>FRR %{y:.1f}%<extra></extra>")
        fig.add_vline(x=wajah, line_dash="dot", line_color=TINTA, line_width=1.5,
                      annotation_text=f"dipilih {angka(wajah, 2)}", annotation_position="top right",
                      annotation_font=dict(size=12, color=TINTA))
        gaya_grafik(fig, 300)
        fig.update_layout(hovermode="x unified")
        fig.update_xaxes(title="Ambang skor wajah", range=[0.6, 0.95])
        fig.update_yaxes(title="Persen (%)", range=[0, 82], ticksuffix="%")
        tampil_grafik(fig)
        st.caption("FAR dihitung pada pola wajah berbeda; FRR pada nasabah sah. Menaikkan ambang "
                   "menurunkan FAR tetapi menaikkan FRR, artinya lebih banyak tinjauan manual.")

    with st.container(border=True):
        html(f'<div class="panel-hd"><h3>Simpan sebagai usulan</h3><small>{ikon("users", 14)} '
             f'perlu pengesahan admin</small></div>')
        c1, c2 = st.columns([3, 1.4], vertical_alignment="bottom")
        nama_k = c1.text_input("Nama usulan", value=f"Ambang wajah {angka(wajah, 2)}")
        if c2.button("Kirim usulan", type="primary", icon=":material/send:", use_container_width=True,
                     disabled=not ubah):
            try:
                k = api.post("/konfigurasi", {"nama_konfigurasi": nama_k, "wajah": wajah, "nama": nama,
                                              "liveness": live, "perangkat": perangkat})
                st.success(f"Usulan #{k['id']} tersimpan dan menunggu pengesahan admin.",
                           icon=":material/check_circle:")
            except api.ApiError as e:
                st.error(e.pesan, icon=":material/error:")
        if not ubah:
            st.caption("Ubah minimal satu ambang untuk membuat usulan.")
