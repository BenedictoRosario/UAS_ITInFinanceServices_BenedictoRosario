"""Komponen UI yang dipakai ulang — [UAS-BARU]. Mengikuti design system Tahap 4."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import streamlit as st

from ekyc.metrics import persen, rupiah  # noqa: F401  (diekspor ulang untuk halaman)

# Warna status dari token Verika (success/warning/danger + *-soft); semua lolos WCAG AA
STATUS = {
    "SETUJU": ("✓", "Setuju", "#067647", "#ECFDF3"),
    "TINJAU": ("!", "Tinjau", "#B54708", "#FFFAEB"),
    "TOLAK": ("✕", "Tolak", "#B42318", "#FEF3F2"),
}
IKON_STATUS = {"SETUJU": "check", "TINJAU": "clock", "TOLAK": "x"}
STATUS_NASABAH = {"SETUJU": "Disetujui", "TINJAU": "Sedang ditinjau", "TOLAK": "Ditolak"}

_DIR_IKON = Path(__file__).resolve().parent / "aset" / "ikon"


@lru_cache(maxsize=None)
def ikon(nama: str, ukuran: int = 20, tebal: float = 1.75) -> str:
    """SVG ikon Lucide (ISC) sebaris; warnanya mengikuti teks (currentColor)."""
    isi = (_DIR_IKON / f"{nama}.svg").read_text(encoding="utf-8")
    isi = re.sub(r"<!--.*?-->|<metadata>.*?</metadata>", "", isi, flags=re.S)  # buang metadata C2PA
    isi = re.sub(r'\sxmlns:\w+="[^"]*"', "", isi)
    # atribut ukuran hanya dibuang dari tag <svg> terluar, bukan dari <rect>/<circle> di dalamnya
    akar = re.search(r"<svg[^>]*>", isi).group(0)
    akar_baru = re.sub(r'\s(class|width|height|stroke-width)="[^"]*"', "", akar)
    akar_baru = akar_baru.replace("<svg", f'<svg width="{ukuran}" height="{ukuran}" stroke-width="{tebal}" '
                                          f'aria-hidden="true" style="flex:none"', 1)
    isi = isi.replace(akar, akar_baru, 1)
    return re.sub(r"\s+", " ", isi).strip()


def badge(keputusan: str, label: str | None = None, besar: bool = False) -> str:
    """HTML badge keputusan. Selalu ikon + teks, tidak hanya warna."""
    _, teks, fg, bg = STATUS[keputusan]
    kecil = 18 if besar else 14
    kelas = "vk-badge vk-badge-lg" if besar else "vk-badge"
    return (f'<span class="{kelas}" style="background:{bg};color:{fg}">'
            f'{ikon(IKON_STATUS[keputusan], kecil, 2.25)}{label or teks}</span>')


def tampil_badge(keputusan: str, label: str | None = None, besar: bool = False) -> None:
    st.markdown(badge(keputusan, label, besar), unsafe_allow_html=True)


def judul(teks: str, keterangan: str | None = None, label: str | None = None) -> None:
    """Header halaman: label kecil di atas, judul besar, satu kalimat keterangan."""
    lbl = f'<div class="hdr-label">{label}</div>' if label else ""
    ket = f'<p class="hdr-ket">{keterangan}</p>' if keterangan else ""
    st.markdown(f'<div class="hdr">{lbl}<h1 class="hdr-judul">{teks}</h1>{ket}</div>',
                unsafe_allow_html=True)


def sapaan() -> str:
    """Salam sesuai jam di Jakarta (WIB)."""
    from datetime import datetime, timedelta, timezone
    jam = datetime.now(timezone(timedelta(hours=7))).hour
    if 4 <= jam < 11:
        return "Selamat pagi"
    if 11 <= jam < 15:
        return "Selamat siang"
    if 15 <= jam < 18:
        return "Selamat sore"
    return "Selamat malam"          # 18.00–03.59


def angka(x: float | None, desimal: int = 3) -> str:
    """0.835 -> '0,835'; None -> '—'"""
    return "—" if x is None else f"{x:.{desimal}f}".replace(".", ",")


def gaya_global() -> None:
    """CSS Verika. Warna dasar ada di .streamlit/config.toml; nilai di sini = token tokens.json."""
    st.markdown("""
<style>
:root {
  --brand-900:#0B1F3A; --brand-700:#14325C; --on-brand-muted:#A8B8D0;
  --primary:#1D4ED8; --primary-hover:#1E40AF; --primary-soft:#EFF4FF;
  --accent:#0B7A6E; --accent-soft:#E6F6F3;
  --bg:#F5F7FA; --surface:#FFFFFF; --surface-2:#F2F4F7; --border:#E4E7EC; --border-strong:#858FA1;
  --text:#0B1324; --text-2:#475467; --text-3:#667085;
  --success:#067647; --success-soft:#ECFDF3; --warning:#B54708; --warning-soft:#FFFAEB;
  --danger:#B42318; --danger-soft:#FEF3F2;
  --shadow-sm:0 1px 2px rgba(11,19,36,.06), 0 1px 3px rgba(11,19,36,.08);
  --shadow-md:0 4px 8px -2px rgba(11,19,36,.08), 0 2px 4px -2px rgba(11,19,36,.05);
  --mono: ui-monospace, "Cascadia Mono", Consolas, monospace;
}
.mono, .vk-num { font-family: var(--mono); font-variant-numeric: tabular-nums; }
.block-container { padding-top: 2rem; max-width: 1200px; }
h1, h2, h3 { letter-spacing: -0.01em; }
[data-testid="stHeading"] h3 { font-size: 1.1rem !important; font-weight: 600 !important; }

/* Header halaman */
.hdr { margin: 0 0 1.5rem; display:flex; justify-content:space-between; align-items:flex-end; gap:1rem; }
.hdr-label { font-size:11px; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--text-3); }
.hdr-judul { font-size:28px !important; line-height:34px !important; font-weight:700 !important;
  letter-spacing:-0.02em; margin:.3rem 0 .25rem !important; padding:0 !important; color:var(--text); }
.hdr-ket { color:var(--text-2); font-size:15px; margin:0; }

/* Kartu: container border & metric */
[data-testid="stVerticalBlockBorderWrapper"] { background:var(--surface); border-color:var(--border) !important;
  border-radius:16px !important; box-shadow:var(--shadow-sm); }
[data-testid="stMetric"] { background:var(--surface); border-radius:16px; box-shadow:var(--shadow-sm); }
[data-testid="stMetricLabel"] p { font-weight:500; color:var(--text-2); font-size:13px; }
[data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; font-weight:700; letter-spacing:-0.02em; }
[data-testid="stExpander"] details { background:var(--surface); border-radius:16px; }
[data-testid="stDataFrame"] { border-radius:12px; overflow:hidden; }
[data-testid="stAlert"] { border-radius:12px; }

/* Tombol */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button,
[data-testid="stPageLink"] a { font-weight:600; border-radius:12px; min-height:44px; transition:all .15s ease-out; }
.stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] {
  box-shadow: var(--shadow-sm); }
.stButton button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
  background:var(--primary-hover); border-color:var(--primary-hover); }
.stButton button[kind="secondary"] { background:var(--surface); }
.stTextInput input, .stNumberInput input, .stDateInput input { min-height:44px; }

/* Sidebar */
[data-testid="stSidebar"] { border-right:none; }
[data-testid="stSidebarNavLink"] { border-radius:12px; margin:2px 0; padding:8px 12px; }
[data-testid="stSidebarNavLink"] span { color:#C9D4E5 !important; font-weight:500; }
[data-testid="stSidebarNavLink"]:hover { background:rgba(255,255,255,.06); }
[data-testid="stSidebarNavLink"][aria-current="page"] { background:var(--brand-700); }
[data-testid="stSidebarNavLink"][aria-current="page"] span { color:#FFFFFF !important; font-weight:600; }
[data-testid="stNavSectionHeader"] { color:var(--on-brand-muted) !important; font-size:11px !important;
  letter-spacing:.08em; text-transform:uppercase; }
[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.08); }
[data-testid="stSidebar"] .stButton button { background:transparent; border-color:rgba(255,255,255,.14); color:#FFFFFF; }
[data-testid="stSidebar"] .stButton button:hover { background:rgba(255,255,255,.06); border-color:rgba(255,255,255,.28); }
.side-user { display:flex; gap:12px; align-items:center; padding:4px 2px 12px; }
.side-avatar { width:40px; height:40px; border-radius:999px; background:var(--primary); color:#FFFFFF;
  display:flex; align-items:center; justify-content:center; font-weight:600; font-size:14px; }
.side-nama { font-weight:600; color:#FFFFFF; line-height:1.25; font-size:14px; }
.side-peran { font-size:12px; color:var(--on-brand-muted); }

/* Label data sintetis */
.pita-data { text-align:right; margin:-0.75rem 0 0.75rem; }
.pita-data span { display:inline-flex; gap:6px; align-items:center; background:var(--surface);
  color:var(--text-2); border:1px solid var(--border); font-size:12px; font-weight:500;
  padding:4px 10px; border-radius:999px; }

/* Badge */
.vk-badge { display:inline-flex; align-items:center; gap:4px; font-size:12px; font-weight:600; line-height:16px;
  padding:4px 10px 4px 8px; border-radius:999px; white-space:nowrap; }
.vk-badge-lg { font-size:15px; padding:6px 14px 6px 10px; gap:6px; }

/* Panel merek (login) */
.merek { background:var(--brand-900); color:#FFFFFF; border-radius:24px; padding:40px 36px; min-height:540px;
  display:flex; flex-direction:column; justify-content:space-between; position:relative; overflow:hidden;
  background-image: radial-gradient(rgba(168,184,208,.22) 1.5px, transparent 1.6px); background-size:32px 32px;
  background-position: 16px 16px; }
.merek > * { position:relative; z-index:1; }
.merek-tanda { display:flex; align-items:center; gap:12px; font-weight:700; font-size:20px; }
.merek h2 { color:#FFFFFF !important; font-size:30px !important; font-weight:700 !important; letter-spacing:-.02em;
  line-height:1.2 !important; margin:28px 0 12px !important; padding:0 !important; }
.merek p { color:var(--on-brand-muted); font-size:15px; }
.merek ul { list-style:none; padding:0; margin:20px 0 0; }
.merek li { margin:12px 0; color:#E6ECF5; display:flex; gap:12px; align-items:flex-start; font-size:14px; }
.merek li .bul { width:28px; height:28px; border-radius:8px; background:var(--brand-700); color:#9DB6FF;
  display:flex; align-items:center; justify-content:center; flex:none; }
.merek-angka { display:flex; gap:12px; }
.merek-angka div { flex:1; background:var(--brand-700); border-radius:16px; padding:14px 16px;
  font-size:22px; font-weight:700; letter-spacing:-.02em; }
.merek-angka small { display:block; font-size:12px; font-weight:500; color:var(--on-brand-muted); letter-spacing:0; }

/* Stepper e-KYC */
.stepper { display:flex; align-items:center; gap:12px; margin:0 0 1.5rem; flex-wrap:wrap; }
.langkah { display:flex; align-items:center; gap:8px; color:var(--text-3); font-weight:500; font-size:14px; }
.langkah .bulat { width:28px; height:28px; border-radius:999px; display:flex; align-items:center;
  justify-content:center; border:1.5px solid var(--border-strong); background:var(--surface); font-size:13px; font-weight:600; }
.langkah.aktif { color:var(--text); font-weight:600; }
.langkah.aktif .bulat { border-color:var(--primary); background:var(--primary); color:#FFF; }
.langkah.selesai { color:var(--text-2); }
.langkah.selesai .bulat { border-color:var(--accent); background:var(--accent); color:#FFF; }
.garis { width:40px; height:1.5px; background:var(--border); }

/* Layar hasil */
.hasil { display:flex; gap:20px; align-items:center; background:var(--surface); border-radius:24px;
  padding:28px; box-shadow:var(--shadow-md); border:1px solid var(--border); }
.hasil .ikon { width:64px; height:64px; min-width:64px; border-radius:20px; background:var(--latar);
  color:var(--warna); display:flex; align-items:center; justify-content:center; }
.hasil .lbl { font-size:11px; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--warna); }
.hasil h3 { margin:4px 0 6px !important; padding:0 !important; color:var(--text); font-size:20px !important; font-weight:600 !important; }
.hasil .meta { color:var(--text-3); font-size:13px; }

/* ===== Dashboard ===== */
.dash-top { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; margin-bottom:24px; }
.dash-top h1 { font-size:28px !important; line-height:34px !important; font-weight:700 !important;
  letter-spacing:-.02em; margin:4px 0 4px !important; padding:0 !important; }
.dash-top p { margin:0; color:var(--text-2); }
.lonceng { position:relative; width:44px; height:44px; border-radius:12px; background:var(--surface);
  border:1px solid var(--border); display:flex; align-items:center; justify-content:center; color:var(--text);
  box-shadow:var(--shadow-sm); flex:none; }
.lonceng .titik { position:absolute; top:-6px; right:-6px; min-width:20px; height:20px; padding:0 5px;
  border-radius:999px; background:var(--danger); color:#FFF; font-size:11px; font-weight:700;
  display:flex; align-items:center; justify-content:center; border:2px solid var(--bg); }
.konfig { display:flex; gap:14px; align-items:center; background:var(--surface); border:1px solid var(--border);
  border-radius:16px; padding:14px 18px; margin-bottom:16px; box-shadow:var(--shadow-sm); }
.konfig .ik { width:40px; height:40px; border-radius:12px; background:var(--accent-soft); color:var(--accent);
  display:flex; align-items:center; justify-content:center; flex:none; }
.konfig b { color:var(--text); font-weight:600; } .konfig small { display:block; color:var(--text-3); font-size:13px; margin-top:2px; }
.konfig .tag { margin-left:auto; }
@media (max-width: 640px) { .konfig { flex-wrap:wrap; } .konfig .tag { margin-left:0; } .legenda b { font-size:17px; } }

.stat-grid { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:16px; margin-bottom:16px; }
.stat-grid.dua { grid-template-columns:repeat(2, minmax(0,1fr)); }
@media (max-width: 1100px) { .stat-grid { grid-template-columns:repeat(2, minmax(0,1fr)); } }
@media (max-width: 640px) { .stat-grid { grid-template-columns:1fr; } .dash-top h1 { font-size:22px !important; } }
.stat { background:var(--surface); border:1px solid var(--border); border-radius:16px; padding:20px;
  box-shadow:var(--shadow-sm); display:flex; flex-direction:column; gap:10px; min-width:0; }
.stat-lbl { display:flex; align-items:center; gap:10px; color:var(--text-2); font-size:13px; font-weight:500; }
.stat-ico { width:32px; height:32px; border-radius:10px; background:var(--primary-soft); color:var(--primary);
  display:flex; align-items:center; justify-content:center; flex:none; }
.stat-val { font-size:28px; line-height:34px; font-weight:700; letter-spacing:-.02em; color:var(--text);
  font-variant-numeric: tabular-nums; }
.stat-foot { display:flex; align-items:center; gap:8px; flex-wrap:wrap; color:var(--text-3); font-size:13px; }
.delta { display:inline-flex; align-items:center; gap:2px; font-weight:600; font-size:12px; padding:2px 8px 2px 6px; border-radius:999px; }
.delta.baik { color:var(--success); background:var(--success-soft); }
.delta.buruk { color:var(--danger); background:var(--danger-soft); }
.delta.netral { color:var(--text-2); background:var(--surface-2); }
.bar-kap { height:6px; background:var(--surface-2); border-radius:999px; overflow:hidden; }
.bar-kap span { display:block; height:100%; border-radius:999px; }

.panel-hd { display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; }
.panel-hd h3 { margin:0 !important; padding:0 !important; font-size:16px !important; font-weight:600 !important; }
.panel-hd small { color:var(--text-3); font-size:13px; }
.sebaran { display:flex; height:12px; border-radius:999px; overflow:hidden; gap:3px; margin:6px 0 16px; }
.sebaran span { display:block; height:100%; }
.legenda { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }
.legenda div { background:var(--surface-2); border-radius:12px; padding:12px 14px; }
.legenda b { display:block; font-size:20px; font-weight:700; font-variant-numeric:tabular-nums; color:var(--text); }
.legenda span { display:flex; align-items:center; gap:6px; font-size:13px; color:var(--text-2); }
.legenda i { width:8px; height:8px; border-radius:999px; display:inline-block; }
.biaya-baris { display:grid; grid-template-columns: 1fr auto; gap:4px 12px; align-items:center; margin:14px 0 0; }
.biaya-baris .nm { font-size:14px; color:var(--text); } .biaya-baris .nm small { color:var(--text-3); margin-left:6px; }
.biaya-baris .rp { font-size:14px; font-weight:600; text-align:right; font-variant-numeric:tabular-nums; }
.biaya-baris .trk { grid-column: 1 / -1; height:6px; background:var(--surface-2); border-radius:999px; overflow:hidden; }
.biaya-baris .trk span { display:block; height:100%; border-radius:999px; }

.akt { display:flex; align-items:center; gap:12px; padding:12px 0; border-bottom:1px solid var(--border); }
.akt:last-child { border-bottom:none; }
.akt-av { width:36px; height:36px; border-radius:999px; background:var(--surface-2); color:var(--text-2);
  display:flex; align-items:center; justify-content:center; font-size:13px; font-weight:600; flex:none; }
.akt-isi { flex:1; min-width:0; }
.akt-isi b { display:block; font-size:14px; font-weight:600; color:var(--text); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.akt-isi small { display:block; font-size:12px; color:var(--text-3); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.skor { font-family:var(--mono); font-size:13px; font-weight:600; color:var(--danger); }
.kosong { text-align:center; padding:28px 12px; color:var(--text-2); }
.kosong .ik { width:48px; height:48px; border-radius:14px; background:var(--surface-2); color:var(--text-3);
  display:inline-flex; align-items:center; justify-content:center; margin-bottom:8px; }
.kosong b { display:block; color:var(--text); }
.aksi-lbl { font-size:11px; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--text-3); margin:8px 0 8px; }
/* ===== Autentikasi ===== */
.auth-kepala .hdr-label { color:var(--primary); }
.auth-kepala h1 { font-size:28px !important; line-height:34px !important; font-weight:700 !important;
  letter-spacing:-.02em; margin:6px 0 6px !important; padding:0 !important; }
.auth-kepala p { color:var(--text-2); margin:0 0 8px; font-size:15px; }
.merek-mini { display:none; align-items:center; gap:10px; font-weight:700; font-size:18px; color:var(--brand-900); margin-bottom:12px; }
.merek-mini span { width:36px; height:36px; border-radius:10px; background:var(--brand-900); color:#FFF;
  display:flex; align-items:center; justify-content:center; }
@media (max-width: 768px) { .merek, .merek-catatan { display:none !important; } .merek-mini { display:flex; } }
.pemisah { display:flex; align-items:center; gap:12px; color:var(--text-3); font-size:12px; margin:20px 0 10px; }
.pemisah:before, .pemisah:after { content:""; flex:1; height:1px; background:var(--border); }
.aman { display:flex; align-items:center; gap:8px; color:var(--text-3); font-size:12px; margin-top:16px; }
.syarat-daftar { display:flex; flex-wrap:wrap; gap:6px 16px; margin:-4px 0 12px; }
.syarat { display:flex; align-items:center; gap:6px; font-size:13px; color:var(--text-3); }
.syarat .b { width:18px; height:18px; border-radius:999px; border:1.5px solid var(--border-strong);
  display:flex; align-items:center; justify-content:center; }
.syarat.ok { color:var(--success); } .syarat.ok .b { background:var(--success); border-color:var(--success); color:#FFF; }
.kode-demo { display:flex; align-items:center; gap:14px; background:var(--primary-soft); border:1px dashed #9DB6FF;
  border-radius:16px; padding:14px 16px; margin:4px 0 16px; }
.kode-demo .ik { width:40px; height:40px; border-radius:12px; background:var(--surface); color:var(--primary);
  display:flex; align-items:center; justify-content:center; flex:none; }
.kode-demo small { display:block; color:var(--text-2); font-size:12px; }
.kode-demo b { font-family:var(--mono); font-size:24px; letter-spacing:.2em; color:var(--text); }

/* Splash: tampil sekali per sesi, lalu memudar (CSS saja, tidak menahan aplikasi) */
.splash { position:fixed; inset:0; z-index:999999; background:var(--brand-900); display:flex; flex-direction:column;
  align-items:center; justify-content:center; gap:18px; color:#FFF; pointer-events:none;
  animation: splash-hilang .35s ease-out 1.1s forwards;
  background-image: radial-gradient(rgba(168,184,208,.18) 1.5px, transparent 1.6px); background-size:32px 32px; }
.splash .tanda { width:72px; height:72px; border-radius:20px; background:var(--primary); display:flex; align-items:center;
  justify-content:center; animation: splash-muncul .4s ease-out both; }
.splash .nama { font-size:28px; font-weight:700; letter-spacing:-.02em; animation: splash-muncul .4s ease-out .08s both; }
.splash .status { font-size:13px; color:var(--on-brand-muted); display:flex; gap:8px; align-items:center; }
.splash .jalur { width:160px; height:3px; border-radius:999px; background:var(--brand-700); overflow:hidden; }
.splash .jalur span { display:block; height:100%; width:40%; background:#9DB6FF; border-radius:999px;
  animation: splash-jalan 1s ease-in-out infinite; }
@keyframes splash-hilang { to { opacity:0; visibility:hidden; } }
@keyframes splash-muncul { from { opacity:0; transform:translateY(6px) scale(.96); } }
@keyframes splash-jalan { from { transform:translateX(-100%); } to { transform:translateX(250%); } }
@media (prefers-reduced-motion: reduce) { .splash { display:none; } }
/* ===== Analitik ===== */
.kebijakan { display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:16px; margin:8px 0 16px; }
@media (max-width: 900px) { .kebijakan { grid-template-columns:1fr; } }
.kbj { background:var(--surface); border:1px solid var(--border); border-radius:16px; padding:18px 20px; box-shadow:var(--shadow-sm); }
.kbj.unggul { border-color:var(--primary); box-shadow:0 0 0 1px var(--primary), var(--shadow-md); }
.kbj .kd { display:flex; justify-content:space-between; align-items:center; gap:8px; }
.kbj .kode { width:28px; height:28px; border-radius:8px; background:var(--surface-2); color:var(--text-2); font-weight:700;
  display:flex; align-items:center; justify-content:center; font-size:13px; }
.kbj.unggul .kode { background:var(--primary); color:#FFF; }
.kbj h4 { margin:10px 0 2px !important; padding:0 !important; font-size:15px !important; font-weight:600 !important; }
.kbj .biaya { font-size:26px; font-weight:700; letter-spacing:-.02em; font-variant-numeric:tabular-nums; margin:10px 0 2px; }
.kbj dl { display:grid; grid-template-columns:1fr auto; gap:6px 12px; margin:12px 0 0; font-size:13px; }
.kbj dt { color:var(--text-2); } .kbj dd { margin:0; font-weight:600; text-align:right; font-variant-numeric:tabular-nums; }
.temuan { display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:16px; }
@media (max-width: 900px) { .temuan { grid-template-columns:1fr; } }
.temuan > div { background:var(--surface); border:1px solid var(--border); border-radius:16px; padding:18px; }
.temuan .ik { width:36px; height:36px; border-radius:10px; display:flex; align-items:center; justify-content:center; margin-bottom:10px; }
.temuan b { display:block; font-size:22px; font-weight:700; font-variant-numeric:tabular-nums; }
.temuan p { margin:4px 0 0; font-size:13px; color:var(--text-2); }
.ubah { display:flex; flex-direction:column; gap:6px; margin-top:8px; font-size:13px; }
.ubah div { display:flex; justify-content:space-between; color:var(--text-2); }
.ubah b { font-family:var(--mono); color:var(--text); }

/* ===== Akun: profil, keamanan, notifikasi ===== */
.profil-hero { display:flex; gap:20px; align-items:center; background:var(--surface); border:1px solid var(--border);
  border-radius:20px; padding:24px; box-shadow:var(--shadow-sm); margin-bottom:16px; }
.profil-hero .av { width:72px; height:72px; border-radius:999px; background:var(--brand-900); color:#FFF; font-size:26px;
  font-weight:700; display:flex; align-items:center; justify-content:center; flex:none; }
.profil-hero h2 { margin:0 !important; padding:0 !important; font-size:22px !important; font-weight:700 !important; }
.profil-hero .meta { color:var(--text-2); font-size:14px; display:flex; gap:14px; flex-wrap:wrap; margin-top:4px; }
.profil-hero .meta span { display:inline-flex; align-items:center; gap:6px; }
.notif { display:flex; gap:14px; padding:14px 16px; border-bottom:1px solid var(--border); align-items:flex-start; }
.notif:last-child { border-bottom:none; }
.notif.baru { background:var(--primary-soft); }
.notif .ik { width:36px; height:36px; border-radius:10px; display:flex; align-items:center; justify-content:center; flex:none; }
.notif .isi { flex:1; min-width:0; } .notif b { font-size:14px; font-weight:600; display:flex; gap:8px; align-items:center; }
.notif .isi p { margin:2px 0 0; font-size:13px; color:var(--text-2); }
.notif .wkt { color:var(--text-3); font-size:12px; white-space:nowrap; }
.notif .titik-baru { width:8px; height:8px; border-radius:999px; background:var(--primary); display:inline-block; }
.pref { display:flex; justify-content:space-between; gap:16px; align-items:center; }

/* ===== Audit & konfigurasi ===== */
.integritas { display:flex; gap:16px; align-items:center; border-radius:16px; padding:18px 20px; margin-bottom:16px; border:1px solid; }
.integritas.utuh { background:var(--success-soft); border-color:#A6E3C2; }
.integritas.rusak { background:var(--danger-soft); border-color:#FDA29B; }
.integritas.netral { background:var(--surface); border-color:var(--border); }
.integritas .ik { width:44px; height:44px; border-radius:12px; display:flex; align-items:center; justify-content:center; flex:none; }
.integritas.utuh .ik { background:var(--success); color:#FFF; } .integritas.rusak .ik { background:var(--danger); color:#FFF; }
.integritas.netral .ik { background:var(--surface-2); color:var(--text-2); }
.integritas b { display:block; font-size:16px; } .integritas small { color:var(--text-2); font-size:13px; }
.aud { display:flex; gap:12px; padding:12px 4px; border-bottom:1px solid var(--border); align-items:flex-start; }
.aud:last-child { border-bottom:none; }
.aud .ik { width:32px; height:32px; border-radius:10px; display:flex; align-items:center; justify-content:center; flex:none; }
.aud .isi { flex:1; min-width:0; } .aud b { font-size:14px; font-weight:600; }
.aud .rinci { color:var(--text-2); font-size:13px; margin-top:2px; }
.aud .chip { display:inline-block; background:var(--surface-2); border-radius:6px; padding:1px 7px; margin:4px 4px 0 0;
  font-family:var(--mono); font-size:11px; color:var(--text-2); }
.aud .wkt { color:var(--text-3); font-size:12px; white-space:nowrap; text-align:right; }
.aud .hash { font-family:var(--mono); font-size:11px; color:var(--text-3); }
.judul-usulan { font-size:18px; font-weight:700; letter-spacing:-.01em; color:var(--text); margin:4px 0 2px; }
.dampak { display:grid; grid-template-columns: 1.4fr 1fr 1fr auto; gap:0; border:1px solid var(--border); border-radius:12px;
  overflow:hidden; font-size:14px; margin:12px 0 4px; }
.dampak > div { padding:10px 14px; border-bottom:1px solid var(--border); display:flex; align-items:center; }
.dampak > div:nth-last-child(-n+4) { border-bottom:none; }
.dampak .h { background:var(--surface-2); font-size:12px; font-weight:600; color:var(--text-2); }
.dampak .n { font-variant-numeric:tabular-nums; justify-content:flex-end; } .dampak .b { font-weight:600; }

/* ===== Antrean & detail kasus ===== */
.kasus-kepala { display:flex; justify-content:space-between; gap:16px; align-items:flex-start; }
.kasus-kepala h2 { font-size:22px !important; font-weight:700 !important; letter-spacing:-.02em; margin:4px 0 4px !important; padding:0 !important; }
.kasus-kepala .meta { display:flex; gap:12px; flex-wrap:wrap; color:var(--text-2); font-size:13px; align-items:center; }
.kasus-kepala .meta span { display:inline-flex; gap:6px; align-items:center; }
.skor-risiko { text-align:right; flex:none; }
.skor-risiko b { display:block; font-family:var(--mono); font-size:28px; line-height:32px; font-weight:700; }
.skor-risiko small { font-size:12px; color:var(--text-3); }
.skor-risiko .pita { height:6px; width:120px; border-radius:999px; background:var(--surface-2); overflow:hidden; margin:6px 0 4px auto; }
.skor-risiko .pita span { display:block; height:100%; border-radius:999px; }
.mengapa { background:var(--warning-soft); border-radius:14px; padding:14px 16px; margin:16px 0; color:var(--text); }
.mengapa .jdl { display:flex; gap:8px; align-items:center; font-weight:600; color:var(--warning); font-size:14px; margin-bottom:6px; }
.mengapa ul { margin:0; padding-left:20px; font-size:14px; } .mengapa li { margin:3px 0; }
.lapisan { border:1px solid var(--border); border-radius:14px; overflow:hidden; }
.lap { display:grid; grid-template-columns: 28px 1fr auto auto; gap:12px; align-items:center; padding:11px 14px;
  border-bottom:1px solid var(--border); font-size:14px; }
.lap:last-child { border-bottom:none; }
.lap .tt { width:24px; height:24px; border-radius:999px; display:flex; align-items:center; justify-content:center; }
.lap.ok .tt { background:var(--success-soft); color:var(--success); }
.lap.gagal { background:var(--danger-soft); } .lap.gagal .tt { background:var(--danger); color:#FFF; }
.lap .nm { font-weight:500; } .lap .nl { font-family:var(--mono); font-weight:600; text-align:right; }
.lap .am { color:var(--text-3); font-size:12px; text-align:right; min-width:150px; }
.lap.gagal .nl { color:var(--danger); }
[class*="st-key-tpl_"] button { min-height:32px !important; border-radius:999px !important; font-size:12px !important;
  font-weight:500 !important; padding:2px 10px !important; background:var(--surface-2) !important; border-color:transparent !important; color:var(--text-2) !important; }
[class*="st-key-tpl_"] button:hover { background:var(--primary-soft) !important; color:var(--primary) !important; }
.st-key-btn_tolak button, .st-key-ya_tolak button { background:var(--surface); color:var(--danger); border-color:#FDA29B; }
.st-key-btn_tolak button:hover { background:var(--danger-soft); border-color:var(--danger); color:var(--danger); }
.st-key-ya_tolak button { background:var(--danger) !important; color:#FFF !important; border-color:var(--danger) !important; }
.st-key-ya_tolak button:hover { background:#912018 !important; }
@media (max-width: 640px) { .lap { grid-template-columns: 28px 1fr auto; } .lap .am { display:none; }
  .kasus-kepala { flex-direction:column; } .skor-risiko { text-align:left; } .skor-risiko .pita { margin-left:0; } }

/* ===== Nasabah (mobile-first) ===== */
.hero { background:var(--brand-900); color:#FFF; border-radius:24px; padding:28px; position:relative; overflow:hidden;
  background-image: radial-gradient(rgba(168,184,208,.18) 1.5px, transparent 1.6px); background-size:28px 28px;
  box-shadow: var(--shadow-md); margin-bottom:16px; }
.hero .over { font-size:11px; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--on-brand-muted); }
.hero h2 { color:#FFF !important; font-size:24px !important; font-weight:700 !important; letter-spacing:-.02em;
  margin:10px 0 6px !important; padding:0 !important; line-height:1.25 !important; }
.hero p { color:#C9D4E5; margin:0; font-size:15px; }
.hero .pil { display:inline-flex; align-items:center; gap:6px; padding:5px 12px 5px 8px; border-radius:999px;
  font-size:12px; font-weight:600; }
.hero .baris { display:flex; gap:10px; margin-top:20px; flex-wrap:wrap; }
.hero .baris div { background:var(--brand-700); border-radius:14px; padding:10px 14px; font-size:13px; color:#C9D4E5;
  display:flex; gap:8px; align-items:center; }
.hero .baris b { color:#FFF; font-weight:600; }
.hero .prog { display:flex; gap:6px; margin-top:20px; }
.hero .prog span { flex:1; height:4px; border-radius:999px; background:var(--brand-700); }
.hero .prog span.on { background:#9DB6FF; }

.kartu { background:var(--surface); border:1px solid var(--border); border-radius:16px; padding:20px;
  box-shadow:var(--shadow-sm); margin-bottom:16px; }
.kartu h3 { margin:0 0 12px !important; padding:0 !important; font-size:16px !important; font-weight:600 !important; }
.daftar-ik { display:flex; flex-direction:column; gap:14px; }
.daftar-ik > div { display:flex; gap:12px; align-items:flex-start; font-size:14px; color:var(--text); }
.daftar-ik small { display:block; color:var(--text-3); font-size:13px; margin-top:2px; }
.daftar-ik .ik { width:36px; height:36px; border-radius:10px; background:var(--primary-soft); color:var(--primary);
  display:flex; align-items:center; justify-content:center; flex:none; }
.daftar-ik.teal .ik { background:var(--accent-soft); color:var(--accent); }

.pgj { display:flex; align-items:center; gap:12px; padding:12px 0; border-bottom:1px solid var(--border); }
.pgj:last-child { border-bottom:none; }
.pgj .ik { width:40px; height:40px; border-radius:12px; display:flex; align-items:center; justify-content:center; flex:none; }
.pgj .isi { flex:1; min-width:0; }
.pgj b { display:block; font-size:14px; font-weight:600; }
.pgj small { display:block; color:var(--text-3); font-size:12px; }

.lini { position:relative; margin:4px 0 0; }
.lini-t { display:flex; gap:14px; position:relative; padding-bottom:18px; }
.lini-t:last-child { padding-bottom:0; }
.lini-t:not(:last-child):after { content:""; position:absolute; left:13px; top:28px; bottom:0; width:2px; background:var(--border); }
.lini-t.selesai:not(:last-child):after { background:var(--accent); }
.lini-t .tt { width:28px; height:28px; border-radius:999px; display:flex; align-items:center; justify-content:center; flex:none;
  border:2px solid var(--border-strong); background:var(--surface); color:var(--text-3); position:relative; z-index:1; }
.lini-t.selesai .tt { background:var(--accent); border-color:var(--accent); color:#FFF; }
.lini-t.aktif .tt { border-color:var(--primary); color:var(--primary); box-shadow:0 0 0 4px var(--primary-soft); }
.lini-t b { display:block; font-size:14px; font-weight:600; color:var(--text); }
.lini-t.menunggu b { color:var(--text-3); }
.lini-t small { display:block; color:var(--text-2); font-size:13px; }
.lini-t .wkt { color:var(--text-3); font-size:12px; margin-top:2px; }

.ringkas { display:grid; grid-template-columns: 140px 1fr; gap:10px 16px; font-size:14px; margin:4px 0 8px; }
.ringkas dt { color:var(--text-3); } .ringkas dd { margin:0; color:var(--text); font-weight:500; }
.lanjut { display:flex; gap:12px; align-items:flex-start; background:var(--surface-2); border-radius:12px; padding:14px 16px;
  font-size:14px; color:var(--text); margin-top:12px; }
.lanjut .ik { color:var(--primary); margin-top:1px; }

/* pilihan skenario wajah sebagai kartu (Streamlit 1.5x: div[data-selected] > label + caption) */
.st-key-pilih_profil [role="radiogroup"] { gap:10px; align-items:stretch; width:100%; }
.st-key-pilih_profil, .st-key-pilih_profil .stRadio, .st-key-pilih_profil [role="radiogroup"],
.st-key-pilih_profil [role="radiogroup"] > div { width:100% !important; max-width:100% !important; }
.st-key-pilih_profil [role="radiogroup"] > div { background:var(--surface); border:1px solid var(--border);
  border-radius:14px; padding:14px 16px; cursor:pointer; transition:border-color .15s ease-out, background .15s ease-out; }
.st-key-pilih_profil [role="radiogroup"] > div:hover { border-color:var(--border-strong); }
.st-key-pilih_profil [role="radiogroup"] > div[data-selected="true"] { border-color:var(--primary);
  background:var(--primary-soft); box-shadow:0 0 0 1px var(--primary); }
.st-key-pilih_profil [data-testid="stRadioOption"] p { font-weight:600; }
@media (max-width: 640px) { .ringkas { grid-template-columns: 1fr; gap:2px; } .ringkas dd { margin-bottom:10px; }
  .hero { padding:22px; } .hero h2 { font-size:21px !important; } }
@media (prefers-reduced-motion: reduce) { * { transition:none !important; animation:none !important; } }
</style>""", unsafe_allow_html=True)


def _panel_merek() -> str:
    cek = ikon("check", 16, 2.5)
    return f"""
<div class="merek">
  <div>
    <div class="merek-tanda">{ikon("shield-check", 28, 2)} Verika</div>
    <h2>Verifikasi identitas nasabah, cepat dan aman.</h2>
    <p>Portal e-KYC BPR Nusantara Digital memutuskan setiap pengajuan secara berlapis
       dan mengirim kasus meragukan ke analis.</p>
    <ul>
      <li><span class="bul">{cek}</span>Cek NIK, nama, wajah, liveness, dan perangkat dalam satu alur</li>
      <li><span class="bul">{cek}</span>Skor risiko mengurutkan antrean: kasus paling berisiko diperiksa dulu</li>
      <li><span class="bul">{cek}</span>NIK dan data wajah terenkripsi, setiap akses tercatat di jejak audit</li>
    </ul>
  </div>
  <div class="merek-angka">
    <div>−49%<small>biaya kecurangan*</small></div>
    <div>17/19<small>penipu di 20 teratas*</small></div>
    <div>6<small>lapisan cek</small></div>
  </div>
</div>
"""


PANEL_MEREK = _panel_merek()


def banner_data() -> None:
    """Label asal data yang selalu tampil."""
    st.markdown(f'<div class="pita-data"><span>{ikon("info", 14)} Data sintetis · seed 42 · offline</span></div>',
                unsafe_allow_html=True)


def stepper(langkah: list[str], aktif: int) -> None:
    bagian = []
    for i, nama in enumerate(langkah, 1):
        kelas = "aktif" if i == aktif else ("selesai" if i < aktif else "")
        isi = ikon("check", 14, 3) if i < aktif else str(i)
        bagian.append(f'<div class="langkah {kelas}"><div class="bulat">{isi}</div>{nama}</div>')
    st.markdown('<div class="stepper">' + '<div class="garis"></div>'.join(bagian) + "</div>",
                unsafe_allow_html=True)


def kartu_hasil(keputusan: str, judul_status: str, pesan: str, meta: str) -> None:
    _, _, fg, bg = STATUS[keputusan]
    st.markdown(f"""
<div class="hasil" style="--warna:{fg};--latar:{bg}">
  <div class="ikon">{ikon(IKON_STATUS[keputusan], 32, 2.25)}</div>
  <div><div class="lbl">{judul_status}</div><h3>{pesan}</h3><div class="meta">{meta}</div></div>
</div>""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Komponen halaman analis
# ---------------------------------------------------------------------------
BIRU, HIJAU, KUNING, MERAH, ABU = "#1D4ED8", "#067647", "#B54708", "#B42318", "#98A2B3"


def juta(x: float) -> str:
    """459980000 -> 'Rp460,0 jt'"""
    return f"Rp{x / 1e6:,.1f} jt".replace(",", "X").replace(".", ",").replace("X", ".")


def kartu_kpi(m: dict, pembanding: dict | None = None, kolom: int = 4) -> None:
    """Empat KPI utama, urut menurut kontribusi biaya. Delta dibanding konfigurasi aktif.

    kolom=2 menyusun kartu 2x2 untuk area yang sempit.
    """
    def d(kunci, fmt=lambda v: f"{v:+d}"):
        """Delta terhadap pembanding; disembunyikan bila tidak ada perubahan."""
        if pembanding is None or m[kunci] == pembanding[kunci]:
            return None
        return fmt(m[kunci] - pembanding[kunci])

    if kolom == 4:
        k1, k2, k3, k4 = st.columns(4)
    else:
        k1, k2 = st.columns(2)
        k3, k4 = st.columns(2)
    k1.metric("Penipu lolos otomatis", persen(m["persen_penipu_lolos"]),
              delta=d("penipu_lolos", lambda v: f"{v:+d} kasus"), delta_color="inverse",
              help="Penipuan yang langsung disetujui sistem tanpa tinjauan. Penyumbang biaya terbesar.",
              border=True)
    k1.caption(f"{m['penipu_lolos']} dari {m['jumlah_penipuan']} penipuan")
    k2.metric("Nasabah sah disetujui otomatis", persen(m["persen_sah_setuju"]),
              delta=d("sah_setuju", lambda v: f"{v:+d} nasabah"), border=True,
              help="Nasabah sah yang langsung lolos tanpa menunggu tinjauan.")
    k2.caption(f"{m['sah_setuju']} dari {m['jumlah_sah']} · ditolak {m['sah_tolak']}")
    k3.metric("Beban tinjauan manual", f"{m['beban_tinjauan']}",
              delta=d("beban_tinjauan", lambda v: f"{v:+d} kasus"), delta_color="inverse",
              border=True, help="Kasus berstatus TINJAU yang harus diperiksa analis.")
    k3.caption(f"Kapasitas tim {m['kapasitas_tinjauan']} per minggu"
               + (" · :red[**melebihi kapasitas**]" if m["melebihi_kapasitas"] else ""))
    k4.metric("Total biaya", juta(m["total_biaya"]),
              delta=d("total_biaya", lambda v: juta(v).replace("Rp-", "-Rp")), delta_color="inverse",
              border=True, help="Penipu lolos x Rp50 jt + sah ditolak x Rp500 rb + tinjauan x Rp30 rb.")
    k4.caption("per 1.200 pengajuan (±1 minggu)")


def bar_keputusan(m: dict):
    """Satu bar bertumpuk: sebaran SETUJU/TINJAU/TOLAK. Lebih mudah dibaca daripada pie."""
    import plotly.graph_objects as go

    fig = go.Figure()
    for nama, nilai, warna in (("✓ Setuju", m["jumlah_setuju"], "#A6E3C2"),
                               ("! Tinjau", m["beban_tinjauan"], "#FEDF89"),
                               ("✕ Tolak", m["jumlah_tolak"], "#FDA29B")):
        fig.add_bar(y=[""], x=[nilai], name=f"{nama} {nilai}", orientation="h",
                    marker_color=warna, text=f"{nama} {nilai}", textposition="inside",
                    insidetextanchor="middle", hovertemplate=f"{nama}: %{{x}}<extra></extra>")
    fig.update_layout(barmode="stack", height=90, margin=dict(l=0, r=0, t=0, b=0),
                      showlegend=False, xaxis=dict(visible=False), yaxis=dict(visible=False),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def tabel_lapisan(lapisan: list[dict]) -> None:
    import pandas as pd
    df = pd.DataFrame(lapisan)
    df["hasil"] = df["lolos"].map({True: "✓ lolos", False: "✕ gagal"})
    st.dataframe(df[["lapisan", "nilai", "ambang", "hasil"]], hide_index=True,
                 use_container_width=True,
                 column_config={"lapisan": "Lapisan", "nilai": "Skor / nilai",
                                "ambang": "Ambang", "hasil": "Hasil"})


# ---------------------------------------------------------------------------
# Komponen dashboard Verika — [UAS-BARU]
# ---------------------------------------------------------------------------
def html(isi: str) -> None:
    """Render HTML statis (komponen design system)."""
    st.markdown(isi, unsafe_allow_html=True)


def _pct(x: float, desimal: int = 1) -> str:
    return f"{x * 100:.{desimal}f}%".replace(".", ",")


def delta(teks: str, arah: str, baik: bool) -> str:
    """Badge delta. `baik` menentukan warna (arti bisnis), `arah` menentukan panah."""
    if arah == "sama":
        return f'<span class="delta netral">{teks}</span>'
    panah = ikon("arrow-down" if arah == "turun" else "arrow-up", 12, 2.5)
    return f'<span class="delta {"baik" if baik else "buruk"}">{panah}{teks}</span>'


def stat(label: str, nilai: str, ikon_nama: str, kaki: str = "", warna_ikon: str = "") -> str:
    gaya = f' style="{warna_ikon}"' if warna_ikon else ""
    return (f'<div class="stat"><div class="stat-lbl"><span class="stat-ico"{gaya}>{ikon(ikon_nama, 16, 2)}</span>'
            f'{label}</div><div class="stat-val">{nilai}</div><div class="stat-foot">{kaki}</div></div>')


def bar_kapasitas(beban: int, kapasitas: int) -> str:
    rasio = min(beban / kapasitas, 1) if kapasitas else 0
    warna = "var(--danger)" if beban > kapasitas else ("var(--warning)" if rasio >= .9 else "var(--accent)")
    return f'<div class="bar-kap" style="width:100%"><span style="width:{rasio * 100:.0f}%;background:{warna}"></span></div>'


def waktu_relatif(iso: str) -> str:
    """'2026-11-29T17:24:33' (UTC naif) -> '5 menit lalu'."""
    from datetime import datetime, timezone
    try:
        t = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc)
    except ValueError:
        return ""
    d = int((datetime.now(timezone.utc) - t).total_seconds())
    if d < 60:
        return "baru saja"
    if d < 3600:
        return f"{d // 60} menit lalu"
    if d < 86400:
        return f"{d // 3600} jam lalu"
    return f"{d // 86400} hari lalu"


def ribuan(n: int) -> str:
    """1200 -> '1.200'"""
    return f"{n:,}".replace(",", ".")


def rp(n: int) -> str:
    """500000 -> 'Rp500.000'"""
    return "Rp" + ribuan(n)


def inisial(nama: str) -> str:
    return "".join(b[0] for b in nama.split()[:2]).upper() or "?"


# ---------------------------------------------------------------------------
# Komponen autentikasi — [UAS-BARU]
# ---------------------------------------------------------------------------
def splash() -> None:
    html(f"""<div class="splash" aria-hidden="true">
  <div class="tanda">{ikon("shield-check", 40, 2)}</div><div class="nama">Verika</div>
  <div class="status">{ikon("lock", 14)} Menyiapkan koneksi aman…</div>
  <div class="jalur"><span></span></div></div>""")


def kepala_auth(label: str, judul_teks: str, keterangan: str) -> None:
    html(f'<div class="merek-mini"><span>{ikon("shield-check", 20, 2)}</span>Verika</div>'
         f'<div class="auth-kepala"><div class="hdr-label">{label}</div><h1>{judul_teks}</h1>'
         f'<p>{keterangan}</p></div>')


def checklist_password(password: str) -> None:
    """Syarat password yang langsung tercentang saat diketik."""
    from ekyc.security import masalah_password
    kurang = masalah_password(password or "")
    syarat = [("Minimal 8 karakter", "minimal 8 karakter"), ("Mengandung huruf", "mengandung huruf"),
              ("Mengandung angka", "mengandung angka")]
    isi = "".join(
        f'<div class="syarat{" ok" if k not in kurang else ""}"><span class="b">'
        f'{ikon("check", 12, 3) if k not in kurang else ""}</span>{t}</div>' for t, k in syarat)
    html(f'<div class="syarat-daftar">{isi}</div>')


def catatan_aman(teks: str = "Koneksi lokal · password disimpan sebagai hash bcrypt · data sintetis") -> None:
    html(f'<div class="aman">{ikon("lock", 14)}{teks}</div>')


# ---------------------------------------------------------------------------
# Komponen nasabah — [UAS-BARU]
# ---------------------------------------------------------------------------
BULAN_SINGKAT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def lebar_nasabah() -> None:
    """Halaman nasabah dibuat sempit seperti aplikasi ponsel, juga di desktop."""
    html("<style>.block-container{max-width:780px !important}</style>")


def waktu_wib(iso: str | None) -> str:
    """'2026-11-29T17:24:33' (UTC) -> '30 Nov 2026, 00.24 WIB'."""
    from datetime import datetime, timedelta, timezone
    if not iso:
        return ""
    t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    t = t.astimezone(timezone(timedelta(hours=7)))
    return f"{t.day} {BULAN_SINGKAT[t.month - 1]} {t.year}, {t:%H.%M} WIB"


def linimasa(tahap: list[dict]) -> str:
    ikon_k = {"selesai": ikon("check", 14, 3), "aktif": ikon("hourglass", 14, 2.25), "menunggu": ""}
    baris = []
    for t in tahap:
        wkt = f'<div class="wkt">{waktu_wib(t["waktu"])}</div>' if t.get("waktu") else ""
        baris.append(f'<div class="lini-t {t["keadaan"]}"><span class="tt">{ikon_k[t["keadaan"]]}</span>'
                     f'<div><b>{t["judul"]}</b><small>{t["keterangan"]}</small>{wkt}</div></div>')
    return '<div class="lini">' + "".join(baris) + "</div>"


def item_pengajuan(p: dict) -> str:
    _, _, fg, bg = STATUS[p["status"]]
    return (f'<div class="pgj"><span class="ik" style="background:{bg};color:{fg}">'
            f'{ikon(IKON_STATUS[p["status"]], 18, 2.25)}</span><div class="isi"><b>{p["id"]} · '
            f'{STATUS_NASABAH[p["status"]]}</b><small>{waktu_wib(p["dibuat_pada"])} · '
            f'NIK <span class="mono">{p["nik_masked"]}</span></small></div></div>')


# ---------------------------------------------------------------------------
# Komponen antrean analis — [UAS-BARU]
# ---------------------------------------------------------------------------
def alasan_poin(alasan: str) -> list[str]:
    """'perlu verifikasi manual: skor risiko 1,000 ≥ 0,130: wajah ...; perangkat ...'
    -> ['Skor risiko 1,000 ≥ 0,130', 'Wajah ...', 'Perangkat ...']"""
    teks = alasan.replace("perlu verifikasi manual: ", "")
    poin = []
    if teks.startswith("skor risiko") and ": " in teks:
        kepala, teks = teks.split(": ", 1)
        poin.append(kepala)
    poin += [p.strip() for p in teks.split(";") if p.strip()]
    return [p[:1].upper() + p[1:] for p in poin]


def tingkat_risiko(skor: float) -> tuple[str, str]:
    if skor >= 0.9:
        return "Tinggi", "var(--danger)"
    if skor >= 0.5:
        return "Sedang", "var(--warning)"
    return "Rendah", "var(--accent)"


def daftar_lapisan(lapisan: list[dict]) -> str:
    baris = []
    for l in lapisan:
        ok = l["lolos"]
        baris.append(f'<div class="lap {"ok" if ok else "gagal"}"><span class="tt">'
                     f'{ikon("check" if ok else "x", 14, 3)}</span><span class="nm">{l["lapisan"]}</span>'
                     f'<span class="nl">{l["nilai"]}</span><span class="am">ambang {l["ambang"]}</span></div>')
    return '<div class="lapisan">' + "".join(baris) + "</div>"


# ---------------------------------------------------------------------------
# Grafik Verika — [UAS-BARU]
# Palet kategori divalidasi (dataviz validate_palette.js, mode terang): lolos
# pita kecerahan, kejenuhan, pemisahan buta warna (ΔE >= 10,5) dan penglihatan
# normal. Oranye < 3:1 terhadap putih -> selalu ada legenda + tabel.
# Abu dipakai HANYA untuk pembanding/baseline, bukan sebagai kategori.
# ---------------------------------------------------------------------------
SERI = ["#1D4ED8", "#0E9384", "#F47230"]
BASELINE = "#98A2B3"
TINTA, TINTA_2, GARIS = "#0B1324", "#475467", "#E4E7EC"


def gaya_grafik(fig, tinggi: int = 320, legenda: bool = True):
    fig.update_layout(
        height=tinggi, margin=dict(l=4, r=8, t=8 if not legenda else 36, b=4),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", size=13, color=TINTA_2),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=GARIS, font=dict(color=TINTA, size=13)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None, font=dict(color=TINTA_2)),
        showlegend=legenda, bargap=0.35, barcornerradius=4, separators=",.",
    )
    fig.update_xaxes(showgrid=False, linecolor=GARIS, ticks="", zeroline=False, title_font=dict(size=12))
    fig.update_yaxes(gridcolor="#F2F4F7", linecolor="rgba(0,0,0,0)", zeroline=False, title_font=dict(size=12))
    return fig


def tampil_grafik(fig) -> None:
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# ---------------------------------------------------------------------------
# Jejak audit — [UAS-BARU]
# (label, ikon, gaya) — gaya: "ok" | "info" | "peringatan" | "bahaya" | "netral"
# ---------------------------------------------------------------------------
AKSI_AUDIT = {
    "LOGIN": ("Masuk", "log-out", "info"),
    "LOGIN_GAGAL": ("Gagal masuk", "circle-x", "peringatan"),
    "LOGIN_DITOLAK_TERKUNCI": ("Masuk ditolak: akun terkunci", "lock", "bahaya"),
    "AKUN_TERKUNCI": ("Akun dikunci 15 menit", "lock", "bahaya"),
    "REGISTER": ("Akun nasabah dibuat", "user-check", "info"),
    "RESET_DIMINTA": ("Kode reset password diminta", "smartphone", "netral"),
    "RESET_GAGAL": ("Kode reset salah", "circle-x", "peringatan"),
    "RESET_PASSWORD": ("Password diatur ulang", "lock", "info"),
    "PENGAJUAN_DIBUAT": ("Pengajuan e-KYC dibuat", "receipt-text", "netral"),
    "KEPUTUSAN_OTOMATIS": ("Keputusan otomatis", "sparkles", "netral"),
    "LIHAT_DETAIL": ("Detail kasus dibuka", "file-search", "netral"),
    "TINJAUAN": ("Keputusan analis", "user-check", "ok"),
    "KONFIG_DIUSULKAN": ("Konfigurasi diusulkan", "sliders-horizontal", "info"),
    "KONFIG_AKTIF": ("Konfigurasi disahkan", "badge-check", "ok"),
    "MODEL_DILATIH": ("Model risiko dilatih", "chart-line", "info"),
    "EKSPOR_AUDIT": ("Jejak audit diekspor", "download", "peringatan"),
    "PASSWORD_DIGANTI": ("Password diganti", "lock", "info"),
    "PASSWORD_GAGAL_DIGANTI": ("Ganti password gagal: password lama salah", "circle-x", "peringatan"),
    "PROFIL_DIUBAH": ("Profil diubah", "user", "netral"),
    "DATA_DIEKSPOR": ("Data pribadi diunduh", "download", "netral"),
}
_GAYA_AUDIT = {"ok": ("var(--success-soft)", "var(--success)"), "info": ("var(--primary-soft)", "var(--primary)"),
               "peringatan": ("var(--warning-soft)", "var(--warning)"), "bahaya": ("var(--danger-soft)", "var(--danger)"),
               "netral": ("var(--surface-2)", "var(--text-2)")}


def entri_audit(e: dict) -> str:
    import json as _json
    label, ik, gaya = AKSI_AUDIT.get(e["aksi"], (e["aksi"], "info", "netral"))
    bg, fg = _GAYA_AUDIT[gaya]
    rinci = []
    if e.get("aktor_id"):
        rinci.append(f"oleh pengguna #{e['aktor_id']}")
    sama_dengan_aktor = e.get("entitas") == "user" and str(e.get("entitas_id")) == str(e.get("aktor_id"))
    if e.get("entitas") and not sama_dengan_aktor:
        rinci.append(f"{e['entitas']} #{e['entitas_id']}" if e.get("entitas_id") else e["entitas"])
    chip = ""
    if isinstance(e.get("detail"), str) and e["detail"]:
        try:
            chip = "".join(f'<span class="chip">{k}={v}</span>' for k, v in _json.loads(e["detail"]).items())
        except ValueError:
            chip = ""
    h = e.get("hash") or ""
    return (f'<div class="aud"><span class="ik" style="background:{bg};color:{fg}">{ikon(ik, 16)}</span>'
            f'<div class="isi"><b>{label}</b><div class="rinci">{" · ".join(rinci) or "sistem"}</div>{chip}</div>'
            f'<div class="wkt">{waktu_wib(e["waktu"])}<div class="hash">#{e["id"]}'
            f'{" · " + h[:10] + "…" if h else ""}</div></div></div>')


# ---------------------------------------------------------------------------
# Notifikasi & akun — [UAS-BARU]
# ---------------------------------------------------------------------------
_IKON_NOTIF = {"ok": "badge-check", "bahaya": "triangle-alert", "peringatan": "clock", "info": "info"}
_WARNA_NOTIF = {"ok": "ok", "bahaya": "bahaya", "peringatan": "peringatan", "info": "info"}
TUJUAN_HALAMAN = {"riwayat": "halaman/pengajuan_saya.py", "antrean": "halaman/antrean.py",
                  "konfigurasi": "halaman/konfigurasi.py", "keamanan": "halaman/keamanan.py"}


def item_notif(n: dict, baru: bool) -> str:
    bg, fg = _GAYA_AUDIT[_WARNA_NOTIF.get(n["tingkat"], "netral")]
    titik = '<span class="titik-baru" title="belum dibaca"></span>' if baru else ""
    return (f'<div class="notif{" baru" if baru else ""}"><span class="ik" style="background:{bg};color:{fg}">'
            f'{ikon(_IKON_NOTIF.get(n["tingkat"], "bell"), 18)}</span><div class="isi"><b>{titik}{n["judul"]}</b>'
            f'<p>{n["isi"]}</p></div><div class="wkt">{waktu_wib(n["waktu"])}</div></div>')


def notif_belum_dibaca() -> list[dict]:
    """Notifikasi yang belum ditandai dibaca di sesi ini (dipakai untuk angka di menu)."""
    import api_client as _api
    try:
        semua = _api.get("/akun/notifikasi")
    except _api.ApiError:
        return []
    st.session_state["notif_cache"] = semua
    dibaca = st.session_state.setdefault("notif_dibaca", set())
    return [n for n in semua if n["id"] not in dibaca]
