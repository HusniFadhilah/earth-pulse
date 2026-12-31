"""Shared context for the extension stages (radar, Landsat, deep learning, futures)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio

from .config import RunConfig
from .grid import Grid, load_aoi, make_grid

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Context:
    cfg: RunConfig
    aoi: object
    grid: Grid
    run: Path
    cache: Path
    out: Path

    def summary(self) -> dict:
        return json.loads((self.run / "summary.json").read_text())

    def landcover(self, label: str) -> np.ndarray:
        with rasterio.open(self.run / "rasters" / f"landcover_{label}.tif") as src:
            return src.read(1)


def load_context(run: str = "semarang") -> Context:
    cfg = RunConfig()
    path = ROOT / "data" / "runs" / run
    aoi = load_aoi(json.loads((path / "aoi.geojson").read_text()))
    out = path / "ext"
    out.mkdir(exist_ok=True)
    return Context(cfg, aoi, make_grid(aoi, cfg.resolution), path, ROOT / "data" / "cache", out)


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, allow_nan=False))
