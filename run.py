"""Menjalankan seluruh aplikasi dengan SATU perintah — [UAS-BARU].

    python run.py

Langkah:
1. Menyiapkan data sintetis, database, konfigurasi, dan akun demo (bila belum ada).
2. Menyalakan API (FastAPI) di http://127.0.0.1:8000
3. Menyalakan UI (Streamlit) di http://127.0.0.1:8501 dan membukanya di browser.
Tekan Ctrl+C untuk menghentikan keduanya.

Tidak memerlukan API key maupun internet.
"""
from __future__ import annotations

import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

AKAR = Path(__file__).resolve().parent
sys.path.insert(0, str(AKAR))

if sys.version_info < (3, 10):
    sys.exit("Butuh Python 3.10 atau lebih baru.")

from ekyc import config  # noqa: E402


def port_terpakai(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def tunggu_api(batas_detik: int = 60) -> bool:
    import httpx
    akhir = time.time() + batas_detik
    while time.time() < akhir:
        try:
            if httpx.get(f"{config.API_URL}/health", timeout=2).status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    return False


def main() -> None:
    for port, nama in ((config.API_PORT, "API"), (config.UI_PORT, "UI")):
        if port_terpakai(port):
            sys.exit(f"Port {port} ({nama}) sudah dipakai. Tutup terminal lain yang masih "
                     f"menjalankan aplikasi ini, lalu coba lagi.")

    print("1/3  Menyiapkan data dan database…")
    from ekyc.db.seed import siapkan
    r = siapkan()
    print(f"     {r['pengajuan']} pengajuan, {r['penduduk']} penduduk, {r['akun']} akun demo")

    print("2/3  Menyalakan API…")
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app",
                            "--host", config.API_HOST, "--port", str(config.API_PORT),
                            "--log-level", "warning"], cwd=AKAR)
    if not tunggu_api():
        api.terminate()
        sys.exit("API gagal menyala. Lihat pesan error di atas.")

    print("3/3  Menyalakan UI…")
    ui = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "ui/app.py",
                           "--server.port", str(config.UI_PORT),
                           "--server.address", "127.0.0.1"], cwd=AKAR)
    alamat = f"http://127.0.0.1:{config.UI_PORT}"
    time.sleep(3)
    webbrowser.open(alamat)

    print(f"""
==============================================================
 Portal e-KYC berjalan
   Aplikasi : {alamat}
   API docs : http://{config.API_HOST}:{config.API_PORT}/docs
 Akun demo : rina / Analis123   (analis)
             admin / Admin1234  (admin)
             budi / Nasabah123  (nasabah)
 Tekan Ctrl+C untuk berhenti.
==============================================================""")
    try:
        while api.poll() is None and ui.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nMenghentikan aplikasi…")
    finally:
        for p in (ui, api):
            if p.poll() is None:
                p.terminate()
        for p in (ui, api):
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
        print("Selesai.")


if __name__ == "__main__":
    main()
