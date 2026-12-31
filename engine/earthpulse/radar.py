"""Sentinel-1 RTC: dry-season backscatter composites, radar change and open-water mapping."""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from rasterio.enums import Resampling
from scipy import ndimage

from . import sources
from .change import sieve_mask
from .composite import grid_key, masked_percentile
from .grid import Grid

COLLECTION = "sentinel-1-rtc"
NODATA = -32768.0


def to_db(linear: np.ndarray) -> np.ndarray:
    out = np.full(linear.shape, np.nan, "float32")
    m = np.isfinite(linear) & (linear > 0)
    out[m] = 10 * np.log10(linear[m])
    return out


def calibrate_threshold(vh_db: np.ndarray, water_ref: np.ndarray, where: np.ndarray,
                        lo: float = -28.0, hi: float = -12.0) -> float:
    """VH threshold (0.5 dB steps) whose water mask best matches a reference mask (IoU)."""
    v, ref = vh_db[where], water_ref[where]
    ok = np.isfinite(v)
    v, ref = v[ok], ref[ok]

    def iou(t):
        m = v < t
        union = (m | ref).sum()
        return (m & ref).sum() / union if union else 0.0

    return float(max(np.arange(lo, hi + 0.5, 0.5), key=iou))


def orbit_of(item: dict) -> tuple:
    p = item["properties"]
    return p.get("sat:orbit_state"), p.get("sat:relative_orbit")


def composite(bbox, start: str, end: str, grid: Grid, cache: Path, orbit: tuple | None = None,
              max_scenes: int = 12, log=print) -> dict:
    """Median gamma0 (linear power) from one orbit track, so viewing geometry matches between years."""
    cache = cache / grid_key(grid) / "s1"
    items = sources.search(COLLECTION, bbox, start, end)
    items = [i for i in items if "vv" in i["assets"] and "vh" in i["assets"]]
    if not items:
        raise RuntimeError(f"No Sentinel-1 RTC scenes between {start} and {end}")
    if orbit is None:
        orbit = Counter(orbit_of(i) for i in items).most_common(1)[0][0]
    use = sorted((i for i in items if orbit_of(i) == orbit), key=lambda i: i["properties"]["datetime"])
    if not use:
        raise RuntimeError(f"No Sentinel-1 scenes on orbit {orbit} between {start} and {end}")
    step = max(len(use) / max_scenes, 1)
    use = [use[int(k * step)] for k in range(min(max_scenes, len(use)))]

    def fetch(job):
        item, pol = job
        return sources.read(COLLECTION, item["assets"][pol]["href"], grid, Resampling.average,
                            cache / f"{item['id']}_{pol}.npz", src_nodata=NODATA)

    jobs = [(i, p) for i in use for p in ("vv", "vh")]
    with ThreadPoolExecutor(6) as ex:
        arrays = dict(zip([(i["id"], p) for i, p in jobs], ex.map(fetch, jobs)))
    out = {}
    for pol in ("vv", "vh"):
        stack = np.stack([arrays[(i["id"], pol)] for i in use]).astype("float32")
        valid = np.isfinite(stack) & (stack > 0) & grid.mask
        count = valid.sum(0)
        stack[~valid] = np.inf
        out[pol] = masked_percentile(stack, count, 0.5)
        out[f"count_{pol}"] = count.astype("int16")
    log(f"[S1 {start[:7]}..{end[:7]}] {len(use)} scenes, orbit {orbit}")
    out.update(orbit=orbit, scenes=[dict(id=i["id"], datetime=i["properties"]["datetime"]) for i in use])
    return out


def water_mask(vh_db: np.ndarray, threshold: float, min_px: int = 20) -> np.ndarray:
    """Smooth specular surfaces return little energy: VH below the threshold is mapped as open water."""
    smooth = ndimage.median_filter(np.nan_to_num(vh_db, nan=0.0), 3)
    return sieve_mask((smooth < threshold) & np.isfinite(vh_db), min_px)
