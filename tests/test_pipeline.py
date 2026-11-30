"""Uji pipeline keputusan dan metrik — memastikan angka laporan dapat diproduksi ulang."""
import pytest

from ekyc import config, metrics
from ekyc.data.generator import buat_dataset
from ekyc.pipeline import (SETUJU, TINJAU, TOLAK, Ambang, hitung_sinyal, kemiripan_nama,
                           putuskan, terapkan_aturan)


@pytest.fixture(scope="module")
def hasil():
    """Pipeline langsung dari generator (tanpa database) dengan ambang praktikum."""
    ds = buat_dataset()
    penduduk = {r.nik: {"nama": r.nama, "emb_ktp": ds.embedding_penduduk[i]}
                for i, r in enumerate(ds.penduduk.itertuples())}
    a = ds.pengajuan.rename(columns={"nik_isian": "nik"}).copy()
    a["emb_selfie"] = list(ds.embedding_selfie)
    return terapkan_aturan(hitung_sinyal(a, penduduk), Ambang())


# --- kemiripan nama (Modul 2) ---------------------------------------------
def test_kemiripan_nama():
    assert kemiripan_nama("Siti Rahmawati", "siti  rahmawati") == 1.0
    assert 0.9 < kemiripan_nama("Siti Rahmawati", "Siti Rahmawti") < 1.0
    assert kemiripan_nama("Siti Rahmawati", "") == 0.0


# --- aturan keputusan (Modul 5) --------------------------------------------
BASIS = {"nik_struktur_ok": True, "nik_ada": True, "skor_liveness": 0.9, "indikasi_replay": 0,
         "skor_wajah": 0.93, "kemiripan_nama": 1.0, "akun_per_perangkat": 1}


@pytest.mark.parametrize("ubah,harapan", [
    ({}, SETUJU),
    ({"nik_ada": False}, TOLAK),
    ({"indikasi_replay": 1}, TOLAK),
    ({"skor_wajah": 0.60}, TOLAK),
    ({"skor_wajah": 0.80}, TINJAU),
    ({"kemiripan_nama": 0.70}, TINJAU),
    ({"akun_per_perangkat": 11}, TINJAU),
])
def test_aturan_keputusan(ubah, harapan):
    # Baris tanpa kolom label/pola: keputusan tidak boleh bergantung pada label
    keputusan, alasan = putuskan({**BASIS, **ubah}, Ambang())
    assert keputusan == harapan and alasan


# --- reproduksi angka utama --------------------------------------------------
def test_angka_baseline_dapat_direproduksi(hasil):
    m = metrics.metrik_bisnis(hasil)
    assert m["penipu_lolos"] == 9
    assert m["sah_setuju"] == 926
    assert m["sah_tolak"] == 13
    assert m["beban_tinjauan"] == 116
    assert m["total_biaya"] == 459_980_000


def test_pola_mudah_selalu_ditangkap(hasil):
    t = metrics.per_pola(hasil)
    assert t.loc["nik_karangan", TOLAK] == 50          # semua NIK karangan ditolak
    assert t.loc["perangkat_bersama", SETUJU] == 0     # sindikat tidak lolos otomatis


def test_far_frr_bergerak_berlawanan(hasil):
    tabel = metrics.tabel_far_frr(hasil)
    assert tabel["FAR"].is_monotonic_decreasing
    assert tabel["FRR"].is_monotonic_increasing


def test_biaya_dihitung_dari_jumlah_kasus():
    b = metrics.biaya({"penipu_lolos": 2, "sah_tolak": 3, "beban_tinjauan": 10})
    assert b["total_biaya"] == (2 * config.BIAYA_PENIPU_LOLOS + 3 * config.BIAYA_SAH_DITOLAK
                                + 10 * config.BIAYA_TINJAUAN)
