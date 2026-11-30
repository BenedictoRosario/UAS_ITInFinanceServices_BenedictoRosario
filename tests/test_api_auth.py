"""Uji API: register, login, penguncian akun, RBAC, dan audit berantai hash.

Memakai database sementara agar database utama tidak tersentuh.
"""
from sqlalchemy import update

from conftest import masuk as token
from ekyc import config


def test_health(klien):
    assert klien.get("/api/health").json()["status"] == "ok"


def test_register_lalu_login(klien):
    r = klien.post("/api/auth/register", json={
        "username": "siti", "password": "Rahasia123", "ulangi_password": "Rahasia123"})
    assert r.status_code == 201 and r.json()["role"] == "nasabah"
    me = klien.get("/api/auth/me", headers=token(klien, "siti", "Rahasia123"))
    assert me.json()["username"] == "siti"


def test_register_menolak_password_lemah_dan_username_ganda(klien):
    lemah = klien.post("/api/auth/register", json={
        "username": "lemah", "password": "abc", "ulangi_password": "abc"})
    assert lemah.status_code == 422
    ganda = klien.post("/api/auth/register", json={
        "username": "rina", "password": "Rahasia123", "ulangi_password": "Rahasia123"})
    assert ganda.status_code == 409


def test_pesan_login_generik(klien):
    salah_pw = klien.post("/api/auth/login", json={"username": "rina", "password": "salah999"})
    tidak_ada = klien.post("/api/auth/login", json={"username": "hantu", "password": "salah999"})
    assert salah_pw.status_code == tidak_ada.status_code == 401
    assert salah_pw.json()["detail"] == tidak_ada.json()["detail"]


def test_akun_terkunci_setelah_5_kali_gagal(klien):
    for _ in range(config.LOGIN_MAKS_GAGAL - 1):
        assert klien.post("/api/auth/login",
                          json={"username": "andi", "password": "salah999"}).status_code == 401
    kelima = klien.post("/api/auth/login", json={"username": "andi", "password": "salah999"})
    assert kelima.status_code == 423
    # password benar pun ditolak selama terkunci
    benar = klien.post("/api/auth/login", json={"username": "andi", "password": "Analis456"})
    assert benar.status_code == 423


def test_rbac_nasabah_tidak_boleh_lihat_audit(klien):
    assert klien.get("/api/audit", headers=token(klien, "budi", "Nasabah123")).status_code == 403
    assert klien.get("/api/audit", headers=token(klien, "rina", "Analis123")).status_code == 200
    assert klien.get("/api/audit").status_code == 401          # tanpa token


def test_audit_utuh_lalu_terdeteksi_saat_diubah(klien):
    admin = token(klien, "admin", "Admin1234")
    awal = klien.get("/api/audit/verifikasi", headers=admin).json()
    assert awal["utuh"] and awal["jumlah_entri"] > 5

    # Simulasi penyusup mengubah satu entri lama langsung di database
    from ekyc.db.models import AuditLog
    from ekyc.db.session import pabrik_sesi
    with pabrik_sesi()() as s:
        s.execute(update(AuditLog).where(AuditLog.id == 2).values(aksi="DIUBAH"))
        s.commit()

    akhir = klien.get("/api/audit/verifikasi", headers=admin).json()
    assert akhir["utuh"] is False and akhir["rusak_mulai_id"] == 2


# ---- [UAS-BARU] lupa password -------------------------------------------------
def _minta_kode(klien, username):
    r = klien.post("/api/auth/lupa-password", json={"username": username})
    assert r.status_code == 202
    return r.json()


def test_lupa_password_lalu_masuk_dengan_password_baru(klien):
    kode = _minta_kode(klien, "budi")["kode_demo"]
    r = klien.post("/api/auth/reset-password", json={
        "username": "budi", "kode": kode, "password": "BaruSekali9", "ulangi_password": "BaruSekali9"})
    assert r.status_code == 200
    assert klien.post("/api/auth/login", json={"username": "budi", "password": "Nasabah123"}).status_code == 401
    assert klien.post("/api/auth/login", json={"username": "budi", "password": "BaruSekali9"}).status_code == 200
    # kode sekali pakai
    ulang = klien.post("/api/auth/reset-password", json={
        "username": "budi", "kode": kode, "password": "Lain12345", "ulangi_password": "Lain12345"})
    assert ulang.status_code == 400


def test_lupa_password_tidak_membocorkan_akun_dan_kode_hangus(klien):
    ada, tidak = _minta_kode(klien, "andi"), _minta_kode(klien, "hantu")
    assert ada["pesan"] == tidak["pesan"]
    benar = ada["kode_demo"]
    salah = f"{(int(benar) + 1) % 10**6:06d}"
    for _ in range(config.RESET_MAKS_PERCOBAAN):
        r = klien.post("/api/auth/reset-password", json={
            "username": "andi", "kode": salah, "password": "Baru12345", "ulangi_password": "Baru12345"})
        assert r.status_code == 400
    # setelah 5 kali salah, kode yang benar pun sudah hangus
    r = klien.post("/api/auth/reset-password", json={
        "username": "andi", "kode": benar, "password": "Baru12345", "ulangi_password": "Baru12345"})
    assert r.status_code == 400
