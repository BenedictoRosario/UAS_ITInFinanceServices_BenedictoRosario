"""Uji end-to-end fitur utama: pengajuan nasabah, antrean analis, simulator, konfigurasi."""
import pytest

from conftest import masuk
from ekyc import config


@pytest.fixture(scope="module")
def nasabah(klien):
    return masuk(klien, "budi", "Nasabah123")


@pytest.fixture(scope="module")
def analis(klien):
    return masuk(klien, "rina", "Analis123")


@pytest.fixture(scope="module")
def admin(klien):
    return masuk(klien, "admin", "Admin1234")


def ajukan(klien, h, profil, identitas=None, persetujuan=True):
    idn = identitas or klien.get("/api/demo/identitas-contoh", headers=h).json()
    return klien.post("/api/pengajuan", headers=h, json={
        "nik": idn["nik"], "nama": idn["nama"], "tgl_lahir": idn["tgl_lahir"],
        "profil_wajah": profil, "persetujuan": persetujuan})


# --- nasabah ------------------------------------------------------------------
def test_pengajuan_wajib_persetujuan(klien, nasabah):
    assert ajukan(klien, nasabah, "asli_terang", persetujuan=False).status_code == 422


@pytest.mark.parametrize("profil,harapan", [
    ("asli_terang", "SETUJU"),
    ("foto_layar", "TOLAK"),
    ("wajah_lain", "TOLAK"),
    ("perangkat_sindikat", "TINJAU"),
])
def test_profil_uji_menghasilkan_keputusan_yang_diharapkan(klien, nasabah, profil, harapan):
    r = ajukan(klien, nasabah, profil)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == harapan
    assert body["nik_masked"].startswith("••••")
    assert "skor" not in body and "alasan" not in body      # nasabah tidak melihat skor


def test_nik_karangan_ditolak(klien, nasabah):
    palsu = {"nik": "9912345678901234", "nama": "Orang Fiktif", "tgl_lahir": "1990-01-01"}
    assert ajukan(klien, nasabah, "asli_terang", identitas=palsu).json()["status"] == "TOLAK"


def test_riwayat_pengajuan_saya(klien, nasabah):
    riwayat = klien.get("/api/pengajuan/saya", headers=nasabah).json()
    assert len(riwayat) >= 5


# --- analis -------------------------------------------------------------------
def test_antrean_terurut_risiko_dan_nik_termasking(klien, analis):
    kasus = klien.get("/api/tinjauan", headers=analis).json()
    assert len(kasus) > 50
    prioritas = [k["prioritas"] for k in kasus]
    assert prioritas == sorted(prioritas, reverse=True)
    assert all(k["nik_masked"].startswith("••••") for k in kasus)


def test_alur_tinjauan_sampai_status_nasabah_berubah(klien, nasabah, analis):
    baru = ajukan(klien, nasabah, "perangkat_sindikat").json()
    assert baru["status"] == "TINJAU"
    kasus = [k for k in klien.get("/api/tinjauan?urut=waktu", headers=analis).json()
             if k["pengajuan_id"] == baru["id"]][0]

    detail = klien.get(f"/api/tinjauan/{kasus['hasil_id']}", headers=analis).json()
    assert len(detail["lapisan"]) >= 6 and not detail["sudah_ditinjau"]

    kosong = klien.post(f"/api/tinjauan/{kasus['hasil_id']}", headers=analis,
                        json={"keputusan": "TOLAK", "catatan": ""})
    assert kosong.status_code == 422                       # catatan wajib

    ok = klien.post(f"/api/tinjauan/{kasus['hasil_id']}", headers=analis,
                    json={"keputusan": "TOLAK", "catatan": "Perangkat sindikat S003."})
    assert ok.status_code == 201
    dua_kali = klien.post(f"/api/tinjauan/{kasus['hasil_id']}", headers=analis,
                          json={"keputusan": "SETUJU", "catatan": "Coba ubah lagi."})
    assert dua_kali.status_code == 409

    status = {p["id"]: p for p in klien.get("/api/pengajuan/saya", headers=nasabah).json()}
    assert status[baru["id"]]["status"] == "TOLAK"
    assert status[baru["id"]]["diputuskan_oleh"] == "analis"


def test_nasabah_tidak_bisa_membuka_antrean(klien, nasabah):
    assert klien.get("/api/tinjauan", headers=nasabah).status_code == 403


# --- analitik -----------------------------------------------------------------
def test_metrik_dashboard(klien, analis):
    m = klien.get("/api/metrik", headers=analis).json()
    assert m["metrik"]["penipu_lolos"] == 9
    assert m["kapasitas_tinjauan"] == config.KAPASITAS_TINJAUAN


def test_simulasi_tidak_mengubah_konfigurasi(klien, analis):
    r = klien.post("/api/simulasi", headers=analis,
                   json={"wajah": 0.90, "nama": 0.80, "liveness": 0.65, "perangkat": 5}).json()
    assert r["usulan"]["penipu_lolos"] == 3
    assert r["usulan"]["melebihi_kapasitas"] is True       # 292 > 240
    assert klien.get("/api/metrik", headers=analis).json()["metrik"]["penipu_lolos"] == 9


def test_far_frr(klien, analis):
    r = klien.get("/api/far-frr", headers=analis).json()
    assert 0.80 < r["eer"]["ambang"] < 0.95


# --- konfigurasi maker-checker ---------------------------------------------
def test_maker_checker(klien, analis, admin):
    usul = klien.post("/api/konfigurasi", headers=analis, json={
        "nama_konfigurasi": "Ambang 0,87", "wajah": 0.87, "nama": 0.80,
        "liveness": 0.65, "perangkat": 5}).json()
    assert usul["status"] == "usulan"
    # analis tidak boleh mengesahkan
    assert klien.post(f"/api/konfigurasi/{usul['id']}/aktifkan", headers=analis).status_code == 403
    # admin tidak boleh mengesahkan usulannya sendiri
    milik_admin = klien.post("/api/konfigurasi", headers=admin, json={
        "nama_konfigurasi": "Usulan admin", "wajah": 0.86, "nama": 0.80,
        "liveness": 0.65, "perangkat": 5}).json()
    assert klien.post(f"/api/konfigurasi/{milik_admin['id']}/aktifkan",
                      headers=admin).status_code == 403
    # admin mengesahkan usulan analis
    aktif = klien.post(f"/api/konfigurasi/{usul['id']}/aktifkan", headers=admin).json()
    assert aktif["status"] == "aktif"
    m = klien.get("/api/metrik", headers=analis).json()
    assert m["konfigurasi"]["id"] == usul["id"] and m["metrik"] is not None


def test_ekspor_audit_csv(klien, analis):
    r = klien.get("/api/audit/ekspor", headers=analis)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "KEPUTUSAN_OTOMATIS" in r.text and "TINJAUAN" in r.text


def test_metrik_dari_evaluasi_versi_lama_tetap_terbaca(klien, analis):
    """Regresi: evaluasi tersimpan sebelum kolom kapasitas ada tidak boleh membuat dashboard error."""
    import json

    from sqlalchemy import select

    from ekyc.db.models import Evaluasi
    from ekyc.db.session import pabrik_sesi
    with pabrik_sesi()() as s:
        for e in s.scalars(select(Evaluasi)):
            m = json.loads(e.metrik)
            m.pop("kapasitas_tinjauan", None)
            m.pop("melebihi_kapasitas", None)
            e.metrik = json.dumps(m)
        s.commit()
    m = klien.get("/api/metrik", headers=analis).json()["metrik"]
    assert m["kapasitas_tinjauan"] == config.KAPASITAS_TINJAUAN
    assert "melebihi_kapasitas" in m


# --- Bagian 8: skor risiko ---------------------------------------------------
def test_perbandingan_sebelum_sesudah(klien, analis):
    r = klien.get("/api/perbandingan", headers=analis)
    assert r.status_code == 200, r.text
    d = r.json()
    a, b, c = d["kebijakan"]
    assert c["penipu_lolos"] < a["penipu_lolos"]
    assert d["ketahanan"]["ulang"] == 20
    assert d["prioritas"]["urut_skor_risiko"] > d["prioritas"]["urut_waktu_masuk"]


def test_admin_mengesahkan_model_lalu_pengajuan_baru_memakai_skor(klien, analis, admin, nasabah):
    model = klien.get("/api/perbandingan", headers=analis).json()["konfigurasi_model"]
    dampak = klien.get(f"/api/konfigurasi/{model['id']}/dampak", headers=admin).json()
    assert dampak["penipu_lolos"] >= 0
    r = klien.post(f"/api/konfigurasi/{model['id']}/aktifkan", headers=admin)
    assert r.status_code == 200 and r.json()["mode"] == "skor_risiko"

    # Akun nasabah baru: Budi sudah mengajukan banyak identitas dari satu perangkat
    # di test sebelumnya, dan itu memang pola sindikat yang benar ditahan sistem.
    klien.post("/api/auth/register", json={"username": "nasabah.baru", "password": "Rahasia123",
                                           "ulangi_password": "Rahasia123"})
    baru = ajukan(klien, masuk(klien, "nasabah.baru", "Rahasia123"), "asli_terang").json()
    assert baru["status"] == "SETUJU"
    kasus = klien.get("/api/tinjauan", headers=analis).json()
    assert all(k["prioritas"] is not None for k in kasus)
    assert any("skor risiko" in k["alasan"] for k in kasus)
    detail = klien.get(f"/api/tinjauan/{kasus[0]['hasil_id']}", headers=analis).json()
    nama_lapisan = [x["lapisan"] for x in detail["lapisan"]]
    assert "Skor risiko gabungan" in nama_lapisan
    wajah = next(x for x in detail["lapisan"] if x["lapisan"] == "Skor wajah")
    assert "foto KTP" in wajah["ambang"]


def test_linimasa_nasabah_mengikuti_tinjauan_dan_tanpa_skor(klien, nasabah, analis):
    """[UAS-BARU] Linimasa berubah setelah analis memutuskan; tidak pernah memuat skor
    maupun catatan internal analis."""
    p = ajukan(klien, nasabah, "perangkat_sindikat").json()
    assert p["status"] == "TINJAU"
    assert [t["keadaan"] for t in p["linimasa"]] == ["selesai", "selesai", "aktif", "menunggu"]
    kasus = [k for k in klien.get("/api/tinjauan?urut=waktu", headers=analis).json()
             if k["pengajuan_id"] == p["id"]][0]
    klien.post(f"/api/tinjauan/{kasus['hasil_id']}", headers=analis,
               json={"keputusan": "SETUJU", "catatan": "Perangkat warnet, wajah cocok saat dicek."})
    baru = {x["id"]: x for x in klien.get("/api/pengajuan/saya", headers=nasabah).json()}[p["id"]]
    assert baru["status"] == "SETUJU" and baru["langkah_berikutnya"]
    assert all(t["keadaan"] == "selesai" for t in baru["linimasa"])
    teks = str(baru).lower()
    assert "skor" not in teks and "warnet" not in teks
