"""Mencetak ulang semua angka utama laporan dari nol — [UAS-BARU].

Jalankan dari folder proyek:
    python scripts/reproduksi.py

Angka disimpan juga ke output/angka_laporan.json. Karena seed tetap (42),
angka di mesin mana pun harus sama.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from ekyc import config, metrics  # noqa: E402
from ekyc.db.seed import siapkan  # noqa: E402
from ekyc.db.session import pabrik_sesi  # noqa: E402
from ekyc.layanan import muat_sinyal  # noqa: E402
from ekyc.pipeline import Ambang, terapkan_aturan  # noqa: E402

pd.set_option("display.width", 110)


def judul(t: str) -> None:
    print(f"\n{'=' * 70}\n{t}\n{'=' * 70}")


def main() -> None:
    siapkan()
    with pabrik_sesi()() as s:
        sinyal = muat_sinyal(s, hanya_dataset=True)
    data = sinyal[sinyal["label"].notna()]           # hanya pengajuan dataset

    judul("Modul 1 — Validasi NIK")
    print(pd.crosstab(data["pola"], [data["nik_struktur_ok"], data["nik_ada"]],
                      rownames=["pola"], colnames=["struktur_ok", "terdaftar"]).to_string())

    judul("Modul 3 — FAR, FRR, dan EER face matching")
    tabel = metrics.tabel_far_frr(data)
    pilih = tabel[tabel["ambang"].isin([0.50, 0.70, 0.80, 0.85, 0.88, 0.90, 0.95])]
    print(pilih.round(3).to_string(index=False))
    eer = metrics.titik_eer(tabel)
    print(f"\nTitik EER sekitar ambang {eer['ambang']:.2f}: "
          f"FAR {metrics.persen(eer['FAR'])}, FRR {metrics.persen(eer['FRR'])}")

    judul("Modul 5 — Keputusan per pola (ambang wajah 0,85)")
    df = terapkan_aturan(data, Ambang())
    print(metrics.per_pola(df).to_string())

    judul("Metrik bisnis dan biaya (baseline)")
    m = metrics.metrik_bisnis(df)
    print(f"Penipuan lolos otomatis   : {m['penipu_lolos']} dari {m['jumlah_penipuan']} "
          f"({metrics.persen(m['persen_penipu_lolos'])})")
    print(f"Nasabah sah disetujui     : {m['sah_setuju']} dari {m['jumlah_sah']} "
          f"({metrics.persen(m['persen_sah_setuju'])})")
    print(f"Nasabah sah ditinjau      : {m['sah_tinjau']} ({metrics.persen(m['persen_sah_tinjau'])})")
    print(f"Nasabah sah ditolak       : {m['sah_tolak']} ({metrics.persen(m['persen_sah_tolak'])})")
    print(f"Beban tinjauan manual     : {m['beban_tinjauan']} dari {m['jumlah_pengajuan']} "
          f"({metrics.persen(m['persen_beban_tinjauan'])})")
    print(f"Biaya penipu lolos        : {metrics.rupiah(m['biaya_penipu_lolos'])}")
    print(f"Biaya nasabah sah ditolak : {metrics.rupiah(m['biaya_sah_ditolak'])}")
    print(f"Biaya tinjauan (asumsi)   : {metrics.rupiah(m['biaya_tinjauan'])}")
    print(f"TOTAL BIAYA               : {metrics.rupiah(m['total_biaya'])}")

    judul("Refleksi 5 — Sensitivitas ambang wajah")
    baris = []
    for t in (0.80, 0.85, 0.90):
        mm = metrics.metrik_bisnis(terapkan_aturan(data, Ambang(wajah=t)))
        baris.append({"ambang_wajah": t, "penipu_lolos": mm["penipu_lolos"],
                      "sah_ditinjau": mm["sah_tinjau"], "beban_tinjauan": mm["beban_tinjauan"],
                      "total_biaya": metrics.rupiah(mm["total_biaya"])})
    print(pd.DataFrame(baris).to_string(index=False))

    judul("Bagian 3 rubrik — Sebelum vs sesudah (data UJI 30%, seed 42)")
    from ekyc import risk
    model = risk.bangun_model(data)
    banding = risk.bandingkan(data, model)
    for k in banding["kebijakan"]:
        print(f"{k['kode']}. {k['nama']}")
        print(f"   penipu lolos {k['penipu_lolos']}/{k['jumlah_penipuan']} | sah disetujui "
              f"{k['sah_setuju']}/{k['jumlah_sah']} | sah ditolak {k['sah_tolak']} | beban "
              f"{k['beban_tinjauan']} | biaya {metrics.rupiah(k['total_biaya'])}")
    print(f"Kapasitas tim untuk {banding['jumlah_uji']} pengajuan uji: {banding['kapasitas_uji']:.0f}")
    p = banding["prioritas"]
    print(f"Prioritas antrean: penipu di {p['k']} kasus teratas = {p['urut_skor_risiko']} "
          f"(skor risiko) vs {p['urut_waktu_masuk']} (urut waktu), dari {p['penipu_di_antrean']}")
    print("Pengaruh sinyal:", ", ".join(f"{x['fitur']} {x['koefisien']:+.2f}" for x in banding["pengaruh"]))

    judul("Uji ketahanan — 20 pembagian train/test acak")
    tahan = risk.uji_ketahanan(data)
    r = tahan["rata_rata"]
    for kode in "ABC":
        print(f"{kode}: penipu lolos {r[kode + '_penipu_lolos']:.2f} | sah disetujui "
              f"{r[kode + '_sah_setuju']:.1f} | beban {r[kode + '_beban_tinjauan']:.1f} | "
              f"biaya {metrics.rupiah(r[kode + '_total_biaya'])}")
    print(f"Prioritas: {r['top_skor']:.2f} vs {r['top_waktu']:.2f} penipu di 20 teratas")
    print("Jumlah pembagian yang menang:", tahan["menang"])

    keluaran = {"seed": config.SEED, "baseline": m, "eer": eer, "sensitivitas": baris,
                "perbandingan": banding, "ketahanan": tahan}
    path = config.OUTPUT_DIR / "angka_laporan.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(keluaran, indent=2, ensure_ascii=False, default=float),
                    encoding="utf-8")
    print(f"\nDisimpan: {path}")


if __name__ == "__main__":
    main()
