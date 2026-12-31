#!/usr/bin/env python3
"""Write and execute the notebooks (they need a finished pilot run in data/runs/semarang)."""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
SETUP = '''import sys, json
from pathlib import Path
ROOT = Path.cwd().resolve().parent
sys.path.insert(0, str(ROOT / "engine"))
RUN = ROOT / "data/runs/semarang"
import numpy as np, matplotlib.pyplot as plt'''

NB = {
    "00_setup_and_data_access": ["# Setup and data access\nChecks libraries and that the public sources answer.", SETUP,
        '''import requests, rasterio, sklearn
from earthpulse.config import STAC_URL
print(rasterio.__version__, sklearn.__version__, requests.get(STAC_URL, timeout=30).status_code)'''],
    "01_stac_search": ["# STAC search\nReal Sentinel-2 scenes over Kota Semarang; nothing is fabricated.", SETUP,
        '''from earthpulse.config import dry_season
from earthpulse.grid import load_aoi
from earthpulse.stac import search, dedupe
aoi = load_aoi(json.loads((ROOT / "data/aoi/kota_semarang.geojson").read_text()))
p = dry_season(2026)
items = dedupe(search(aoi.bounds, p.start, p.end, 60))
print(len(items), "scenes after removing reprocessed duplicates")
for it in items[:8]:
    print(it["id"], it["properties"]["datetime"][:10], round(it["properties"]["eo:cloud_cover"], 1))'''],
    "02_composite_and_indices": ["# Composite and spectral indices\nReads the exported products.", SETUP,
        '''import rasterio
fig, ax = plt.subplots(1, 2, figsize=(12, 5))
for a, year in zip(ax, (2019, 2026)):
    with rasterio.open(RUN / f"rasters/ndvi_{year}.tif") as src:
        x = src.read(1, masked=True) * src.scales[0]
    im = a.imshow(x, vmin=-0.2, vmax=0.9, cmap="RdYlGn"); a.set_title(f"NDVI {year}"); a.axis("off")
    print(year, "median NDVI", round(float(np.ma.median(x)), 3))
fig.colorbar(im, ax=ax, shrink=0.7); plt.show()'''],
    "03_classification_validation": ["# Classification and spatial validation\nScores are agreement with ESA WorldCover, not ground accuracy.", SETUP,
        '''s = json.loads((RUN / "summary.json").read_text())
for name, r in s["validation"]["comparison"].items():
    print(f"{name:22s} OA {r['overall_accuracy']:.3f}  mIoU {r['mean_iou']:.3f}")
for c, r in s["validation"]["comparison"]["random_forest"]["per_class"].items():
    print(f"{s['classes'][c]['en']:28s} user {r['precision_users']:.2f} producer {r['recall_producers']:.2f}")
s["validation"]["calibration"] | {"reliability": "..."}'''],
    "04_change_analysis": ["# Change analysis\nRecomputes class areas from the GeoTIFFs and checks them against the summary.", SETUP,
        '''import rasterio
from earthpulse.change import class_areas, transition_matrix
s = json.loads((RUN / "summary.json").read_text())
years = s["meta"]["periods"]
maps = {}
for y in years:
    with rasterio.open(RUN / f"rasters/landcover_{y}.tif") as src:
        maps[y] = src.read(1); px_ha = abs(src.transform.a * src.transform.e) / 1e4
common = np.all([maps[y] > 0 for y in years], axis=0)
for y in years:
    built = (maps[y][common] == 5).sum() * px_ha
    print(y, "built-up", round(float(built)), "ha")
    assert abs(built - s["periods"][years.index(y)]["areas_common_ha"]["5"]) < 1
print("areas reproduce the summary")'''],
}

for name, cells in NB.items():
    nb = nbf.v4.new_notebook(cells=[nbf.v4.new_markdown_cell(cells[0])] + [nbf.v4.new_code_cell(c) for c in cells[1:]])
    NotebookClient(nb, timeout=300, resources={"metadata": {"path": str(ROOT / "notebooks")}}).execute()
    nbf.write(nb, ROOT / "notebooks" / f"{name}.ipynb")
    print("executed", name)
