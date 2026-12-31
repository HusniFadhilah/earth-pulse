from __future__ import annotations

import numpy as np

from . import radar
from .classify import pseudo_labels
from .config import CLASSES, dry_season
from .ext_common import load_context, write_json
from .export import WebMapper, quantise, write_cog


def run(log=print) -> dict:
    ctx = load_context()
    grid, px = ctx.grid, ctx.grid.pixel_area_ha
    out = ctx.out / "radar"
    web = WebMapper(grid, out / "web")
    labels = [p.label for p in ctx.cfg.periods]
    comps, orbit = {}, None
    for y in labels:
        p = dry_season(int(y))
        comps[y] = radar.composite(ctx.aoi.bounds, p.start, p.end, grid, ctx.cache, orbit, log=log)
        orbit = orbit or comps[y]["orbit"]
    wet = radar.composite(ctx.aoi.bounds, f"{labels[-1]}-01-01", f"{labels[-1]}-03-31", grid, ctx.cache, orbit, log=log)

    db = {y: {p: radar.to_db(comps[y][p]) for p in ("vv", "vh")} for y in labels}
    # one threshold for every date, tuned once against WorldCover water on the 2021 composite
    ref = pseudo_labels(grid, ctx.aoi.bounds, ctx.cache)
    threshold = radar.calibrate_threshold(db[ctx.cfg.training_period]["vh"], ref == 1, grid.mask & (ref > 0))
    water = {y: radar.water_mask(db[y]["vh"], threshold) & grid.mask for y in labels}
    wet_water = radar.water_mask(radar.to_db(wet["vh"]), threshold) & grid.mask
    observed = np.logical_and.reduce([np.isfinite(db[y]["vh"]) for y in labels]) & grid.mask

    periods, layers = [], {}
    for y in labels:
        vv, vh = np.where(grid.mask, db[y]["vv"], np.nan), np.where(grid.mask, db[y]["vh"], np.nan)
        lc = ctx.landcover(y) == 1
        m = observed & (ctx.landcover(y) > 0)
        inter, union = (water[y] & lc & m).sum(), ((water[y] | lc) & m).sum()
        periods.append(dict(label=y, scenes=len(comps[y]["scenes"]), scene_ids=[s["id"] for s in comps[y]["scenes"]],
                            water_ha=round(float((water[y] & observed).sum() * px), 1),
                            optical_water_ha=round(float((lc & m).sum() * px), 1),
                            radar_optical_water_iou=round(float(inter / union), 3) if union else None,
                            median_vh_db=round(float(np.nanmedian(vh)), 2),
                            median_vv_db=round(float(np.nanmedian(vv)), 2)))
        rgb = lambda a, lo, hi: np.clip((a - lo) / (hi - lo), 0, 1)
        stack = np.dstack([rgb(np.nan_to_num(vv, nan=-30), -18, 2), rgb(np.nan_to_num(vh, nan=-35), -25, -5),
                           rgb(np.nan_to_num(vv - vh, nan=0), 2, 14)])
        rgba = np.dstack([(stack * 255).astype("uint8"), np.where(np.isfinite(vh), 255, 0).astype("uint8")])
        layers[y] = dict(composite=web.save(f"s1_rgb_{y}", rgba, lossy=True),
                         vh=web.continuous(f"s1_vh_{y}", vh, -26, -6, "gray"),
                         water=web.categorical(f"s1_water_{y}", water[y].astype("uint8"), {1: CLASSES[1][3]}))
        write_cog(out / "rasters" / f"s1_vh_db_{y}.tif", quantise(vh, 100, "int16", -32768), grid, -32768,
                  dict(units="dB = stored * 0.01", source="Sentinel-1 RTC (Copernicus), gamma0 median"), scale=0.01)

    first, last = labels[0], labels[-1]
    ratio = np.where(observed, db[last]["vh"] - db[first]["vh"], np.nan)
    flooded = wet_water & ~water[last] & observed
    layers["change"] = dict(
        log_ratio=web.continuous("s1_logratio", ratio, -6, 6, "RdBu_r"),
        wet_only_water=web.categorical("s1_wet_only_water", flooded.astype("uint8"), {1: "#00e5ff"}))
    summary = dict(
        source="Sentinel-1 RTC gamma0 (Microsoft Planetary Computer)", orbit=list(orbit), threshold_vh_db=round(threshold, 2),
        threshold_rule=f"maximum IoU with ESA WorldCover water on the {ctx.cfg.training_period} composite (calibration, not validation)",
        periods=periods, layers=layers, corners=web.corners,
        change=dict(t1=first, t2=last,
                    backscatter_increase_ha=round(float((ratio > 3).sum() * px), 1),
                    backscatter_decrease_ha=round(float((ratio < -3).sum() * px), 1)),
        wet_season=dict(start=f"{last}-01-01", end=f"{last}-03-31", scenes=len(wet["scenes"]),
                        water_ha=round(float((wet_water & observed).sum() * px), 1),
                        wet_only_water_ha=round(float(flooded.sum() * px), 1)),
        caveats=["Water is mapped from low VH backscatter; smooth surfaces such as runways can look like water.",
                 "Wet-only water is a candidate inundation signal and includes flooded rice fields; it is not a verified flood map."])
    write_json(out / "radar.json", summary)
    return summary
