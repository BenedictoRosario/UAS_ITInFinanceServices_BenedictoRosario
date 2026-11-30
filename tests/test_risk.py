"""Uji mesin skor risiko (Bagian 8) dan migrasi database lama."""
import json

import numpy as np
import pytest
from sqlalchemy import text

from ekyc import risk
from ekyc.data.generator import buat_dataset
from ekyc.db.seed import bagi_train_test, isi_database, siapkan
from ekyc.db.session import buat_engine, pabrik_sesi
from ekyc.pipeline import Ambang, hitung_sinyal


@pytest.fixture(scope="module")
def sinyal():
    ds = buat_dataset()
    pend = {r.nik: {"nama": r.nama, "emb_ktp": ds.embedding_penduduk[i],
                    "tahun_terbit": r.tahun_terbit_ktp}
            for i, r in enumerate(ds.penduduk.itertuples())}
    a = ds.pengajuan.rename(columns={"nik_isian": "nik"}).copy()
    a["emb_selfie"] = list(ds.embedding_selfie)
    a["split"] = bagi_train_test(ds.pengajuan).values
    return hitung_sinyal(a, pend)


@pytest.fixture(scope="module")
def model(sinyal):
    return risk.bangun_model(sinyal)


def test_model_deterministik_dan_bisa_disimpan(sinyal, model):
    ulang = risk.bangun_model(sinyal)
    assert ulang.ke_json() == model.ke_json()
    dimuat = risk.ModelRisiko.dari_json(model.ke_json())
    assert np.allclose(dimuat.skor(sinyal, Ambang()), model.skor(sinyal, Ambang()))


def test_model_tidak_memakai_label_saat_memutuskan(sinyal, model):
    tanpa_label = sinyal.drop(columns=["label", "pola"])
    keputusan = model.putuskan(tanpa_label, Ambang())["keputusan"]
    assert keputusan.isin(["SETUJU", "TINJAU", "TOLAK"]).all()


def test_model_tidak_menolak_otomatis_di_luar_aturan_keras(sinyal, model):
    df = model.putuskan(sinyal, Ambang())
    lolos_keras = ~risk.aturan_keras(sinyal, Ambang())
    assert not (df.loc[lolos_keras, "keputusan"] == "TOLAK").any()


def test_sesudah_lebih_baik_dari_praktikum_di_data_uji(sinyal, model):
    r = risk.bandingkan(sinyal, model)
    a, b, c = r["kebijakan"]
    assert c["penipu_lolos"] < a["penipu_lolos"]
    assert c["total_biaya"] < a["total_biaya"]
    # beban tetap sekitar kapasitas tim (toleransi 15% karena data uji kecil)
    assert c["beban_tinjauan"] <= r["kapasitas_uji"] * 1.15


def test_antrean_berbasis_risiko_menemukan_penipu_lebih_awal(sinyal, model):
    p = risk.bandingkan(sinyal, model)["prioritas"]
    assert p["urut_skor_risiko"] >= 2 * p["urut_waktu_masuk"]


def test_migrasi_database_tanpa_kolom_tahun_terbit(tmp_path):
    """Database dari Bagian 2-7 belum punya penduduk.tahun_terbit_ktp."""
    db = tmp_path / "lama.db"
    eng = buat_engine(f"sqlite:///{db.as_posix()}")
    isi_database(eng)
    with eng.begin() as c:                                 # tiru skema versi lama
        c.execute(text("ALTER TABLE penduduk DROP COLUMN tahun_terbit_ktp"))
    hasil = siapkan(eng)
    assert hasil["pengajuan"] == 1200
    with eng.connect() as c:
        terisi = c.execute(text("SELECT COUNT(*) FROM penduduk WHERE tahun_terbit_ktp IS NOT NULL")).scalar()
        mode = c.execute(text("SELECT mode, status, bobot_model FROM konfigurasi WHERE mode='skor_risiko'")).one()
    assert terisi == 1500
    assert mode[1] == "usulan" and json.loads(mode[2])["koef"]


def test_model_di_database_sama_dengan_model_dari_generator(tmp_path, model):
    """Pengajuan demo lewat aplikasi tidak boleh mengubah model maupun angka laporan."""
    from ekyc.layanan import model_risiko, proses_pengajuan_baru
    eng = buat_engine(f"sqlite:///{(tmp_path / 'demo.db').as_posix()}")
    siapkan(eng)
    with pabrik_sesi(eng)() as s:
        tersimpan = model_risiko(s)
        nik = buat_dataset().penduduk["nik"].iloc[-1]
        for i in range(3):    # demo: perangkat sindikat menambah akun pada perangkat S003
            proses_pengajuan_baru(s, 4, nik, "Demo", "1990-01-01", "perangkat_sindikat")
    assert np.allclose(tersimpan.koef, model.koef) and tersimpan.ambang_tinjau == model.ambang_tinjau
    siapkan(eng)              # menjalankan ulang seed tidak melatih ulang / menggeser angka
    with pabrik_sesi(eng)() as s:
        assert np.allclose(model_risiko(s).koef, model.koef)
