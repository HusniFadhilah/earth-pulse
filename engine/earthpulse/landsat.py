"""Landsat Collection 2 Level-2: long-record dry-season composites and land surface temperature."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from rasterio.enums import Resampling

from . import sources
from .composite import grid_key, masked_percentile
from .grid import Grid

COLLECTION = "landsat-c2-l2"
BANDS = ("blue", "green", "red", "nir08", "swir16", "swir22")
# QA_PIXEL bits: fill, dilated cloud, cirrus, cloud, cloud shadow, snow
QA_BAD = sum(1 << b for b in (0, 1, 2, 3, 4, 5))
# Roy et al. (2016), surface reflectance: OLI = slope * TM/ETM+ + intercept
ETM_TO_OLI = {"blue": (0.8474, 0.0003), "green": (0.8483, 0.0088), "red": (0.9047, 0.0061),
              "nir08": (0.8462, 0.0412), "swir16": (0.8937, 0.0254), "swir22": (0.9071, 0.0172)}


def clear_mask(qa: np.ndarray) -> np.ndarray:
    return (qa != 0) & ((qa.astype("uint16") & QA_BAD) == 0)


def reflectance(dn: np.ndarray) -> np.ndarray:
    return dn.astype("float32") * 2.75e-5 - 0.2


def surface_temperature_c(dn: np.ndarray) -> np.ndarray:
    return dn.astype("float32") * 0.00341802 + 149.0 - 273.15


def composite(bbox, years: list[int], grid: Grid, cache: Path, max_scenes: int = 16, log=print) -> dict:
    """Median of clear June-October observations over one or more years."""
    cache = cache / grid_key(grid) / "landsat"
    items = []
    for y in years:
        items += sources.search(COLLECTION, bbox, f"{y}-06-01", f"{y}-10-31",
                                {"platform": {"in": ["landsat-5", "landsat-7", "landsat-8", "landsat-9"]},
                                 "eo:cloud_cover": {"lt": 70}})
    if not items:
        raise RuntimeError(f"No Landsat scenes for {years}")

    def qa_of(item):
        qa = sources.read(COLLECTION, item["assets"]["qa_pixel"]["href"], grid, Resampling.nearest,
                          cache / f"{item['id']}_qa.npz", src_nodata=1)
        return float(clear_mask(qa)[grid.mask].mean()), item

    with ThreadPoolExecutor(6) as ex:
        scored = sorted(ex.map(qa_of, items), key=lambda s: (-s[0], s[1]["id"]))
    chosen = [(f, i) for f, i in scored if f >= 0.15][:max_scenes]
    if not chosen:
        raise RuntimeError(f"No clear Landsat observations for {years}")

    def thermal(item):
        return "lwir11" if "lwir11" in item["assets"] else "lwir" if "lwir" in item["assets"] else None

    def fetch(job):
        item, band = job
        rs = Resampling.bilinear
        return sources.read(COLLECTION, item["assets"][band]["href"], grid, rs, cache / f"{item['id']}_{band}.npz")

    jobs = [(i, b) for _, i in chosen for b in BANDS] + [(i, thermal(i)) for _, i in chosen if thermal(i)]
    with ThreadPoolExecutor(6) as ex:
        arrays = dict(zip([(i["id"], b) for i, b in jobs], ex.map(fetch, jobs)))

    clears = []
    for _, it in chosen:
        qa = np.load(cache / f"{it['id']}_qa.npz")["a"]
        clear = clear_mask(qa) & grid.mask
        for b in BANDS:
            clear &= arrays[(it["id"], b)] > 0
        clears.append(clear)
    count = np.sum(clears, axis=0).astype("int16")

    def median_of(values, masks):
        stack = np.stack([np.where(m, v, np.inf) for v, m in zip(values, masks)]).astype("float32")
        return masked_percentile(stack, np.sum(masks, axis=0), 0.5)

    bands = {}
    for b in BANDS:
        values = []
        for _, it in chosen:
            v = reflectance(arrays[(it["id"], b)])
            if it["properties"]["platform"] in ("landsat-5", "landsat-7"):
                slope, icpt = ETM_TO_OLI[b]
                v = slope * v + icpt
            values.append(v)
        bands[b] = median_of(values, clears)
    tv, tm = [], []
    for (_, it), clear in zip(chosen, clears):
        key = (it["id"], thermal(it))
        if key in arrays:
            tv.append(surface_temperature_c(arrays[key]))
            tm.append(clear & (arrays[key] > 0))
    lst = median_of(tv, tm) if tv else np.full(grid.shape, np.nan, "float32")
    platforms = sorted({i["properties"]["platform"] for _, i in chosen})
    log(f"[Landsat {years}] {len(items)} candidates, using {len(chosen)} from {platforms}")
    return dict(bands=bands, lst=lst, count=count, platforms=platforms, n_candidates=len(items),
                scenes=[dict(id=i["id"], datetime=i["properties"]["datetime"],
                             platform=i["properties"]["platform"], clear_fraction_aoi=round(f, 3))
                        for f, i in chosen])
