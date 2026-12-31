"""Scene selection, windowed COG reading, cloud masking and median compositing."""
from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from scipy import ndimage

from .config import BANDS, SCL_CLEAR, SCL_CLOUD, Period, RunConfig
from .grid import Grid
from .stac import dedupe, reflectance_params, search

GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2", GDAL_HTTP_TIMEOUT="90",
                VSI_CACHE="TRUE")


def grid_key(grid: Grid) -> str:
    s = f"{grid.crs.to_epsg()}|{tuple(grid.transform)}|{grid.width}|{grid.height}"
    return hashlib.sha1(s.encode()).hexdigest()[:10]


def read_on_grid(href: str, grid: Grid, resampling: Resampling, cache: Path | None = None,
                 tries: int = 4) -> np.ndarray:
    """Read one raster asset warped onto the analysis grid (0 = no data)."""
    if cache and cache.exists():
        return np.load(cache)["a"]
    last = None
    for i in range(tries):
        try:
            with rasterio.Env(**GDAL_ENV), rasterio.open(href) as src, WarpedVRT(
                    src, crs=grid.crs.to_wkt(), transform=grid.transform, width=grid.width,
                    height=grid.height, resampling=resampling, src_nodata=0, nodata=0) as vrt:
                arr = vrt.read(1)
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(cache, a=arr)
            return arr
        except Exception as exc:  # network and GDAL errors surface as many types
            last = exc
            time.sleep(2 ** i)
    raise RuntimeError(f"Could not read {href}: {last}")


def clear_mask(scl: np.ndarray, dilation_px: int) -> np.ndarray:
    cloud = np.isin(scl, SCL_CLOUD)
    if dilation_px > 0:
        cloud = ndimage.binary_dilation(cloud, iterations=dilation_px)
    return np.isin(scl, SCL_CLEAR) & ~cloud


def select_scenes(aoi_bbox, period: Period, grid: Grid, cfg: RunConfig, cache: Path, log=print):
    """Rank candidate scenes by the clear fraction *inside the AOI*, not the tile cloud cover."""
    items = dedupe(search(aoi_bbox, period.start, period.end, cfg.max_cloud_cover))
    if not items:
        raise RuntimeError(f"No Sentinel-2 scenes for {period.label} in this area")

    def score(item):
        scl = read_on_grid(item["assets"]["scl"]["href"], grid, Resampling.nearest,
                           cache / f"{item['id']}_scl.npz")
        clear = clear_mask(scl, cfg.cloud_dilation_px)
        return float(clear[grid.mask].mean()), item

    with ThreadPoolExecutor(8) as ex:
        scored = list(ex.map(score, items))
    scored.sort(key=lambda s: -s[0])
    chosen = [(f, i) for f, i in scored if f >= cfg.min_clear_fraction][: cfg.max_scenes]
    if not chosen:
        raise RuntimeError(f"No sufficiently clear observations for {period.label}")
    log(f"[{period.label}] {len(items)} candidate scenes, using {len(chosen)} "
        f"(clear {chosen[-1][0]:.0%}-{chosen[0][0]:.0%} of AOI)")
    return chosen, len(items)


def masked_percentile(stack: np.ndarray, count: np.ndarray, q: float) -> np.ndarray:
    """Per-pixel percentile of a (n, h, w) float stack whose invalid values are +inf."""
    s = np.sort(stack, axis=0)
    pos = q * np.maximum(count - 1, 0)
    lo, hi = np.floor(pos).astype(np.intp), np.ceil(pos).astype(np.intp)
    vlo = np.take_along_axis(s, lo[None], 0)[0]
    vhi = np.take_along_axis(s, hi[None], 0)[0]
    with np.errstate(invalid="ignore"):
        out = vlo + (vhi - vlo) * (pos - lo).astype("float32")
    out[count == 0] = np.nan
    return out.astype("float32")


def composite(aoi_bbox, period: Period, grid: Grid, cfg: RunConfig, cache: Path, log=print) -> dict:
    """Median surface reflectance per band, NDVI p10/p90, observation count and provenance."""
    cache = cache / grid_key(grid)
    chosen, n_candidates = select_scenes(aoi_bbox, period, grid, cfg, cache, log)
    items = [i for _, i in chosen]

    jobs = [(it, b) for it in items for b in BANDS]

    def fetch(job):
        it, b = job
        rs = Resampling.bilinear if BANDS[b][1] > grid.res else Resampling.average
        read_on_grid(it["assets"][b]["href"], grid, rs, cache / f"{it['id']}_{b}.npz")

    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(fetch, jobs))
    log(f"[{period.label}] {len(jobs)} band windows ready in {time.time() - t0:.0f}s")

    n, (h, w) = len(items), grid.shape
    clear = np.zeros((n, h, w), bool)
    for k, it in enumerate(items):
        clear[k] = clear_mask(np.load(cache / f"{it['id']}_scl.npz")["a"], cfg.cloud_dilation_px)
        for b in BANDS:  # a pixel is valid only when every band has data
            clear[k] &= np.load(cache / f"{it['id']}_{b}.npz")["a"] > 0
        clear[k] &= grid.mask
    count = clear.sum(0).astype("int16")

    def stack_of(band):
        st = np.full((n, h, w), np.inf, "float32")
        for k, it in enumerate(items):
            a = np.load(cache / f"{it['id']}_{band}.npz")["a"]
            scale, offset = reflectance_params(it)
            st[k][clear[k]] = a[clear[k]] * scale + offset
        return st

    bands = {b: masked_percentile(stack_of(b), count, 0.5) for b in BANDS}

    red, nir = stack_of("red"), stack_of("nir")
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = (nir - red) / (nir + red)
    ndvi[~clear | ~np.isfinite(ndvi)] = np.inf
    nvalid = np.isfinite(ndvi).sum(0)
    p10, p90 = masked_percentile(ndvi, nvalid, 0.1), masked_percentile(ndvi, nvalid, 0.9)

    series = []
    for k, it in enumerate(items):
        m = clear[k]
        vals = ndvi[k][m & np.isfinite(ndvi[k])]
        series.append(dict(
            date=it["properties"]["datetime"][:10], id=it["id"],
            clear_fraction=round(float(m[grid.mask].mean()), 3),
            ndvi_median=round(float(np.median(vals)), 4) if vals.size else None))

    scenes = [dict(
        id=it["id"], datetime=it["properties"]["datetime"], platform=it["properties"].get("platform"),
        cloud_cover_tile=round(it["properties"].get("eo:cloud_cover", -1), 2),
        clear_fraction_aoi=round(f, 3),
        processing_baseline=it["properties"].get("s2:processing_baseline"),
        boa_offset_applied=it["properties"].get("earthsearch:boa_offset_applied", False),
        item_url=next((l["href"] for l in it.get("links", []) if l["rel"] == "self"), None),
    ) for f, it in chosen]

    return dict(period=period, bands=bands, ndvi_p10=p10, ndvi_p90=p90, count=count,
                series=sorted(series, key=lambda s: s["date"]), scenes=scenes,
                n_candidates=n_candidates)


def scenes_fingerprint(scenes: list[dict]) -> str:
    return hashlib.sha256(json.dumps([s["id"] for s in scenes]).encode()).hexdigest()[:16]
