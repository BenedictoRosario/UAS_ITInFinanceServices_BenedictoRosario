"""Mesin skor risiko e-KYC — [UAS-BARU] pengembangan lanjutan (Bagian 3 rubrik).

Tiga perbaikan terhadap aturan praktikum:

1. Sinyal baru: UMUR FOTO KTP. Foto KTP lama wajar menghasilkan skor wajah lebih
   rendah. Aturan praktikum memakai satu ambang wajah untuk semua orang; model ini
   menilai skor wajah RELATIF terhadap yang wajar untuk umur fotonya.
2. Skor risiko gabungan (regresi logistik) dari semua sinyal lemah, dilatih HANYA
   pada data train (70%, seed 42). Label tidak pernah dipakai saat memutuskan.
3. Ambang berbasis kapasitas: ambang tinjau dipilih agar beban tinjauan pada data
   train tidak melebihi kapasitas tim (2 analis). Skor yang sama dipakai untuk
   mengurutkan antrean, sehingga kasus paling berisiko diperiksa lebih dulu.

Aturan keras praktikum tetap berlaku lebih dulu: NIK tidak valid atau tidak
terdaftar, dan gagal liveness, langsung ditolak. Model tidak pernah menolak
otomatis; skor tinggi hanya mengirim kasus ke analis (nasabah sah tidak dirugikan).

Bobot model disimpan sebagai JSON (bukan pickle) agar bisa diaudit dan aman dimuat.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from ekyc import config, metrics
from ekyc.pipeline import (SETUJU, TAHUN_ACUAN, TINJAU, UMUR_FOTO_DEFAULT, Ambang,
                           terapkan_aturan)

# Skor wajah yang WAJAR untuk umur foto tertentu: turun ±0,012 per tahun.
# Diturunkan dari nasabah sah pada data train (lihat docs/laporan).
WAJAH_FOTO_BARU = 0.95
PENURUNAN_PER_TAHUN = 0.012

# Kemiripan nama SENGAJA tidak dipakai model: pada data sintetis hanya nasabah sah yang
# salah ketik, sehingga model akan belajar "nama tidak cocok = aman" (keliru secara akal
# sehat). Nama tetap diperiksa oleh aturan pengaman praktikum (< ambang -> TINJAU).
NAMA_FITUR = ["skor_wajah", "selisih_wajah_wajar", "umur_foto",
              "skor_liveness", "log_akun_perangkat", "perangkat_ramai"]
PENJELASAN_FITUR = {
    "skor_wajah": "Skor wajah",
    "selisih_wajah_wajar": "Skor wajah dibanding yang wajar untuk umur foto KTP",
    "umur_foto": "Umur foto KTP",
    "skor_liveness": "Skor liveness",
    "log_akun_perangkat": "Jumlah akun per perangkat",
    "perangkat_ramai": "Perangkat dipakai ≥ 5 akun",
}


def wajah_wajar(umur_foto: np.ndarray | float) -> np.ndarray | float:
    return WAJAH_FOTO_BARU - PENURUNAN_PER_TAHUN * np.asarray(umur_foto)


def umur_foto(tahun_terbit: float | None) -> float:
    if tahun_terbit is None or pd.isna(tahun_terbit):
        return UMUR_FOTO_DEFAULT
    return float(TAHUN_ACUAN - tahun_terbit)


def matriks_fitur(d: pd.DataFrame) -> np.ndarray:
    w = d["skor_wajah"].fillna(0.0).to_numpy(float)
    u = d["umur_foto"].fillna(UMUR_FOTO_DEFAULT).to_numpy(float)
    akun = d["akun_per_perangkat"].to_numpy(float)
    return np.column_stack([
        w, w - wajah_wajar(u), u,
        d["skor_liveness"].to_numpy(float), np.log1p(akun), (akun >= 5).astype(float),
    ])


def gagal_identitas(d: pd.DataFrame, a: Ambang) -> pd.Series:
    """NIK tidak valid/terdaftar atau gagal liveness: tidak ada skor wajah yang bermakna."""
    return ((~d["nik_struktur_ok"].astype(bool)) | (~d["nik_ada"].astype(bool))
            | (d["indikasi_replay"] == 1) | (d["skor_liveness"] < a.liveness))


def aturan_keras(d: pd.DataFrame, a: Ambang) -> pd.Series:
    """[PRAKTIKUM] Bukti kuat yang langsung ditolak, sebelum model dipakai:
    NIK tidak valid/terdaftar, gagal liveness, atau wajah jelas berbeda."""
    return ((~d["nik_struktur_ok"].astype(bool)) | (~d["nik_ada"].astype(bool))
            | (d["indikasi_replay"] == 1) | (d["skor_liveness"] < a.liveness)
            | (d["skor_wajah"].fillna(0.0) < a.wajah - a.margin_tolak_wajah))


@dataclass
class ModelRisiko:
    rata: list[float]
    skala: list[float]
    koef: list[float]
    intersep: float
    ambang_tinjau: float = 0.5

    # ----------------------------------------------------------------- skor
    def peluang(self, d: pd.DataFrame) -> np.ndarray:
        z = (matriks_fitur(d) - np.array(self.rata)) / np.array(self.skala)
        return 1.0 / (1.0 + np.exp(-(z @ np.array(self.koef) + self.intersep)))

    def skor(self, d: pd.DataFrame, a: Ambang) -> np.ndarray:
        """Skor risiko 0-1. Kasus yang gagal aturan keras diberi skor 1."""
        return np.where(aturan_keras(d, a), 1.0, self.peluang(d))

    # ------------------------------------------------------------ keputusan
    def putuskan(self, d: pd.DataFrame, a: Ambang, ambang: float | None = None) -> pd.DataFrame:
        t = self.ambang_tinjau if ambang is None else ambang
        df = terapkan_aturan(d, a)                      # aturan keras + alasan praktikum
        keras = aturan_keras(d, a).to_numpy()
        p = self.skor(d, a)
        df["skor_risiko"] = np.round(p, 4)
        lolos_keras = ~keras
        nama_beda = (d["kemiripan_nama"] < a.nama).to_numpy()       # aturan pengaman praktikum
        tinjau = lolos_keras & ((p >= t) | nama_beda)
        df.loc[tinjau, "keputusan"] = TINJAU
        df.loc[lolos_keras & ~tinjau, "keputusan"] = SETUJU
        df.loc[lolos_keras, "alasan"] = [self.alasan(r, t, a) for r in df[lolos_keras].to_dict("records")]
        return df

    def alasan(self, r: dict, t: float, a: Ambang) -> str:
        p, u = r["skor_risiko"], r.get("umur_foto", UMUR_FOTO_DEFAULT)
        f = lambda x: f"{x:.3f}".replace(".", ",")  # noqa: E731
        rinci = []
        if r["kemiripan_nama"] < a.nama:
            rinci.append(f"nama {f(r['kemiripan_nama'])} < {f(a.nama)}")
        if p < t and not rinci:
            return f"skor risiko {f(p)} di bawah ambang {f(t)}"
        wajar = float(wajah_wajar(u))
        if r["skor_wajah"] < wajar:
            rinci.append(f"wajah {f(r['skor_wajah'])} di bawah wajar {f(wajar)} untuk foto KTP "
                         f"{int(round(u))} tahun")
        if r["akun_per_perangkat"] >= 5:
            rinci.append(f"perangkat dipakai {int(r['akun_per_perangkat'])} akun")
        kepala = f"skor risiko {f(p)} ≥ {f(t)}" if p >= t else f"skor risiko {f(p)}"
        return "perlu verifikasi manual: " + kepala + (": " + "; ".join(rinci) if rinci else "")

    # --------------------------------------------------------------- simpan
    def ke_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def dari_json(cls, teks: str) -> "ModelRisiko":
        return cls(**json.loads(teks))

    def pengaruh(self) -> list[dict]:
        """Koefisien terstandar dalam bahasa awam, diurutkan dari yang paling berpengaruh."""
        baris = [{"fitur": PENJELASAN_FITUR[n], "koefisien": round(k, 2),
                  "arah": "menaikkan risiko" if k > 0 else "menurunkan risiko"}
                 for n, k in zip(NAMA_FITUR, self.koef)]
        return sorted(baris, key=lambda x: -abs(x["koefisien"]))


# ---------------------------------------------------------------------------
# Pelatihan dan pemilihan ambang
# ---------------------------------------------------------------------------
def latih(train: pd.DataFrame, a: Ambang) -> ModelRisiko:
    """Melatih pada data train yang identitasnya valid dan lolos liveness.

    Wajah yang jelas berbeda TETAP ikut dilatih (walau saat memutuskan langsung
    ditolak aturan keras), agar model belajar seberapa kuat sinyal wajah.
    """
    d = train[~gagal_identitas(train, a)]
    x, y = matriks_fitur(d), (d["label"] == "penipuan").astype(int).to_numpy()
    sk = StandardScaler().fit(x)
    lr = LogisticRegression(max_iter=1000, class_weight="balanced").fit(sk.transform(x), y)
    return ModelRisiko(rata=sk.mean_.tolist(), skala=sk.scale_.tolist(),
                       koef=lr.coef_[0].tolist(), intersep=float(lr.intercept_[0]))


def kapasitas_untuk(n_pengajuan: int) -> float:
    """Kapasitas tinjauan untuk sejumlah pengajuan (1.200 pengajuan = 1 minggu)."""
    return config.KAPASITAS_TINJAUAN * n_pengajuan / 1200


def ambang_isi_kapasitas(model: ModelRisiko, train: pd.DataFrame, a: Ambang) -> float:
    """Ambang tinjau terendah yang beban tinjauannya masih <= kapasitas tim (di train)."""
    batas = kapasitas_untuk(len(train))
    p = model.skor(train, a)
    keras = aturan_keras(train, a).to_numpy()
    nama_beda = (train["kemiripan_nama"] < a.nama).to_numpy()
    for t in np.round(np.arange(0.02, 1.0, 0.01), 2):
        if ((~keras) & ((p >= t) | nama_beda)).sum() <= batas:
            return float(t)
    return 0.99


def ambang_wajah_isi_kapasitas(train: pd.DataFrame) -> float:
    """Pembanding yang adil: aturan praktikum dengan ambang wajah disetel ke kapasitas tim."""
    batas = kapasitas_untuk(len(train))
    terbaik = 0.80
    for t in np.round(np.arange(0.80, 0.96, 0.01), 2):
        if metrics.metrik_bisnis(terapkan_aturan(train, Ambang(wajah=t)))["beban_tinjauan"] <= batas:
            terbaik = float(t)
    return terbaik


def bangun_model(sinyal: pd.DataFrame, a: Ambang | None = None) -> ModelRisiko:
    a = a or Ambang()
    train = sinyal[(sinyal["split"] == "train") & sinyal["label"].notna()]
    m = latih(train, a)
    m.ambang_tinjau = ambang_isi_kapasitas(m, train, a)
    return m


# ---------------------------------------------------------------------------
# Evaluasi sebelum vs sesudah
# ---------------------------------------------------------------------------
def _penipu_di_atas(df: pd.DataFrame, urutan: pd.Series, k: int) -> int:
    antre = df[df["keputusan"] == TINJAU]
    return int((antre.loc[urutan.loc[antre.index].sort_values(ascending=False).index[:k],
                          "label"] == "penipuan").sum())


def bandingkan(sinyal: pd.DataFrame, model: ModelRisiko, a: Ambang | None = None) -> dict:
    """Tiga kebijakan pada data UJI yang sama (tidak pernah dilihat saat melatih)."""
    a = a or Ambang()
    data = sinyal[sinyal["label"].notna()]
    train, uji = data[data["split"] == "train"], data[data["split"] == "test"]
    t_wajah = ambang_wajah_isi_kapasitas(train)

    hasil_a = terapkan_aturan(uji, a)
    hasil_b = terapkan_aturan(uji, Ambang(wajah=t_wajah))
    hasil_c = model.putuskan(uji, a)
    kebijakan = [
        {"kode": "A", "nama": "Aturan praktikum (ambang wajah 0,85)", **metrics.metrik_bisnis(hasil_a)},
        {"kode": "B", "nama": f"Aturan praktikum, ambang wajah disetel ke kapasitas "
                              f"({t_wajah:.2f})".replace(".", ","), **metrics.metrik_bisnis(hasil_b)},
        {"kode": "C", "nama": "Skor risiko + umur foto KTP (ambang kapasitas)",
         **metrics.metrik_bisnis(hasil_c)},
    ]
    # Prioritas antrean: dari antrean kebijakan B, berapa penipu ada di 20 kasus teratas
    skor = pd.Series(model.skor(uji, a), index=uji.index)
    waktu = pd.Series(-np.arange(len(uji)), index=uji.sort_values("id").index)  # FIFO
    k = 20
    prioritas = {
        "k": k,
        "penipu_di_antrean": int((hasil_b[hasil_b["keputusan"] == TINJAU]["label"] == "penipuan").sum()),
        "urut_skor_risiko": _penipu_di_atas(hasil_b, skor, k),
        "urut_waktu_masuk": _penipu_di_atas(hasil_b, waktu, k),
    }
    return {"jumlah_uji": len(uji), "kapasitas_uji": kapasitas_untuk(len(uji)),
            "ambang_wajah_b": t_wajah, "ambang_tinjau_c": model.ambang_tinjau,
            "kebijakan": kebijakan, "prioritas": prioritas, "pengaruh": model.pengaruh()}


def uji_ketahanan(sinyal: pd.DataFrame, ulang: int = 20, a: Ambang | None = None) -> dict:
    """Mengulang perbandingan pada banyak pembagian train/test acak.

    Hasil satu pembagian bisa kebetulan karena penipuan di data uji sedikit (±60).
    """
    from sklearn.model_selection import train_test_split

    a = a or Ambang()
    data = sinyal[sinyal["label"].notna()].copy()
    baris = []
    for sd in range(ulang):
        _, uji_id = train_test_split(data["id"], test_size=config.TEST_SIZE,
                                     stratify=data["label"], random_state=sd)
        data["split"] = np.where(data["id"].isin(set(uji_id)), "test", "train")
        m = bangun_model(data, a)
        r = bandingkan(data, m, a)
        kb = {x["kode"]: x for x in r["kebijakan"]}
        # pembanding iso-beban: ambang model disetel agar beban train = beban aturan B
        train = data[data["split"] == "train"]
        beban_b = metrics.metrik_bisnis(terapkan_aturan(train, Ambang(wajah=r["ambang_wajah_b"])))["beban_tinjauan"]
        p_tr, keras = m.skor(train, a), aturan_keras(train, a).to_numpy()
        nb = (train["kemiripan_nama"] < a.nama).to_numpy()
        t_iso = next(float(t) for t in np.round(np.arange(0.005, 1.0, 0.005), 3)
                     if ((~keras) & ((p_tr >= t) | nb)).sum() <= beban_b)
        iso = metrics.metrik_bisnis(m.putuskan(data[data["split"] == "test"], a, t_iso))
        baris.append({
            **{f"{k}_{x}": kb[k][x] for k in "ABC"
               for x in ("penipu_lolos", "sah_setuju", "beban_tinjauan", "total_biaya")},
            "ISO_penipu_lolos": iso["penipu_lolos"], "ISO_sah_setuju": iso["sah_setuju"],
            "ISO_beban_tinjauan": iso["beban_tinjauan"],
            "top_skor": r["prioritas"]["urut_skor_risiko"], "top_waktu": r["prioritas"]["urut_waktu_masuk"],
            "penipu_antre": r["prioritas"]["penipu_di_antrean"],
        })
    h = pd.DataFrame(baris)
    return {
        "ulang": ulang,
        "rata_rata": h.mean().round(2).to_dict(),
        "menang": {
            "iso_sah_lebih_banyak_dari_b": int((h["ISO_sah_setuju"] > h["B_sah_setuju"]).sum()),
            "iso_lolos_tidak_lebih_buruk_dari_b": int((h["ISO_penipu_lolos"] <= h["B_penipu_lolos"]).sum()),
            "c_lolos_lebih_sedikit_dari_a": int((h["C_penipu_lolos"] < h["A_penipu_lolos"]).sum()),
            "c_biaya_lebih_rendah_dari_a": int((h["C_total_biaya"] < h["A_total_biaya"]).sum()),
            "prioritas_lebih_baik": int((h["top_skor"] > h["top_waktu"]).sum()),
        },
    }
