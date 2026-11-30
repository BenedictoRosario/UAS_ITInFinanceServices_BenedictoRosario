"""Struktur NIK (Nomor Induk Kependudukan) — [PRAKTIKUM] Modul 1.

Susunan 16 digit:
    PP KK CC  DD MM YY  NNNN
    |  |  |   |  |  |   +-- nomor urut (0001-9999)
    |  |  |   +--+--+------ tanggal lahir; perempuan: tanggal + 40
    +--+--+---------------- kode provinsi, kabupaten/kota, kecamatan

Pemeriksaan struktur hanya membuktikan NIK *masuk akal*, bukan *terdaftar*.
NIK karangan yang tersusun rapi tetap lolos di sini; lapisan pencocokan ke
basis data kependudukan yang menutup celah itu.
"""
from __future__ import annotations

from datetime import date

# Kode provinsi yang berlaku (dua digit pertama NIK)
KODE_PROVINSI = {
    "11", "12", "13", "14", "15", "16", "17", "18", "19",
    "21", "31", "32", "33", "34", "35", "36",
    "51", "52", "53", "61", "62", "63", "64", "65",
    "71", "72", "73", "74", "75", "76", "81", "82",
    "91", "92", "93", "94", "95", "96",
}


def tanggal_dari_nik(nik: str) -> tuple[date, str] | None:
    """Mengembalikan (tanggal lahir, jenis kelamin) bila bagian tanggal valid."""
    try:
        dd, mm, yy = int(nik[6:8]), int(nik[8:10]), int(nik[10:12])
    except ValueError:
        return None
    jk = "P" if dd > 40 else "L"
    if dd > 40:
        dd -= 40
    # Dua digit tahun: 00-29 dianggap 2000-an, sisanya 1900-an
    tahun = 2000 + yy if yy <= 29 else 1900 + yy
    try:
        return date(tahun, mm, dd), jk
    except ValueError:
        return None


def struktur_nik_valid(nik: str | None) -> bool:
    """True bila NIK berstruktur valid (bukan berarti terdaftar)."""
    if not isinstance(nik, str) or len(nik) != 16 or not nik.isdigit():
        return False
    if nik[:2] not in KODE_PROVINSI:
        return False
    if nik[2:4] == "00" or nik[4:6] == "00":
        return False
    if tanggal_dari_nik(nik) is None:
        return False
    return nik[12:] != "0000"


def buat_nik(kode_wilayah: str, lahir: date, jenis_kelamin: str, urut: int) -> str:
    """Menyusun NIK valid dari komponennya."""
    dd = lahir.day + (40 if jenis_kelamin == "P" else 0)
    return f"{kode_wilayah}{dd:02d}{lahir.month:02d}{lahir.year % 100:02d}{urut:04d}"
