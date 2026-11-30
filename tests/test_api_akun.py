"""Test akun: profil, ganti password, aktivitas, notifikasi, unduh data — [UAS-BARU]."""
from conftest import masuk


def _daftar(klien, username, password="Rahasia123"):
    r = klien.post("/api/auth/register", json={"username": username, "password": password,
                                                "ulangi_password": password, "nama_lengkap": "Uji Akun"})
    assert r.status_code == 201, r.text
    return masuk(klien, username, password)


def test_ganti_password_wajib_password_lama_dan_tercatat(klien):
    h = _daftar(klien, "uji.ganti")
    salah = klien.post("/api/akun/ganti-password", headers=h, json={
        "password_lama": "Keliru999", "password_baru": "BaruSekali7", "ulangi_password": "BaruSekali7"})
    assert salah.status_code == 400
    lemah = klien.post("/api/akun/ganti-password", headers=h, json={
        "password_lama": "Rahasia123", "password_baru": "pendek", "ulangi_password": "pendek"})
    assert lemah.status_code == 422
    ok = klien.post("/api/akun/ganti-password", headers=h, json={
        "password_lama": "Rahasia123", "password_baru": "BaruSekali7", "ulangi_password": "BaruSekali7"})
    assert ok.status_code == 200
    assert klien.post("/api/auth/login", json={"username": "uji.ganti", "password": "Rahasia123"}).status_code == 401
    h2 = masuk(klien, "uji.ganti", "BaruSekali7")
    aksi = [e["aksi"] for e in klien.get("/api/akun/aktivitas", headers=h2).json()["entri"]]
    assert {"PASSWORD_DIGANTI", "PASSWORD_GAGAL_DIGANTI", "LOGIN_GAGAL", "LOGIN"} <= set(aksi)
    # notifikasi keamanan muncul untuk pemilik akun
    judul = [n["judul"] for n in klien.get("/api/akun/notifikasi", headers=h2).json()]
    assert "Password diubah" in judul and "Percobaan masuk gagal" in judul


def test_profil_dan_data_saya_tanpa_nik_utuh(klien):
    h = _daftar(klien, "uji.profil")
    assert klien.patch("/api/akun/profil", headers=h, json={"nama_lengkap": "Siti Uji"}).status_code == 200
    p = klien.get("/api/akun/profil", headers=h).json()
    assert p["nama_lengkap"] == "Siti Uji" and p["statistik"]["pengajuan"] == 0
    contoh = klien.get("/api/demo/identitas-contoh", headers=h).json()
    klien.post("/api/pengajuan", headers=h, json={**contoh, "profil_wajah": "asli_terang",
                                                  "persetujuan": True})
    data = klien.get("/api/akun/data-saya", headers=h).json()
    assert len(data["pengajuan"]) == 1
    assert contoh["nik"] not in str(data)                      # NIK utuh tidak pernah keluar
    assert data["pengajuan"][0]["nik"].endswith(contoh["nik"][-4:])
    notif = klien.get("/api/akun/notifikasi", headers=h).json()
    assert any(n["tujuan"] == "riwayat" for n in notif)


def test_notifikasi_analis_dan_admin_sesuai_peran(klien):
    analis = masuk(klien, "rina", "Analis123")
    admin = masuk(klien, "admin", "Admin1234")
    klien.post("/api/konfigurasi", headers=analis, json={"nama_konfigurasi": "Uji notifikasi",
                                                          "wajah": 0.9, "nama": 0.8, "liveness": 0.65,
                                                          "perangkat": 5})
    n_admin = klien.get("/api/akun/notifikasi", headers=admin).json()
    n_analis = klien.get("/api/akun/notifikasi", headers=analis).json()
    assert any(n["tujuan"] == "konfigurasi" and "pengesahan" in n["judul"] for n in n_admin)
    assert not any("pengesahan" in n["judul"] for n in n_analis)   # bukan tugas analis
    assert any(n["tujuan"] == "antrean" for n in n_analis)
