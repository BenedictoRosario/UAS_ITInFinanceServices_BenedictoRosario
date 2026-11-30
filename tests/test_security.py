"""Uji kontrol perlindungan data (Bagian 4: keamanan dan privasi)."""
import numpy as np

from ekyc.security import (dekripsi_teks, dekripsi_vektor, enkripsi_teks, enkripsi_vektor,
                           hash_nik, mask_nik)

NIK = "3171012304900001"


def test_enkripsi_nik_tidak_bisa_dibaca_dan_bisa_dibuka():
    token = enkripsi_teks(NIK)
    assert NIK.encode() not in token
    assert dekripsi_teks(token) == NIK


def test_enkripsi_embedding_wajah():
    v = np.random.default_rng(0).normal(size=32).astype(np.float32)
    assert np.array_equal(dekripsi_vektor(enkripsi_vektor(v)), v)


def test_indeks_buta_konsisten_dan_tidak_memuat_nik():
    assert hash_nik(NIK) == hash_nik(NIK)
    assert hash_nik(NIK) != hash_nik("3171012304900002")
    assert NIK not in hash_nik(NIK)


def test_masking_hanya_4_digit_terakhir():
    assert mask_nik(NIK) == "•••• •••• •••• 0001"
