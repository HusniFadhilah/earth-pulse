from __future__ import annotations

import numpy as np
from rasterio.enums import Resampling
from scipy import ndimage
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold

from . import landsat
from .classify import block_ids, homogeneous, sample_indices, worldcover_tiles
from .composite import grid_key, read_on_grid
from .config import CLASSES, WORLDCOVER_MAP, WORLDCOVER_URL
from .export import WebMapper, class_colormap, quantise, write_cog
from .ext_common import load_context, write_json
from .grid import make_grid
from .metrics import classification_report

PERIODS = {"1997": [1995, 1996, 1997, 1998, 1999], "2005": [2004, 2005, 2006], "2015": [2014, 2015, 2016],
           "2021": [2021], "2026": [2025, 2026]}


def _features(comp: dict, mask: np.ndarray):
    b = comp["bands"]
    with np.errstate(invalid="ignore", divide="ignore"):
        nd = lambda x, y: (x - y) / (x + y)
        layers = [b[n] for n in landsat.BANDS] + [nd(b["nir08"], b["red"]), nd(b["green"], b["swir16"]),
                                                  nd(b["swir16"], b["nir08"])]
    valid = mask & (comp["count"] > 0)
    for lyr in layers:
        valid &= np.isfinite(lyr)
    return np.stack([lyr[valid] for lyr in layers], 1).astype("float32"), valid


def run(log=print) -> dict:
    ctx = load_context()
    grid = make_grid(ctx.aoi, 30.0)
    px = grid.pixel_area_ha
    out = ctx.out / "landsat"
    web = WebMapper(grid, out / "web")
    comps = {k: landsat.composite(ctx.aoi.bounds, v, grid, ctx.cache, log=log) for k, v in PERIODS.items()}

    wc = np.zeros(grid.shape, "uint8")
    for tile in worldcover_tiles(ctx.aoi.bounds):
        raw = read_on_grid(WORLDCOVER_URL.format(tile=tile), grid, Resampling.mode,
                           ctx.cache / grid_key(grid) / f"worldcover_mode_{tile}.npz")
        for src, dst in WORLDCOVER_MAP.items():
            wc[raw == src] = dst

    X, valid = _features(comps["2021"], grid.mask)
    y = wc[valid]
    trainable = np.where(homogeneous(wc)[valid], y, 0)
    blocks = block_ids(grid, 2000)[valid]
    present = np.array([c for c in CLASSES if (trainable == c).sum() >= 30])
    trainable = np.where(np.isin(trainable, present), trainable, 0)
    pool = np.flatnonzero(np.isin(y, present))
    rng = np.random.default_rng(42)
    make = lambda: RandomForestClassifier(n_estimators=120, min_samples_leaf=3, class_weight="balanced_subsample",
                                          n_jobs=-1, random_state=42)
    oof = np.zeros(len(pool), "uint8")
    for _, te in GroupKFold(5).split(pool, groups=blocks[pool]):
        held = np.unique(blocks[pool[te]])
        idx = sample_indices(np.where(np.isin(blocks, held), 0, trainable), 3000, rng)
        oof[te] = make().fit(X[idx], y[idx]).predict(X[pool[te]])
    report = classification_report(y[pool], oof, present)
    log(f"  Landsat spatial CV: OA {report['overall_accuracy']:.3f} mIoU {report['mean_iou']:.3f}")
    idx = sample_indices(trainable, 3000, rng)
    model = make().fit(X[idx], y[idx])

    maps = {}
    for k, comp in comps.items():
        Xk, vk = _features(comp, grid.mask)
        cls = np.zeros(grid.shape, "uint8")
        if len(Xk):
            cls[vk] = model.predict(Xk)
        maps[k] = cls

    aoi_px = int(grid.mask.sum())
    usable = [k for k in comps if (maps[k] > 0).sum() / aoi_px >= 0.7]
    common = np.logical_and.reduce([maps[k] > 0 for k in usable]) & grid.mask
    periods, layers = [], {}
    colors = {c: v[3] for c, v in CLASSES.items()}
    for k, comp in comps.items():
        cls, lst = maps[k], np.where(grid.mask, comp["lst"], np.nan)
        cm = common if k in usable else (cls > 0)
        by_class = {}
        for c in (1, 2, 4, 5):
            v = lst[(cls == c) & np.isfinite(lst)]
            by_class[CLASSES[c][0]] = round(float(np.median(v)), 2) if v.size else None
        b = comp["bands"]
        with np.errstate(invalid="ignore", divide="ignore"):
            ndvi = (b["nir08"] - b["red"]) / (b["nir08"] + b["red"])
        ndvi = np.where(grid.mask, ndvi, np.nan)
        v = lst[np.isfinite(lst)]
        periods.append(dict(
            label=k, years=PERIODS[k], platforms=comp["platforms"], scenes=len(comp["scenes"]),
            scene_ids=[s["id"] for s in comp["scenes"]], observed_pct=round(float((cls > 0).sum() / aoi_px * 100), 1),
            comparable=k in usable,
            areas_ha={str(c): round(float(((cls == c) & cm).sum() * px), 1) for c in CLASSES},
            median_ndvi=round(float(np.nanmedian(ndvi)), 3),
            lst_median_c=round(float(np.median(v)), 2) if v.size else None, lst_by_class_c=by_class,
            built_minus_trees_c=round(by_class["built"] - by_class["trees"], 2)
            if by_class["built"] is not None and by_class["trees"] is not None else None))
        layers[k] = dict(truecolor=web.rgb(f"ls_true_{k}", b["red"], b["green"], b["blue"]),
                         landcover=web.categorical(f"ls_lc_{k}", cls, colors),
                         lst=web.continuous(f"ls_lst_{k}", lst, 24, 44, "inferno"))
        write_cog(out / "rasters" / f"landsat_landcover_{k}.tif", cls, grid, 0,
                  dict(source="Landsat C2 L2 (USGS)", resolution_m=30), class_colormap())
        write_cog(out / "rasters" / f"landsat_lst_{k}.tif", quantise(lst, 100, "int16", -32768), grid, -32768,
                  dict(units="deg C = stored * 0.01, surface (not air) temperature"), scale=0.01)

    summary = dict(source="Landsat Collection 2 Level-2 (USGS, via Microsoft Planetary Computer)", resolution_m=30,
                   periods=periods, layers=layers, corners=web.corners, common_ha=round(float(common.sum() * px), 1),
                   validation=dict(reference="ESA WorldCover 2021 (30 m mode), pseudo-labels", report=report),
                   caveats=["Model trained on 2021 only; older sensors (TM/ETM+) are harmonised to OLI but residual "
                            "differences and fewer clear scenes affect early years.",
                            "Land surface temperature is a satellite-overpass (morning) surface value, not air temperature."])
    write_json(out / "landsat.json", summary)
    return summary
