#!/usr/bin/env python3
"""Run the flagship pilot: Kota Semarang, dry seasons 2019, 2021, 2024, 2026."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from earthpulse.config import RunConfig  # noqa: E402
from earthpulse.pipeline import run  # noqa: E402

aoi = json.loads((ROOT / "data/aoi/kota_semarang.geojson").read_text())
districts = json.loads((ROOT / "data/aoi/kecamatan.geojson").read_text())
reports = "--no-reports" not in sys.argv
run(RunConfig(), aoi, ROOT / "data/runs/semarang", ROOT / "data/cache", districts,
    log=lambda m: print(m, flush=True), reports=reports)
