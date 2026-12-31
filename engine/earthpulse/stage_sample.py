"""Stratified random reference points for a human interpreter (labels are NOT filled in here)."""
from __future__ import annotations

import numpy as np
from rasterio.warp import transform

from .config import CLASSES
from .ext_common import load_context, write_json


def run(log=print, per_year_total: int = 240, minimum: int = 25) -> dict:
    ctx = load_context()
    grid, rng = ctx.grid, np.random.default_rng(2026)
    years = {}
    for label in ("2021", "2026"):
        cls = ctx.landcover(label)
        cls = np.where(grid.mask, cls, 0)
        ids = [c for c in CLASSES if (cls == c).any()]
        area = {c: float((cls == c).sum() * grid.pixel_area_ha) for c in ids}
        total = sum(area.values())
        spare = per_year_total - minimum * len(ids)
        points = []
        for c in ids:
            n = minimum + int(round(spare * area[c] / total))
            flat = rng.choice(np.flatnonzero(cls == c), n, replace=False)
            rows, cols = np.unravel_index(flat, grid.shape)
            xs, ys = grid.transform * (cols + 0.5, rows + 0.5)
            lon, lat = transform(grid.crs, "EPSG:4326", list(xs), list(ys))
            points += [dict(lon=round(x, 6), lat=round(y, 6), stratum=int(c)) for x, y in zip(lon, lat)]
        rng.shuffle(points)
        for i, p in enumerate(points):
            p["id"] = f"{label}-{i + 1:03d}"
        years[label] = dict(points=points, mapped_area_ha={str(c): round(a, 1) for c, a in area.items()})
        log(f"  {label}: {len(points)} reference points")
    data = dict(design="stratified random sample by mapped class; strata weights are mapped areas", seed=2026,
                years=years)
    write_json(ctx.out / "sample.json", data)
    return data
