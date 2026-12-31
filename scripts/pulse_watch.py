#!/usr/bin/env python3
"""Compare the newest Sentinel-2 imagery with the same season a year earlier and publish the result."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from earthpulse.change import sieve_mask  # noqa: E402
from earthpulse.composite import composite  # noqa: E402
from earthpulse.config import Period, RunConfig  # noqa: E402
from earthpulse.export import WebMapper  # noqa: E402
from earthpulse.grid import load_aoi, make_grid  # noqa: E402
from earthpulse.watch import flag_changes  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aoi", default=str(ROOT / "data/aoi/kota_semarang.geojson"))
    ap.add_argument("--out", default=str(ROOT / "web/public/data/watch"))
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--today", default=None, help="YYYY-MM-DD, for reproducing a past run")
    ap.add_argument("--construction-ha", type=float, default=100.0, help="alert threshold")
    ap.add_argument("--vegetation-ha", type=float, default=150.0, help="alert threshold")
    a = ap.parse_args()

    today = dt.date.fromisoformat(a.today) if a.today else dt.datetime.now(dt.timezone.utc).date()
    windows = {}
    for name, end in (("current", today), ("baseline", today - dt.timedelta(days=365))):
        windows[name] = Period(name, str(end - dt.timedelta(days=a.days)), str(end))
    cfg = RunConfig(name="watch", periods=list(windows.values()), resolution=20, max_scenes=12, max_cloud_cover=80,
                    min_clear_fraction=0.05)
    aoi = load_aoi(json.loads(Path(a.aoi).read_text()))
    grid = make_grid(aoi, cfg.resolution)
    cache = ROOT / "data/cache"
    now, base = (composite(aoi.bounds, windows[k], grid, cfg, cache, print) for k in ("current", "baseline"))

    flags = flag_changes(now["bands"], base["bands"], grid.mask, now["ndvi_p90"])
    comparable = flags["comparable"]
    construction = sieve_mask(flags["construction"], 10)
    loss = sieve_mask(flags["vegetation_loss"] & ~construction, 10)
    pct = float(comparable.sum() / grid.mask.sum() * 100)
    px = grid.pixel_area_ha
    status = "ok" if pct >= 50 else "insufficient_data"
    result = dict(
        run_at=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        current=dict(start=windows["current"].start, end=windows["current"].end, scenes=len(now["scenes"])),
        baseline=dict(start=windows["baseline"].start, end=windows["baseline"].end, scenes=len(base["scenes"])),
        status=status, comparable_pct=round(pct, 1),
        possible_construction_ha=round(float(construction.sum() * px), 1),
        vegetation_loss_ha=round(float(loss.sum() * px), 1),
        thresholds=dict(construction_ha=a.construction_ha, vegetation_ha=a.vegetation_ha))
    result["alert"] = bool(status == "ok" and (result["possible_construction_ha"] >= a.construction_ha
                                               or result["vegetation_loss_ha"] >= a.vegetation_ha))

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    web = WebMapper(grid, out)
    layer = np.zeros(grid.shape, "uint8")
    layer[loss] = 1
    layer[construction] = 2
    result["layer"] = web.categorical("flags", layer, {1: "#fbbf24", 2: "#f97316"})
    result["corners"] = web.corners
    (out / "latest.json").write_text(json.dumps(result, indent=1, allow_nan=False))
    hist_path = out / "history.json"
    history = json.loads(hist_path.read_text()) if hist_path.exists() else []
    keys = ("run_at", "status", "alert", "comparable_pct", "possible_construction_ha", "vegetation_loss_ha")
    history = (history + [{k: result[k] for k in keys}])[-104:]
    hist_path.write_text(json.dumps(history, indent=1))

    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"alert={str(result['alert']).lower()}\n")
            fh.write(f"summary=Possible cleared or newly built land {result['possible_construction_ha']} ha, vegetation loss "
                     f"{result['vegetation_loss_ha']} ha ({result['current']['start']} to {result['current']['end']} "
                     f"vs a year earlier). Spectral candidates, not verified.\n")
    print(json.dumps({k: v for k, v in result.items() if k != "corners"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
