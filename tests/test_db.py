"""Uji pengisian database."""
from pathlib import Path

import pytest

from ekyc.data.generator import buat_dataset
from ekyc.db.seed import isi_database
from ekyc.db.session import buat_engine


@pytest.fixture(scope="module")
def db_file(tmp_path_factory) -> Path:
    db = tmp_path_factory.mktemp("db") / "uji.db"
    isi_database(buat_engine(f"sqlite:///{db.as_posix()}"))
    return db


def test_jumlah_baris_dan_tidak_dobel(db_file):
    r = isi_database(buat_engine(f"sqlite:///{db_file.as_posix()}"))  # dipanggil ulang
    assert r["pengajuan"] == 1200
    assert r["sah"] == 1000 and r["penipuan"] == 200
    assert r["test"] == 360 and r["train"] == 840


def test_nik_tidak_ada_sebagai_teks_biasa_di_file_database(db_file):
    isi_file = db_file.read_bytes()
    nik_asli = buat_dataset().pengajuan["nik_isian"].astype(str).head(200)
    bocor = [n for n in nik_asli if len(n) == 16 and n.encode() in isi_file]
    assert bocor == [], f"NIK tersimpan tanpa enkripsi: {bocor[:3]}"
