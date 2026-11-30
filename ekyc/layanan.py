"""Lapisan layanan: menghubungkan database dengan pipeline — [UAS-BARU].

- muat_sinyal          : membuka enkripsi, menghitung sinyal semua pengajuan (dengan cache)
- konfigurasi_aktif    : kebijakan keputusan yang sedang berlaku
- terapkan_konfigurasi : menjalankan pipeline untuk pengajuan yang belum dinilai + evaluasi
- simulasi             : metrik untuk ambang usulan TANPA menyimpan
- proses_pengajuan_baru: pengajuan nasabah lewat aplikasi, diputuskan seketika
- status_pengajuan     : status akhir untuk nasabah (memperhitungkan tinjauan analis)
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, aliased

from ekyc import audit, config, metrics, risk
from ekyc.db.models import (Evaluasi, HasilVerifikasi, Konfigurasi, Pengajuan, Penduduk,
                            Tinjauan)
from ekyc.demo import PERANGKAT_SINDIKAT, PROFIL, buat_selfie
from ekyc.nik import struktur_nik_valid
from ekyc.pipeline import (TAHUN_ACUAN, TINJAU, UMUR_FOTO_DEFAULT, Ambang, cosine,
                           hitung_sinyal, kemiripan_nama, terapkan_aturan)
from ekyc.security import (dekripsi_teks, dekripsi_vektor, enkripsi_teks, enkripsi_vektor,
                           hash_nik)

NAMA_KONFIG_DEFAULT = "Aturan praktikum (ambang wajah 0,85)"
NAMA_KONFIG_MODEL = "Skor risiko + umur foto KTP (ambang kapasitas tim)"


# ---------------------------------------------------------------------------
# Memuat data
# ---------------------------------------------------------------------------
def muat_penduduk(s: Session) -> dict[str, dict]:
    hasil = {}
    for p in s.scalars(select(Penduduk)):
        hasil[dekripsi_teks(p.nik_enc)] = {"nama": p.nama, "emb_ktp": dekripsi_vektor(p.emb_ktp_enc),
                                           "tahun_terbit": p.tahun_terbit_ktp}
    return hasil


def muat_pengajuan(s: Session) -> pd.DataFrame:
    baris = [{
        "id": a.id, "nik": dekripsi_teks(a.nik_enc), "nama_isian": a.nama_isian,
        "id_perangkat": a.id_perangkat, "skor_liveness": a.skor_liveness,
        "indikasi_replay": a.indikasi_replay, "emb_selfie": dekripsi_vektor(a.emb_selfie_enc),
        "sumber": a.sumber, "label": a.label, "pola": a.pola, "split": a.split,
    } for a in s.scalars(select(Pengajuan).order_by(Pengajuan.id))]
    return pd.DataFrame(baris)


_cache: dict = {"kunci": None, "sinyal": None, "dataset": None}


def muat_sinyal(s: Session, hanya_dataset: bool = False) -> pd.DataFrame:
    """Pengajuan beserta sinyalnya. Di-cache sampai ada pengajuan baru.

    hanya_dataset=True: sinyal dihitung dari 1.200 pengajuan dataset SAJA. Dipakai
    untuk evaluasi, simulasi, dan melatih model, agar pengajuan demo lewat aplikasi
    (mis. skenario perangkat sindikat) tidak mengubah angka laporan.

    NIK utuh hanya ada di memori proses, tidak pernah dikirim ke klien.
    """
    kunci = (str(s.get_bind().url), s.scalar(select(func.count()).select_from(Pengajuan)))
    if _cache["kunci"] != kunci:
        semua, penduduk = muat_pengajuan(s), muat_penduduk(s)
        _cache["sinyal"] = hitung_sinyal(semua, penduduk)
        _cache["dataset"] = hitung_sinyal(semua[semua["sumber"] == "dataset"], penduduk)
        _cache["kunci"] = kunci
    return _cache["dataset" if hanya_dataset else "sinyal"]


# ---------------------------------------------------------------------------
# Konfigurasi
# ---------------------------------------------------------------------------
def ambang_dari(k: Konfigurasi) -> Ambang:
    return Ambang(wajah=k.ambang_wajah, nama=k.ambang_nama,
                  liveness=k.ambang_liveness, perangkat=k.ambang_perangkat)


def konfigurasi_aktif(s: Session) -> Konfigurasi | None:
    return s.scalar(select(Konfigurasi).where(Konfigurasi.status == "aktif"))


def pastikan_konfigurasi_default(s: Session) -> Konfigurasi:
    """Membuat konfigurasi aturan praktikum sebagai kebijakan awal bila belum ada."""
    k = konfigurasi_aktif(s)
    if k:
        return k
    a = Ambang()
    k = Konfigurasi(nama=NAMA_KONFIG_DEFAULT, mode="aturan", ambang_wajah=a.wajah,
                    ambang_nama=a.nama, ambang_liveness=a.liveness,
                    ambang_perangkat=a.perangkat, status="aktif")
    s.add(k)
    s.commit()
    return k


# ---------------------------------------------------------------------------
# Evaluasi
# ---------------------------------------------------------------------------
def evaluasi(df: pd.DataFrame, split: str = "semua") -> dict:
    """Metrik pada data berlabel (dataset). split: semua | train | test."""
    d = df[df["label"].notna()]
    if split != "semua":
        d = d[d["split"] == split]
    m = metrics.metrik_bisnis(d)
    m["kapasitas_tinjauan"] = config.KAPASITAS_TINJAUAN
    m["melebihi_kapasitas"] = m["beban_tinjauan"] > config.KAPASITAS_TINJAUAN
    return m


def _hasil_dari_baris(r: dict, konfig_id: int) -> HasilVerifikasi:
    return HasilVerifikasi(
        pengajuan_id=r["id"], konfigurasi_id=konfig_id,
        nik_struktur_ok=bool(r["nik_struktur_ok"]), nik_ada=bool(r["nik_ada"]),
        kemiripan_nama=float(r["kemiripan_nama"]),
        skor_wajah=None if pd.isna(r["skor_wajah"]) else float(r["skor_wajah"]),
        liveness_lolos=bool(r["liveness_lolos"]),
        akun_per_perangkat=int(r["akun_per_perangkat"]),
        perangkat_mencurigakan=bool(r["perangkat_mencurigakan"]),
        skor_risiko=None if pd.isna(r.get("skor_risiko", np.nan)) else float(r["skor_risiko"]),
        keputusan=r["keputusan"], alasan=r["alasan"],
    )


# ---------------------------------------------------------------------------
# Model skor risiko — [UAS-BARU] Bagian 8
# ---------------------------------------------------------------------------
def konfigurasi_model(s: Session) -> Konfigurasi | None:
    """Konfigurasi skor risiko terbaru (aktif atau usulan) yang memuat bobot model."""
    return s.scalar(select(Konfigurasi).where(Konfigurasi.mode == "skor_risiko")
                    .order_by(Konfigurasi.id.desc()).limit(1))


def model_risiko(s: Session) -> risk.ModelRisiko | None:
    k = konfigurasi_model(s)
    return risk.ModelRisiko.dari_json(k.bobot_model) if k and k.bobot_model else None


def pastikan_model_risiko(s: Session) -> Konfigurasi:
    """Melatih model pada data train (seed 42) dan menyimpannya sebagai USULAN.

    Model tidak langsung aktif: admin mengesahkannya lewat maker-checker.
    """
    k = konfigurasi_model(s)
    if k:
        return k
    sinyal = muat_sinyal(s, hanya_dataset=True)
    m = risk.bangun_model(sinyal)
    a = Ambang()
    k = Konfigurasi(nama=NAMA_KONFIG_MODEL, mode="skor_risiko", ambang_wajah=a.wajah,
                    ambang_nama=a.nama, ambang_liveness=a.liveness, ambang_perangkat=a.perangkat,
                    ambang_setuju=m.ambang_tinjau, bobot_model=m.ke_json(), status="usulan")
    s.add(k)
    s.flush()
    simpan_evaluasi(s, k, keputusan_untuk(sinyal, k, m))
    audit.catat(s, "MODEL_DILATIH", entitas="konfigurasi", entitas_id=k.id,
                detail={"ambang_tinjau": m.ambang_tinjau, "data_latih": "train seed 42"},
                commit=False)
    s.commit()
    return k


def keputusan_untuk(sinyal: pd.DataFrame, k: Konfigurasi,
                    m: risk.ModelRisiko | None = None) -> pd.DataFrame:
    """Keputusan sesuai mode konfigurasi: aturan praktikum atau skor risiko."""
    a = ambang_dari(k)
    if k.mode == "skor_risiko":
        m = m or risk.ModelRisiko.dari_json(k.bobot_model)
        return m.putuskan(sinyal, a)
    df = terapkan_aturan(sinyal, a)
    if m is not None:                       # skor risiko tetap dihitung untuk prioritas antrean
        df["skor_risiko"] = np.round(m.skor(sinyal, a), 4)
    return df


def simpan_evaluasi(s: Session, k: Konfigurasi, df: pd.DataFrame) -> None:
    for e in s.scalars(select(Evaluasi).where(Evaluasi.konfigurasi_id == k.id)):
        s.delete(e)
    for split in ("semua", "test"):
        m = evaluasi(df, split)
        s.add(Evaluasi(konfigurasi_id=k.id, split=split, metrik=json.dumps(m),
                       total_biaya=m["total_biaya"]))


def segarkan_evaluasi(s: Session) -> None:
    """Menghitung ulang evaluasi konfigurasi aktif dan model dari data dataset saja.

    Memperbaiki evaluasi lama yang sempat terpengaruh pengajuan demo lewat aplikasi.
    """
    m = model_risiko(s)
    data = muat_sinyal(s, hanya_dataset=True)
    for k in {konfigurasi_aktif(s), konfigurasi_model(s)} - {None}:
        simpan_evaluasi(s, k, keputusan_untuk(data, k, m))
    s.commit()


def isi_skor_risiko(s: Session) -> int:
    """Mengisi skor risiko pada hasil lama yang belum punya (untuk prioritas antrean)."""
    m = model_risiko(s)
    if m is None:
        return 0
    kosong = list(s.scalars(select(HasilVerifikasi).where(HasilVerifikasi.skor_risiko.is_(None))))
    if not kosong:
        return 0
    sinyal = muat_sinyal(s).set_index("id")
    for h in kosong:
        k = s.get(Konfigurasi, h.konfigurasi_id)
        h.skor_risiko = float(np.round(m.skor(sinyal.loc[[h.pengajuan_id]].reset_index(),
                                              ambang_dari(k))[0], 4))
    s.commit()
    return len(kosong)


def terapkan_konfigurasi(s: Session, k: Konfigurasi) -> pd.DataFrame:
    """Menilai pengajuan yang belum punya hasil untuk konfigurasi k, lalu menyimpan evaluasi.

    Hasil lama tidak dihapus, karena bisa sudah terkait dengan tinjauan analis.
    """
    m = model_risiko(s)
    df = keputusan_untuk(muat_sinyal(s), k, m)
    sudah = set(s.scalars(select(HasilVerifikasi.pengajuan_id)
                          .where(HasilVerifikasi.konfigurasi_id == k.id)))
    for r in df.to_dict("records"):
        if r["id"] not in sudah:
            s.add(_hasil_dari_baris(r, k.id))

    simpan_evaluasi(s, k, keputusan_untuk(muat_sinyal(s, hanya_dataset=True), k, m))
    s.commit()
    return df


def metrik_tersimpan(s: Session, k: Konfigurasi, split: str = "semua") -> dict | None:
    e = s.scalar(select(Evaluasi).where(Evaluasi.konfigurasi_id == k.id, Evaluasi.split == split))
    if e is None:
        return None
    m = json.loads(e.metrik)
    # Evaluasi yang disimpan versi lama belum memuat kolom kapasitas
    m["kapasitas_tinjauan"] = config.KAPASITAS_TINJAUAN
    m["melebihi_kapasitas"] = m["beban_tinjauan"] > config.KAPASITAS_TINJAUAN
    return m


def simulasi(sinyal: pd.DataFrame, a: Ambang, split: str = "semua") -> dict:
    """Metrik untuk ambang usulan, tanpa menyimpan apa pun."""
    return evaluasi(terapkan_aturan(sinyal, a), split)


# ---------------------------------------------------------------------------
# Pengajuan nasabah lewat aplikasi
# ---------------------------------------------------------------------------
def _id_pengajuan_baru(s: Session) -> str:
    terakhir = s.scalar(select(func.max(Pengajuan.id)).where(Pengajuan.id.like("A%")))
    nomor = int(terakhir[1:]) + 1 if terakhir else 1
    return f"A{nomor:05d}"


def proses_pengajuan_baru(s: Session, user_id: int, nik: str, nama: str, tgl_lahir: str,
                          profil: str) -> tuple[Pengajuan, HasilVerifikasi]:
    """Menyimpan pengajuan, menjalankan pipeline dengan konfigurasi aktif, mencatat audit."""
    k = konfigurasi_aktif(s)
    a = ambang_dari(k)
    _, _, _, live, replay, sindikat = PROFIL[profil]

    penduduk = s.get(Penduduk, hash_nik(nik))          # dicari lewat indeks buta
    emb_ktp = dekripsi_vektor(penduduk.emb_ktp_enc) if penduduk else None
    selfie = buat_selfie(profil, nik, emb_ktp)
    perangkat = PERANGKAT_SINDIKAT if sindikat else f"U{user_id:04d}"

    p = Pengajuan(id=_id_pengajuan_baru(s), user_id=user_id, nik_hash=hash_nik(nik),
                  nik_enc=enkripsi_teks(nik), nik_4akhir=nik[-4:], nama_isian=nama,
                  tgl_lahir_isian=tgl_lahir, id_perangkat=perangkat, skor_liveness=live,
                  indikasi_replay=replay, emb_selfie_enc=enkripsi_vektor(selfie),
                  sumber="aplikasi")
    s.add(p)
    s.flush()

    akun = s.scalar(select(func.count(func.distinct(Pengajuan.nik_hash)))
                    .where(Pengajuan.id_perangkat == perangkat))      # NIK unik per perangkat
    sinyal = pd.DataFrame([{
        "id": p.id,
        "nik_struktur_ok": struktur_nik_valid(nik),
        "nik_ada": penduduk is not None,
        "kemiripan_nama": kemiripan_nama(penduduk.nama, nama) if penduduk else 0.0,
        "skor_wajah": cosine(emb_ktp, selfie) if penduduk else np.nan,
        "skor_liveness": live, "indikasi_replay": replay, "akun_per_perangkat": akun,
        "umur_foto": (float(TAHUN_ACUAN - penduduk.tahun_terbit_ktp)
                      if penduduk and penduduk.tahun_terbit_ktp else UMUR_FOTO_DEFAULT),
    }])
    r = keputusan_untuk(sinyal, k, model_risiko(s)).iloc[0].to_dict()
    keputusan = r["keputusan"]
    h = _hasil_dari_baris(r, k.id)
    s.add(h)
    s.flush()
    audit.catat(s, "PENGAJUAN_DIBUAT", aktor_id=user_id, entitas="pengajuan", entitas_id=p.id,
                detail={"profil_uji": profil}, commit=False)
    audit.catat(s, "KEPUTUSAN_OTOMATIS", entitas="hasil", entitas_id=h.id,
                detail={"pengajuan": p.id, "keputusan": keputusan, "konfigurasi": k.id},
                commit=False)
    s.commit()
    return p, h


PESAN_NASABAH = {
    "SETUJU": "Identitas Anda terverifikasi. Rekening siap dibuka.",
    "TINJAU": "Pengajuan Anda sedang ditinjau petugas. Biasanya selesai dalam 1 hari kerja.",
    "TOLAK": "Verifikasi belum berhasil. Pastikan data sesuai KTP, atau kunjungi kantor cabang.",
}


def status_pengajuan(s: Session, p: Pengajuan) -> tuple[str, str]:
    """(status, sumber) — tinjauan analis mengalahkan keputusan otomatis."""
    t = s.scalar(select(Tinjauan).join(HasilVerifikasi)
                 .where(HasilVerifikasi.pengajuan_id == p.id))
    if t:
        return t.keputusan_akhir, "analis"
    h = s.scalar(select(HasilVerifikasi).where(HasilVerifikasi.pengajuan_id == p.id)
                 .order_by(HasilVerifikasi.id).limit(1))
    return (h.keputusan if h else "TINJAU"), "otomatis"


# ---------------------------------------------------------------------------
# Antrean tinjauan
# ---------------------------------------------------------------------------
def prioritas(h: HasilVerifikasi, a: Ambang) -> float:
    """Skor prioritas 0-1: makin tinggi makin berisiko, ditinjau lebih dulu.

    Memakai skor risiko model bila ada (Bagian 3 rubrik); bila belum, heuristik
    sederhana dari jarak sinyal terhadap ambang.
    """
    if h.skor_risiko is not None:
        return float(h.skor_risiko)
    p = 0.0
    if h.skor_wajah is not None:
        p += max(0.0, a.wajah - h.skor_wajah) / a.margin_tolak_wajah * 0.5
    p += max(0.0, a.nama - h.kemiripan_nama) * 0.5
    if h.perangkat_mencurigakan:
        p += 0.4
    return round(min(p, 1.0), 3)


def query_antrean(k: Konfigurasi):
    """Hasil TINJAU pada konfigurasi aktif yang pengajuannya belum pernah ditinjau."""
    h2 = aliased(HasilVerifikasi)
    sudah = exists().where(Tinjauan.hasil_id == h2.id,
                           h2.pengajuan_id == HasilVerifikasi.pengajuan_id)
    return (select(HasilVerifikasi)
            .where(HasilVerifikasi.konfigurasi_id == k.id,
                   HasilVerifikasi.keputusan == TINJAU, ~sudah))
