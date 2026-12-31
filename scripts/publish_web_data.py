#!/usr/bin/env python3
"""Copy a finished run into web/public so the static app can serve it without a backend."""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src, dst = ROOT / "data/runs/semarang", ROOT / "web/public/data/semarang"
shutil.rmtree(dst, ignore_errors=True)
dst.mkdir(parents=True)
for d in ("web", "reports", "tables", "vectors"):
    shutil.copytree(src / d, dst / d)
(dst / "rasters").mkdir()
for pattern in ("landcover_*.tif", "confidence_*.tif", "transitions_*.tif", "dndvi_*.tif"):
    for f in (src / "rasters").glob(pattern):
        shutil.copy(f, dst / "rasters" / f.name)
for f in ("summary.json", "manifest.json", "aoi.geojson"):
    shutil.copy(src / f, dst / f)
shutil.copy(ROOT / "data/aoi/kecamatan.geojson", dst / "kecamatan.geojson")
# Vercel serves *.html only as clean URLs (file.html answers 404), so reports are published as .htm
for f in (dst / "reports").glob("*.html"):
    f.rename(f.with_suffix(".htm"))
print(sum(p.stat().st_size for p in dst.rglob("*") if p.is_file()) / 1e6, "MB")

# extension results (radar, Landsat, U-Net, scenarios, reference sample)
ext = src / "ext"
if ext.exists():
    shutil.copytree(ext, dst / "ext", ignore=shutil.ignore_patterns("s1_vh_db_*", "landsat_lst_*", "custom",
                                                                    "prithvi_scratch_*"))
    print("with extensions:", sum(p.stat().st_size for p in dst.rglob("*") if p.is_file()) / 1e6, "MB")

# notebooks (with outputs), then a checksummed inventory of everything published
shutil.copytree(ROOT / "notebooks", dst / "notebooks", ignore=shutil.ignore_patterns(".*", "__pycache__"))
files = [dict(path=p.relative_to(dst).as_posix(), bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
         for p in sorted(dst.rglob("*")) if p.is_file()]
(dst / "files.json").write_text(json.dumps(dict(files=files)))
print(len(files), "files listed")
