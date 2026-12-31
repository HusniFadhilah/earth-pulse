"""EARTH PULSE API: AOI conversion, workload estimate, background analysis jobs, result files.

Single-node design: one worker thread, job state in memory, results on disk. No user accounts or
tenant isolation, so do not expose it publicly without an authenticating proxy. Setting
EARTHPULSE_API_KEY requires the X-API-Key header on every mutating request.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from earthpulse.config import RunConfig, dry_season  # noqa: E402
from earthpulse.grid import load_aoi, to_crs, utm_crs  # noqa: E402
from earthpulse.pipeline import Cancelled, run  # noqa: E402

DATA = Path(os.environ.get("EARTHPULSE_DATA", ROOT / "data"))
MAX_AREA_KM2 = float(os.environ.get("EARTHPULSE_MAX_AREA_KM2", "150"))
MAX_UPLOAD = 5 * 1024 * 1024
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")

app = FastAPI(title="EARTH PULSE API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"],
                   allow_origins=os.environ.get("EARTHPULSE_CORS", "http://localhost:3000").split(","))

jobs: dict[str, dict] = {}
lock = threading.Lock()
worker = ThreadPoolExecutor(1)


def require_key(x_api_key: str | None = Header(None)):
    key = os.environ.get("EARTHPULSE_API_KEY")
    if key and x_api_key != key:
        raise HTTPException(401, "Invalid or missing API key")


class JobRequest(BaseModel):
    name: str = Field("Custom AOI", max_length=80)
    aoi: dict
    years: list[int] = Field(min_length=2, max_length=4)


def check_request(req: JobRequest) -> tuple[float, RunConfig]:
    try:
        geom = load_aoi(req.aoi)
    except Exception as exc:
        raise HTTPException(422, f"Invalid AOI: {exc}") from exc
    c = geom.centroid
    projected = to_crs(geom, utm_crs(c.x, c.y))
    area = projected.area / 1e6
    minx, miny, maxx, maxy = projected.bounds
    if area > MAX_AREA_KM2 or (maxx - minx) * (maxy - miny) / 1e6 > MAX_AREA_KM2 * 4:
        raise HTTPException(422, f"AOI is {area:.0f} km2; the limit is {MAX_AREA_KM2:.0f} km2")
    if area < 4 * 4:
        raise HTTPException(422, "AOI must be at least 16 km2 so spatial cross-validation has enough blocks")
    years = sorted(set(req.years))
    if len(years) < 2 or years[0] < 2019 or years[-1] > 2026:
        raise HTTPException(422, "Choose 2 to 4 different years between 2019 and 2026")
    cfg = RunConfig(name=req.name, periods=[dry_season(y) for y in years], ensemble_size=8,
                    training_period=str(min(years, key=lambda y: abs(y - 2021))),
                    block_size_m=1000 if area < 60 else 2000)
    return area, cfg


@app.get("/api/health")
def health():
    return dict(ok=True, max_area_km2=MAX_AREA_KM2, key_required=bool(os.environ.get("EARTHPULSE_API_KEY")))


@app.post("/api/estimate")
def estimate(req: JobRequest):
    area, cfg = check_request(req)
    pixels = area * 1e6 / cfg.resolution ** 2
    n = len(cfg.periods)
    return dict(area_km2=round(area, 1), pixels=int(pixels), periods=n, max_scenes=cfg.max_scenes,
                download_mb=round(n * cfg.max_scenes * 8 * pixels * 2.4 / 1e6),
                disk_mb=round(n * pixels * 60 / 1e6), peak_ram_gb=round(0.8 + pixels * 700 / 1e9, 1),
                runtime_minutes=round(1.5 + n * area / 110, 1), device="CPU",
                note="Rough figures scaled from the Semarang pilot on 2 CPU cores")


def _execute(job_id: str, req: JobRequest, cfg: RunConfig):
    job = jobs[job_id]
    out = DATA / "runs" / job_id
    if job["cancel"]:
        job["status"] = "cancelled"
        return
    job["status"] = "running"
    try:
        run(cfg, req.aoi, out, DATA / "cache", log=lambda m: job["log"].append(m),
            should_cancel=lambda: job["cancel"])
        job["status"] = "done"
    except Cancelled:
        job["status"] = "cancelled"
        shutil.rmtree(out, ignore_errors=True)
    except Exception as exc:
        job["status"], job["error"] = "failed", str(exc)
        shutil.rmtree(out, ignore_errors=True)


@app.post("/api/jobs", status_code=202, dependencies=[Depends(require_key)])
def create_job(req: JobRequest):
    _, cfg = check_request(req)
    with lock:
        if sum(j["status"] in ("queued", "running") for j in jobs.values()) >= 3:
            raise HTTPException(429, "Too many jobs queued")
        job_id = "job-" + uuid.uuid4().hex[:10]
        jobs[job_id] = dict(id=job_id, name=req.name, status="queued", log=[], cancel=False, error=None)
    worker.submit(_execute, job_id, req, cfg)
    return dict(id=job_id)


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Unknown job")
    j = jobs[job_id]
    return dict(id=job_id, name=j["name"], status=j["status"], log=j["log"][-30:], error=j["error"])


@app.post("/api/jobs/{job_id}/cancel", dependencies=[Depends(require_key)])
def cancel_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Unknown job")
    jobs[job_id]["cancel"] = True
    return dict(id=job_id, cancelling=True)


@app.delete("/api/runs/{run_id}", dependencies=[Depends(require_key)])
def delete_run(run_id: str):
    """User-controlled deletion of a custom analysis (the bundled pilot is protected)."""
    path = DATA / "runs" / run_id
    if not ID_RE.match(run_id) or not run_id.startswith("job-") or not path.is_dir():
        raise HTTPException(404, "Unknown run")
    if jobs.get(run_id, {}).get("status") in ("queued", "running"):
        raise HTTPException(409, "Cancel the job first")
    shutil.rmtree(path)
    jobs.pop(run_id, None)
    return dict(deleted=run_id)


def read_vector(filename: str, content: bytes) -> dict:
    """GeoPackage or zipped shapefile to a WGS84 FeatureCollection, without extracting archives."""
    import fiona
    from fiona.transform import transform_geom

    suffix = Path(filename).suffix.lower()
    if suffix not in (".gpkg", ".zip"):
        raise ValueError("Upload a .gpkg or a zipped shapefile (.zip)")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(content)
        if suffix == ".zip":
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                infos = z.infolist()
                if len(infos) > 30 or sum(i.file_size for i in infos) > 8 * MAX_UPLOAD:
                    raise ValueError("Archive is too large")
                shp = [i.filename for i in infos if i.filename.lower().endswith(".shp")]
                if len(shp) != 1 or ".." in shp[0] or shp[0].startswith("/"):
                    raise ValueError("Archive must hold exactly one shapefile")
            src_path = f"zip://{path}!{shp[0]}"
        else:
            src_path = str(path)
        with fiona.open(src_path) as src:
            if not src.crs:
                raise ValueError("The file has no coordinate reference system")
            feats = []
            for i, f in enumerate(src):
                if i >= 500:
                    raise ValueError("Too many features (limit 500)")
                g = transform_geom(src.crs, "EPSG:4326", f["geometry"])
                feats.append(dict(type="Feature", properties={}, geometry=dict(g)))
    fc = dict(type="FeatureCollection", features=feats)
    load_aoi(fc)
    return json.loads(json.dumps(fc))


@app.post("/api/aoi/convert", dependencies=[Depends(require_key)])
async def convert_aoi(file: UploadFile):
    content = await file.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 5 MB")
    try:
        return read_vector(file.filename or "", content)
    except Exception as exc:
        raise HTTPException(422, f"Could not read file: {exc}") from exc


@app.get("/api/runs/{run_id}/{path:path}")
def run_file(run_id: str, path: str):
    base = (DATA / "runs" / run_id).resolve()
    target = (base / path).resolve()
    if not ID_RE.match(run_id) or not target.is_relative_to(base) or not target.is_file():
        raise HTTPException(404, "Not found")
    return FileResponse(target)


if (ROOT / "web" / "out").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "out", html=True), name="web")
