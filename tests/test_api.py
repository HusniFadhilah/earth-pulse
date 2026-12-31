import io
import sys
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api import main  # noqa: E402

client = TestClient(main.app)


def box(w, s, size):
    ring = [[w, s], [w + size, s], [w + size, s + size], [w, s + size], [w, s]]
    return {"type": "Polygon", "coordinates": [ring]}


OK = {"name": "t", "aoi": box(110.40, -7.05, 0.05), "years": [2021, 2026]}


def test_health():
    assert client.get("/api/health").json()["ok"]


def test_estimate_reports_workload():
    d = client.post("/api/estimate", json=OK).json()
    assert 25 < d["area_km2"] < 35 and d["pixels"] > 200_000 and d["device"] == "CPU"


@pytest.mark.parametrize("patch", [
    {"aoi": box(110.40, -7.05, 0.01)},          # too small
    {"aoi": box(110.0, -7.5, 0.5)},             # too large
    {"years": [2021, 2021]},                    # one distinct year
    {"years": [2015, 2026]},                    # before the supported range
    {"aoi": {"type": "Point", "coordinates": [110.4, -7.0]}},
])
def test_estimate_rejects(patch):
    assert client.post("/api/estimate", json={**OK, **patch}).status_code == 422


def test_api_key_guards_mutations(monkeypatch):
    monkeypatch.setenv("EARTHPULSE_API_KEY", "test-key")
    assert client.post("/api/jobs", json=OK).status_code == 401
    assert client.delete("/api/runs/job-abc").status_code == 401
    assert client.post("/api/jobs/job-abc/cancel", headers={"x-api-key": "test-key"}).status_code == 404


def test_delete_only_custom_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", tmp_path)
    for name in ("semarang", "job-abc"):
        (tmp_path / "runs" / name).mkdir(parents=True)
    assert client.delete("/api/runs/semarang").status_code == 404
    assert client.delete("/api/runs/job-abc").status_code == 200
    assert (tmp_path / "runs" / "semarang").exists() and not (tmp_path / "runs" / "job-abc").exists()


def test_run_files_block_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", tmp_path)
    (tmp_path / "runs" / "semarang").mkdir(parents=True)
    (tmp_path / "runs" / "semarang" / "summary.json").write_text("{}")
    (tmp_path / "secret.txt").write_text("no")
    assert client.get("/api/runs/semarang/summary.json").status_code == 200
    assert client.get("/api/runs/semarang/%2e%2e/%2e%2e/secret.txt").status_code == 404


def _convert(name, content):
    return client.post("/api/aoi/convert", files={"file": (name, content)})


def test_convert_geopackage_and_zipped_shapefile(tmp_path):
    fiona = pytest.importorskip("fiona")
    schema = {"geometry": "Polygon", "properties": {}}
    geom = box(110.40, -7.05, 0.05)
    for driver, name in (("GPKG", "a.gpkg"), ("ESRI Shapefile", "a.shp")):
        with fiona.open(tmp_path / name, "w", driver=driver, crs="EPSG:4326", schema=schema) as dst:
            dst.write({"geometry": geom, "properties": {}})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in tmp_path.glob("a.*"):
            if f.suffix != ".gpkg":
                z.write(f, f.name)
    for name, content in (("a.gpkg", (tmp_path / "a.gpkg").read_bytes()), ("a.zip", buf.getvalue())):
        r = _convert(name, content)
        assert r.status_code == 200, r.text
        assert r.json()["features"][0]["geometry"]["type"] == "Polygon"


def test_convert_rejects_bad_uploads():
    assert _convert("a.exe", b"x").status_code == 422
    assert _convert("a.zip", b"not a zip").status_code == 422
    assert _convert("a.gpkg", b"x" * (main.MAX_UPLOAD + 1)).status_code == 413
