"""Pengaturan bersama pytest."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(scope="module")
def klien(tmp_path_factory):
    """Klien API dengan database sementara (database utama tidak tersentuh)."""
    from fastapi.testclient import TestClient

    from ekyc.db.session import engine_utama

    db = tmp_path_factory.mktemp("api") / "api.db"
    lama = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
    engine_utama.cache_clear()
    from api.main import app
    with TestClient(app) as c:
        yield c
    engine_utama.cache_clear()
    if lama is None:
        os.environ.pop("DATABASE_URL", None)
    else:
        os.environ["DATABASE_URL"] = lama


def masuk(klien, username, password) -> dict:
    """Login dan kembalikan header Authorization."""
    r = klien.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
