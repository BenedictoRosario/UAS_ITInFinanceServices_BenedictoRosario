"""Dashboard analis (Verika) — [UAS-BARU].

Tujuan: dalam 5 detik Rina tahu kondisi e-KYC dan apa yang harus dikerjakan.
Urutan baca: sapaan + notifikasi -> kebijakan aktif -> 4 statistik ->
aksi cepat -> sebaran & biaya | prioritas tinjauan & aktivitas terbaru.
Semua angka diambil dari API; tidak ada angka yang ditulis tangan.
"""
import json
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

import api_client as api
from komponen import (_pct, angka, bar_kapasitas, delta, html, ikon, inisial, juta, ribuan, rp, sapaan,
                      stat, STATUS, waktu_relatif)

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

user = api.pengguna()
_nama = (user.get("nama_lengkap") or user["username"]).split()[0]

# ---------------------------------------------------------------- data
try:
    data = api.get("/metrik")
    antrean = api.get("/tinjauan", urut="risiko", batas=200)
    dasar = api.post("/simulasi", {})["usulan"]          # aturan praktikum (baseline)
    log = api.get("/audit", batas=200)
except api.ApiError as e:
    html(f'<div class="kosong"><div class="ik">{ikon("circle-alert", 24)}</div>'
         f'<b>Dashboard belum bisa dimuat</b>{e.pesan}</div>')
    if st.button("Coba lagi", icon=":material/refresh:"):
        st.rerun()
    st.stop()

k, m = data["konfigurasi"], data["metrik"]
berisiko = [x for x in antrean if x["prioritas"] >= 0.9]
menunggu, kapasitas = data["antrean_menunggu"], data["kapasitas_tinjauan"]

# ---------------------------------------------------------------- sapaan + notifikasi
skrg = datetime.now(timezone(timedelta(hours=7)))
tanggal = f"{HARI[skrg.weekday()]}, {skrg.day} {BULAN[skrg.month - 1]} {skrg.year}"
notif = len(berisiko)
titik = f'<span class="titik">{notif if notif < 100 else "99+"}</span>' if notif else ""
html(f"""
<div class="dash-top">
  <div>
    <div class="hdr-label">Konsol analis · {tanggal}</div>
    <h1>{sapaan()}, {_nama}</h1>
    <p>{menunggu} kasus menunggu tinjauan, <b>{notif}</b> di antaranya berisiko tinggi (skor ≥ 0,90).</p>
  </div>
  <div class="lonceng" title="{notif} kasus berisiko tinggi menunggu">{ikon("bell", 20)}{titik}</div>
</div>""")

# ---------------------------------------------------------------- kebijakan aktif
if k["mode"] == "skor_risiko":
    rinci = (f"Ambang skor risiko {k['ambang_setuju']:.2f} · wajah dinilai menurut umur foto KTP · "
             f"nama {k['ambang_nama']:.2f} · liveness {k['ambang_liveness']:.2f}").replace(".", ",")
else:
    rinci = (f"Wajah {k['ambang_wajah']:.2f} · nama {k['ambang_nama']:.2f} · liveness "
             f"{k['ambang_liveness']:.2f} · perangkat ≥ {k['ambang_perangkat']} akun").replace(".", ",")
html(f"""
<div class="konfig"><span class="ik">{ikon("shield-check", 20)}</span>
  <div><b>Kebijakan aktif: {k['nama']}</b><small>{rinci}</small></div>
  <span class="tag vk-badge" style="background:var(--accent-soft);color:var(--accent)">
    {ikon("badge-check", 14, 2.25)}Disahkan admin</span>
</div>""")

# ---------------------------------------------------------------- 4 statistik
def _d_pp(baru, lama, turun_baik):
    s = (baru - lama) * 100
    if abs(s) < 0.05:
        return delta("sama", "sama", True)
    arah = "turun" if s < 0 else "naik"
    return delta(f"{abs(s):.1f} pp".replace(".", ","), arah, (s < 0) == turun_baik)


hemat = dasar["total_biaya"] - m["total_biaya"]
d_biaya = (delta(f"{abs(hemat) / dasar['total_biaya'] * 100:.0f}%", "turun" if hemat > 0 else "naik", hemat > 0)
           if hemat else delta("sama", "sama", True))
lebih = menunggu > kapasitas
html('<div class="stat-grid">' + "".join([
    stat("Antrean tinjauan", f"{menunggu}", "inbox",
         bar_kapasitas(menunggu, kapasitas) +
         f'<span>{"melebihi" if lebih else "dari"} kapasitas {kapasitas}/minggu</span>'),
    stat("Penipuan dicegat", _pct(m["penipu_dicegat"] / m["jumlah_penipuan"]), "shield-alert",
         _d_pp(m["persen_penipu_lolos"], dasar["persen_penipu_lolos"], True).replace("pp", "pp lolos")
         + f'<span>{m["penipu_lolos"]} dari {m["jumlah_penipuan"]} lolos</span>',
         "background:var(--danger-soft);color:var(--danger)"),
    stat("Sah lolos otomatis", _pct(m["persen_sah_setuju"]), "user-check",
         _d_pp(m["persen_sah_setuju"], dasar["persen_sah_setuju"], False)
         + f'<span>{m["sah_tolak"]} ditolak</span>',
         "background:var(--success-soft);color:var(--success)"),
    stat("Total biaya risiko", juta(m["total_biaya"]), "wallet",
         d_biaya + "<span>vs aturan praktikum</span>",
         "background:var(--accent-soft);color:var(--accent)"),
]) + "</div>")

# ---------------------------------------------------------------- aksi cepat
html('<div class="aksi-lbl">Aksi cepat</div>')
a1, a2, a3, a4 = st.columns(4)
if a1.button("Tinjau kasus teratas", type="primary", icon=":material/fact_check:",
             use_container_width=True, disabled=not antrean):
    st.switch_page("halaman/antrean.py")
if a2.button("Simulasikan ambang", icon=":material/tune:", use_container_width=True):
    st.switch_page("halaman/simulator.py")
if a3.button("Bandingkan model", icon=":material/compare_arrows:", use_container_width=True):
    st.switch_page("halaman/perbandingan.py")
if a4.button("Periksa jejak audit", icon=":material/shield_lock:", use_container_width=True):
    st.switch_page("halaman/audit.py")
st.write("")

# ---------------------------------------------------------------- dua kolom
kiri, kanan = st.columns([7, 5], gap="medium")

with kiri:
    with st.container(border=True):
        n = m["jumlah_pengajuan"]
        bag = [("Disetujui", m["jumlah_setuju"], "#12B76A"), ("Ditinjau", m["beban_tinjauan"], "#F79009"),
               ("Ditolak", m["jumlah_tolak"], "#F04438")]
        html(f"""
<div class="panel-hd"><h3>Sebaran keputusan otomatis</h3><small>{ribuan(n)} pengajuan</small></div>
<div class="sebaran">{"".join(f'<span style="width:{v / n * 100:.2f}%;background:{w}"></span>' for _, v, w in bag)}</div>
<div class="legenda">{"".join(f'<div><span><i style="background:{w}"></i>{t}</span><b>{ribuan(v)}</b>'
                              f'<span>{_pct(v / n)}</span></div>' for t, v, w in bag)}</div>
""")

    with st.container(border=True):
        asm = data["asumsi"]
        baris = [("Penipu lolos", m["penipu_lolos"], m["biaya_penipu_lolos"], "var(--danger)"),
                 ("Nasabah sah ditolak", m["sah_tolak"], m["biaya_sah_ditolak"], "var(--warning)"),
                 ("Tinjauan manual", m["beban_tinjauan"], m["biaya_tinjauan"], "var(--primary)")]
        tot = m["total_biaya"] or 1
        isi = "".join(
            f'<div class="nm">{t}<small>{j} kasus</small></div><div class="rp">{juta(b)}</div>'
            f'<div class="trk"><span style="width:{max(b / tot * 100, 1):.1f}%;background:{w}"></span></div>'
            for t, j, b, w in baris)
        html(f'<div class="panel-hd"><h3>Komposisi biaya risiko</h3><small>total {juta(m["total_biaya"])}</small></div>'
             f'<div class="biaya-baris">{isi}</div>')
        st.caption(f"Asumsi per kasus: penipu lolos {juta(asm['biaya_penipu_lolos'])}, sah ditolak "
                   f"{rp(asm['biaya_sah_ditolak'])}, tinjauan {rp(asm['biaya_tinjauan'])} (±15 menit analis).")

with kanan:
    with st.container(border=True):
        html(f'<div class="panel-hd"><h3>Prioritas tinjauan</h3><small>urut skor risiko</small></div>')
        if not antrean:
            html(f'<div class="kosong"><div class="ik">{ikon("inbox", 24)}</div><b>Antrean kosong</b>'
                 'Semua kasus sudah diputuskan.</div>')
        else:
            rows = []
            for x in antrean[:5]:
                alasan = x["alasan"].replace("perlu verifikasi manual: ", "").split(": ", 1)[-1]
                rows.append(f'<div class="akt"><span class="akt-av">{inisial(x["nama"])}</span>'
                            f'<div class="akt-isi"><b>{x["nama"]}</b><small>{x["pengajuan_id"]} · {alasan}</small></div>'
                            f'<span class="skor">{angka(x["prioritas"], 2)}</span></div>')
            html("".join(rows))
        if st.button("Buka antrean", icon=":material/arrow_forward:", use_container_width=True):
            st.switch_page("halaman/antrean.py")

    with st.container(border=True):
        html('<div class="panel-hd"><h3>Aktivitas terbaru</h3><small>dari jejak audit</small></div>')
        akt = []
        for e in log:
            if e["aksi"] not in ("KEPUTUSAN_OTOMATIS", "TINJAUAN") or not isinstance(e.get("detail"), str):
                continue
            d = json.loads(e["detail"])
            kep = d.get("keputusan")
            if kep not in STATUS:
                continue
            _, teks, fg, bg = STATUS[kep]
            siapa = "Sistem" if e["aksi"] == "KEPUTUSAN_OTOMATIS" else "Analis"
            akt.append(f'<div class="akt"><span class="akt-av">{ikon("sparkles" if siapa == "Sistem" else "user", 16)}</span>'
                       f'<div class="akt-isi"><b>{d.get("pengajuan", "—")}</b><small>{siapa} · '
                       f'{waktu_relatif(e["waktu"])}</small></div>'
                       f'<span class="vk-badge" style="background:{bg};color:{fg}">{teks}</span></div>')
            if len(akt) == 5:
                break
        html("".join(akt) if akt else
             f'<div class="kosong"><div class="ik">{ikon("history", 24)}</div><b>Belum ada aktivitas</b>'
             'Keputusan baru akan muncul di sini.</div>')

if k["mode"] == "skor_risiko":
    st.caption("Angka mencakup seluruh 1.200 pengajuan dataset (termasuk data latih model). Evaluasi "
               "yang adil, hanya pada data uji, ada di halaman Perbandingan model.")

with st.expander("Evaluasi per pola penipuan (memakai label sintetis)"):
    st.caption("Di dunia nyata label penipuan tidak diketahui seketika. Tabel ini hanya untuk "
               "evaluasi pada data sintetis berlabel.")
    try:
        pola = pd.DataFrame(api.get("/metrik/per-pola")).T
        pola.index.name = "Pola"
        st.dataframe(pola, use_container_width=True)
    except api.ApiError as e:
        st.error(e.pesan)
