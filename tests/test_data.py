"""Uji generator data dan struktur NIK."""
import numpy as np
import pytest

from ekyc.data.generator import POLA, buat_dataset
from ekyc.nik import struktur_nik_valid


@pytest.fixture(scope="module")
def ds():
    return buat_dataset()


def test_komposisi_sama_dengan_praktikum(ds):
    assert len(ds.pengajuan) == 1200
    assert ds.pengajuan["pola"].value_counts().to_dict() == POLA
    assert ds.embedding_selfie.shape == (1200, 32)


def test_generator_deterministik(ds):
    ulang = buat_dataset()
    assert ulang.pengajuan.equals(ds.pengajuan)
    assert np.array_equal(ulang.embedding_selfie, ds.embedding_selfie)


def test_semua_nik_penduduk_berstruktur_valid(ds):
    assert ds.penduduk["nik"].map(struktur_nik_valid).all()
    assert ds.penduduk["nik"].is_unique


def test_nik_karangan_tidak_terdaftar(ds):
    karangan = ds.pengajuan[ds.pengajuan["pola"] == "nik_karangan"]["nik_isian"]
    assert not karangan.isin(set(ds.penduduk["nik"])).any()
    # separuh berstruktur salah, separuh berstruktur valid
    assert karangan.map(struktur_nik_valid).sum() == 25


@pytest.mark.parametrize("nik,valid", [
    ("3171012304900001", True),
    ("3171016304900001", True),    # perempuan: tanggal + 40
    ("9971012304900001", False),   # kode provinsi tidak ada
    ("3171019913900001", False),   # tanggal mustahil
    ("317101230490000", False),    # 15 digit
    ("3171012304900000", False),   # nomor urut 0000
])
def test_struktur_nik(nik, valid):
    assert struktur_nik_valid(nik) is valid
