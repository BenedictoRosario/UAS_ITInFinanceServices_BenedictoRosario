"""Uji asap UI Streamlit (tidak memerlukan server API menyala)."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "ui" / "app.py")


def test_halaman_masuk_tampil_tanpa_error():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("Portal e-KYC" in m.value for m in at.markdown)
    assert any("Selamat datang kembali" in m.value for m in at.markdown)
    assert len(at.text_input) == 2                       # username, password


def test_checklist_password_di_halaman_daftar():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.switch_page("halaman/daftar.py").run()
    assert not at.exception
    at.text_input[2].input("abc").run()
    syarat = next(m.value for m in at.markdown if "karakter" in m.value)
    import re
    status = {t: "ok" in k for k, t in re.findall(r'<div class="(syarat[^"]*)">.*?</span>([^<]+)</div>', syarat)}
    assert status == {"Minimal 8 karakter": False, "Mengandung huruf": True, "Mengandung angka": False}


def test_halaman_lupa_password_tampil():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.switch_page("halaman/lupa_password.py").run()
    assert not at.exception
    assert any("Atur ulang password" in m.value for m in at.markdown)
    assert at.button(key="FormSubmitter:form_lupa-Kirim kode") is not None


def test_sapaan_sesuai_jam():
    import sys
    sys.path.insert(0, str(Path(APP).parent))
    from unittest import mock
    import komponen
    from datetime import datetime as asli

    for jam, harap in [(0, "malam"), (3, "malam"), (7, "pagi"), (12, "siang"), (16, "sore"), (20, "malam")]:
        palsu = mock.MagicMock(wraps=asli)
        palsu.now.return_value = asli(2026, 11, 30, jam, 0)
        with mock.patch("datetime.datetime", palsu):
            assert komponen.sapaan().endswith(harap), jam
