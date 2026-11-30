"""Uji konfigurasi — [UAS-BARU]."""
from cryptography.fernet import Fernet

from ekyc import config


def test_seed_sama_dengan_praktikum():
    assert config.SEED == 42


def test_ambang_sama_dengan_praktikum():
    assert config.AMBANG_WAJAH == 0.85
    assert config.AMBANG_NAMA == 0.80
    assert config.AMBANG_LIVENESS == 0.65
    assert config.AMBANG_PERANGKAT == 5


def test_kunci_dibuat_otomatis_dan_valid(tmp_path):
    env = tmp_path / ".env"
    isi = config.pastikan_kunci(env)
    for nama in config.KUNCI_WAJIB:
        assert isi[nama], f"{nama} kosong"
    # FERNET_KEY harus bisa dipakai untuk enkripsi
    f = Fernet(isi["FERNET_KEY"].encode())
    assert f.decrypt(f.encrypt(b"3171000000000001")) == b"3171000000000001"


def test_kunci_lama_tidak_ditimpa(tmp_path):
    env = tmp_path / ".env"
    pertama = config.pastikan_kunci(env)
    kedua = config.pastikan_kunci(env)
    assert pertama == kedua
