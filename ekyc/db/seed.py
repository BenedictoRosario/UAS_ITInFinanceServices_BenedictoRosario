"""Mengisi database dari dataset sintetis — [UAS-BARU].

Jalankan:
    python -m ekyc.db.seed          # isi bila database masih kosong
    python -m ekyc.db.seed --ulang  # hapus semua tabel lalu isi ulang

Langkah:
1. Membuat dataset (seed 42) bila folder data/ belum berisi CSV.
2. Membuat tabel.
3. Menyimpan penduduk dan pengajuan dengan NIK dan embedding terenkripsi.
4. Membagi pengajuan menjadi train/test (70/30, berstrata label, seed 42).
5. Membuat konfigurasi default (aturan praktikum) dan menjalankan pipeline.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from ekyc import config
from ekyc.data.generator import Dataset, buat_dataset, simpan
from ekyc.db.models import Base, Pengajuan, Penduduk
from ekyc.db.session import engine_utama, pabrik_sesi
from ekyc.security import enkripsi_teks, enkripsi_vektor, hash_nik


def muat_dataset() -> Dataset:
    """Membaca dataset dari data/, atau membuatnya bila belum ada."""
    d = config.DATA_DIR
    berkas = ["kependudukan.csv", "pengajuan_onboarding.csv",
              "embedding_penduduk.npy", "embedding_selfie.npy"]
    perlu_buat = not all((d / b).exists() for b in berkas)
    if not perlu_buat:
        # CSV versi lama belum memuat tahun terbit KTP -> buat ulang (data lain identik)
        perlu_buat = "tahun_terbit_ktp" not in pd.read_csv(d / "kependudukan.csv", nrows=1).columns
    if perlu_buat:
        ds = buat_dataset()
        simpan(ds, d)
        return ds
    return Dataset(
        penduduk=pd.read_csv(d / "kependudukan.csv", dtype=str),
        pengajuan=pd.read_csv(d / "pengajuan_onboarding.csv",
                              dtype={"nik_isian": str, "id_perangkat": str}),
        embedding_penduduk=np.load(d / "embedding_penduduk.npy"),
        embedding_selfie=np.load(d / "embedding_selfie.npy"),
    )


def bagi_train_test(pengajuan: pd.DataFrame) -> pd.Series:
    """Label split train/test yang deterministik dan berstrata label."""
    _, uji = train_test_split(pengajuan["id"], test_size=config.TEST_SIZE,
                              stratify=pengajuan["label"], random_state=config.SEED)
    return pengajuan["id"].isin(set(uji)).map({True: "test", False: "train"})


def migrasi(engine: Engine) -> None:
    """[UAS-BARU] Menambah kolom baru pada database versi lama tanpa menghapus data.

    Bagian 8 menambah penduduk.tahun_terbit_ktp. Nilainya diisi dari dataset yang
    dibuat ulang dengan seed yang sama (data lain identik).
    """
    from sqlalchemy import inspect, text, update

    insp = inspect(engine)
    if "penduduk" not in insp.get_table_names():
        return
    kolom = {c["name"] for c in insp.get_columns("penduduk")}
    if "tahun_terbit_ktp" in kolom:
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE penduduk ADD COLUMN tahun_terbit_ktp INTEGER"))
    ds = muat_dataset()
    with pabrik_sesi(engine)() as s:
        for p in ds.penduduk.itertuples():
            s.execute(update(Penduduk).where(Penduduk.nik_hash == hash_nik(p.nik))
                      .values(tahun_terbit_ktp=int(p.tahun_terbit_ktp)))
        s.commit()


def isi_database(engine: Engine | None = None, ulang: bool = False) -> dict[str, int]:
    engine = engine or engine_utama()
    if ulang:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    migrasi(engine)
    Sesi = pabrik_sesi(engine)

    with Sesi() as s:
        if s.scalar(select(func.count()).select_from(Pengajuan)):
            return ringkasan(engine)                       # sudah terisi, jangan dobel

        ds = muat_dataset()
        for i, p in ds.penduduk.iterrows():
            s.add(Penduduk(
                nik_hash=hash_nik(p["nik"]), nik_enc=enkripsi_teks(p["nik"]),
                nama=p["nama"], tgl_lahir=p["tgl_lahir"],
                jenis_kelamin=p["jenis_kelamin"], wilayah=p["wilayah"],
                emb_ktp_enc=enkripsi_vektor(ds.embedding_penduduk[i]),
                tahun_terbit_ktp=int(p["tahun_terbit_ktp"]),
            ))

        split = bagi_train_test(ds.pengajuan)
        for i, a in ds.pengajuan.iterrows():
            nik = str(a["nik_isian"])
            s.add(Pengajuan(
                id=a["id"], nik_hash=hash_nik(nik), nik_enc=enkripsi_teks(nik),
                nik_4akhir=nik[-4:], nama_isian=a["nama_isian"],
                tgl_lahir_isian=a["tgl_lahir_isian"], id_perangkat=a["id_perangkat"],
                skor_liveness=float(a["skor_liveness"]),
                indikasi_replay=int(a["indikasi_replay"]),
                emb_selfie_enc=enkripsi_vektor(ds.embedding_selfie[i]),
                sumber="dataset", label=a["label"], pola=a["pola"], split=split.iloc[i],
            ))
        s.commit()
    return ringkasan(engine)


def ringkasan(engine: Engine | None = None) -> dict[str, int]:
    with pabrik_sesi(engine)() as s:
        hitung = lambda q: s.scalar(select(func.count()).select_from(Pengajuan).where(q))  # noqa: E731
        return {
            "penduduk": s.scalar(select(func.count()).select_from(Penduduk)),
            "pengajuan": s.scalar(select(func.count()).select_from(Pengajuan)),
            "sah": hitung(Pengajuan.label == "sah"),
            "penipuan": hitung(Pengajuan.label == "penipuan"),
            "train": hitung(Pengajuan.split == "train"),
            "test": hitung(Pengajuan.split == "test"),
        }


# [UAS-BARU] Akun demo untuk penilai. Password hanya untuk lingkungan demo lokal.
AKUN_DEMO = [
    # (username, password, role, nama lengkap)
    ("rina", "Analis123", "analis", "Rina Pratiwi"),
    ("andi", "Analis456", "analis", "Andi Saputra"),
    ("admin", "Admin1234", "admin", "Kepala Kepatuhan"),
    ("budi", "Nasabah123", "nasabah", "Budi Santoso"),
]


def buat_akun_demo(engine: Engine | None = None) -> int:
    """Membuat akun demo yang belum ada. Mengembalikan jumlah akun baru."""
    from ekyc.db.models import User
    from ekyc.security import hash_password

    baru = 0
    with pabrik_sesi(engine)() as s:
        for username, pw, role, nama in AKUN_DEMO:
            if s.scalar(select(User).where(User.username == username)):
                continue
            s.add(User(username=username, password_hash=hash_password(pw), role=role,
                       nama_lengkap=nama))
            baru += 1
        s.commit()
    return baru


def siapkan(engine: Engine | None = None, ulang: bool = False) -> dict[str, int]:
    """Data + konfigurasi default + hasil keputusan awal. Aman dipanggil berulang."""
    from ekyc.db.models import HasilVerifikasi, User
    from ekyc.layanan import (isi_skor_risiko, pastikan_konfigurasi_default,
                              pastikan_model_risiko, segarkan_evaluasi, terapkan_konfigurasi)

    hasil = isi_database(engine, ulang=ulang)
    buat_akun_demo(engine)
    with pabrik_sesi(engine)() as s:
        k = pastikan_konfigurasi_default(s)
        pastikan_model_risiko(s)                 # [UAS-BARU] Bagian 8: model skor risiko
        sudah = s.scalar(select(func.count()).select_from(HasilVerifikasi)
                         .where(HasilVerifikasi.konfigurasi_id == k.id))
        if not sudah:
            terapkan_konfigurasi(s, k)
        isi_skor_risiko(s)                       # prioritas antrean untuk hasil lama
        segarkan_evaluasi(s)                     # evaluasi dari data dataset saja
        hasil["hasil_keputusan"] = s.scalar(select(func.count()).select_from(HasilVerifikasi))
        hasil["akun"] = s.scalar(select(func.count()).select_from(User))
    return hasil


if __name__ == "__main__":
    hasil = siapkan(ulang="--ulang" in sys.argv)
    print("Database siap:")
    for k, v in hasil.items():
        print(f"  {k:16s}: {v}")
