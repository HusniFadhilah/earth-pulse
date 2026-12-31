"""Heat, Water and Urban modules, derived from the pilot, radar and Landsat results."""
from __future__ import annotations

import json

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.warp import reproject
from shapely.geometry import mapping, shape

from . import modules, radar
from .config import CLASSES
from .export import WebMapper
from .ext_common import ROOT, load_context, write_json
from .grid import make_grid, to_crs
from .stage_futures import terrain

EXPANSION = {1: ("infill", "#3987e5"), 2: ("edge", "#c98500"), 3: ("outlying", "#d55181")}


def _districts(grid):
    """District id raster (0 = outside every district) and names."""
    features = json.loads((ROOT / "data/aoi/kecamatan.geojson").read_text())["features"]
    names = [f["properties"]["name"] for f in features]
    shapes = [(mapping(to_crs(shape(f["geometry"]), grid.crs)), i) for i, f in enumerate(features, 1)]
    ids = rasterize(shapes, out_shape=grid.shape, transform=grid.transform, fill=0, dtype="uint8")
    return np.where(grid.mask, ids, 0), names


def _average(arr, src, dst):
    out = np.zeros(dst.shape, "float32")
    reproject(arr.astype("float32"), out, src_transform=src.transform, src_crs=src.crs.to_wkt(),
              dst_transform=dst.transform, dst_crs=dst.crs.to_wkt(), resampling=Resampling.average)
    return out


def _scaled(path):
    with rasterio.open(path) as s:
        a = s.read(1).astype("float32")
        return np.where(a == s.nodata, np.nan, a * 0.01)


def _share(mask, within) -> float | None:
    n = within.sum()
    return round(float((mask & within).sum() / n * 100), 1) if n else None


def heat(ctx, out, log):
    grid = make_grid(ctx.aoi, 30.0)
    px = grid.pixel_area_ha
    web = WebMapper(grid, out / "web")
    periods = json.loads((ctx.out / "landsat/landsat.json").read_text())["periods"]
    labels = [p["label"] for p in periods]
    lst = {k: _scaled(ctx.out / "landsat/rasters" / f"landsat_lst_{k}.tif") for k in labels}

    last_year = ctx.cfg.periods[-1].label
    lc = ctx.landcover(last_year)
    water = _average(lc == 1, ctx.grid, grid)
    trees = _average(lc == 2, ctx.grid, grid)
    built = _average(lc == 5, ctx.grid, grid)
    elevation = _average(terrain(ctx)[0], ctx.grid, grid)
    anomaly, hot, persistent, common = modules.heat_stats(lst, grid.mask & (water < 0.5))

    last = labels[-1]
    ids, names = _districts(grid)
    rows = []
    for i, name in enumerate(names, 1):
        m = common & (ids == i)
        if not m.any():
            continue
        rows.append(dict(name=name, anomaly_first_c=round(float(np.median(anomaly[labels[0]][m])), 2),
                         anomaly_last_c=round(float(np.median(anomaly[last][m])), 2),
                         hot_ha=round(float((hot[last] & m).sum() * px), 1),
                         persistent_ha=round(float((persistent & m).sum() * px), 1),
                         tree_pct=round(float(trees[m].mean() * 100), 1),
                         built_pct=round(float(built[m].mean() * 100), 1),
                         elevation_m=round(float(np.median(elevation[m])), 0)))
    rows.sort(key=lambda r: -r["anomaly_last_c"])

    # tree cover against temperature, lowland only, so that the cooler hills do not drive the pattern
    low = common & (elevation < 50)
    bins = []
    for lo, hi in ((0, 0.1), (0.1, 0.25), (0.25, 0.5), (0.5, 1.01)):
        m = low & (trees >= lo) & (trees < hi)
        if m.sum() >= 100:
            bins.append(dict(tree_from_pct=int(lo * 100), tree_to_pct=min(int(hi * 100), 100),
                             lst_median_c=round(float(np.median(lst[last][m])), 2), ha=round(float(m.sum() * px), 1)))

    layers = {f"anomaly_{k}": web.continuous(f"heat_anomaly_{k}", anomaly[k], -6, 6, "RdBu_r") for k in labels}
    layers["persistent"] = web.categorical("heat_persistent", persistent.astype("uint8"), {1: "#e66767"})
    log(f"  heat: {float(persistent.sum() * px):.0f} ha persistent hotspot, {len(rows)} districts")
    return dict(periods=labels, last=last, layers=layers, corners=web.corners, districts=rows, tree_bins=bins,
                lowland_max_m=50, persistent_ha=round(float(persistent.sum() * px), 1),
                persistent_min_periods=4, observed_ha=round(float(common.sum() * px), 1))


def water(ctx, out, log):
    grid, px = ctx.grid, ctx.grid.pixel_area_ha
    web = WebMapper(grid, out / "web")
    meta = json.loads((ctx.out / "radar/radar.json").read_text())
    years = [p.label for p in ctx.cfg.periods]
    vh = {y: _scaled(ctx.out / "radar/rasters" / f"s1_vh_db_{y}.tif") for y in years}
    lc = {y: ctx.landcover(y) for y in years}
    observed = grid.mask & np.logical_and.reduce([np.isfinite(vh[y]) & (lc[y] > 0) for y in years])
    optical = {y: (lc[y] == 1) & observed for y in years}
    sar = {y: radar.water_mask(vh[y], meta["threshold_vh_db"]) & observed for y in years}
    w = modules.water_classes(optical, sar, observed)
    ha = lambda m: round(float(m.sum() * px), 1)

    persistence = np.zeros(grid.shape, "uint8")
    persistence[w["intermittent"]] = 2
    persistence[w["permanent"]] = 1
    change = np.zeros(grid.shape, "uint8")
    change[w["new"]] = 1
    change[w["lost"]] = 2
    layers = dict(persistence=web.categorical("water_persistence", persistence, {1: "#2a78d6", 2: "#199e9e"}),
                  change=web.categorical("water_change", change, {1: "#3987e5", 2: "#d95926"}))

    ids, names = _districts(grid)
    rows = [dict(name=n, permanent_ha=ha(w["permanent"] & (ids == i)), intermittent_ha=ha(w["intermittent"] & (ids == i)),
                 new_ha=ha(w["new"] & (ids == i)), lost_ha=ha(w["lost"] & (ids == i))) for i, n in enumerate(names, 1)]
    rows.sort(key=lambda r: -(r["permanent_ha"] + r["intermittent_ha"]))
    yearly = [dict(label=y, optical_ha=ha(optical[y]), radar_ha=ha(sar[y]), both_ha=ha(w["both"][y])) for y in years]
    log(f"  water: permanent {ha(w['permanent'])} ha, new {ha(w['new'])} ha, lost {ha(w['lost'])} ha")
    return dict(years=years, yearly=yearly, layers=layers, corners=web.corners, districts=rows,
                permanent_ha=ha(w["permanent"]), intermittent_ha=ha(w["intermittent"]), new_ha=ha(w["new"]),
                lost_ha=ha(w["lost"]), wet_season=meta["wet_season"],
                wet_only_layer=meta["layers"]["change"]["wet_only_water"], wet_only_corners=meta["corners"])


def urban(ctx, out, log):
    grid, px = ctx.grid, ctx.grid.pixel_area_ha
    web = WebMapper(grid, out / "web")
    years = [p.label for p in ctx.cfg.periods]
    lc = {y: ctx.landcover(y) for y in years}
    common = grid.mask & np.logical_and.reduce([lc[y] > 0 for y in years])
    # the same persistent built-up gain polygons that Change Pulse publishes
    gain_fc = json.loads((ctx.run / "vectors/builtup_gain.geojson").read_text())["features"]
    gain = rasterize([(mapping(to_crs(shape(f["geometry"]), grid.crs)), 1) for f in gain_fc],
                     out_shape=grid.shape, transform=grid.transform, fill=0, dtype="uint8").astype(bool) & common
    old = (lc[years[0]] == 5) & (lc[years[1]] == 5) & common
    types = modules.expansion_types(gain, old)
    ha = lambda m: round(float(m.sum() * px), 1)

    layer = np.zeros(grid.shape, "uint8")
    layer[old] = 4
    for code in EXPANSION:
        layer[types == code] = code
    colors = {code: color for code, (_, color) in EXPANSION.items()} | {4: "#3b4a5c"}

    ids, names = _districts(grid)
    last = years[-1]
    rows = []
    for i, name in enumerate(names, 1):
        m = common & (ids == i)
        if not m.any():
            continue
        rows.append(dict(name=name, built_pct=_share(lc[last] == 5, m), green_pct=_share(np.isin(lc[last], [2, 3]), m),
                         gain_ha=ha(gain & m), **{f"{k}_ha": ha((types == code) & m) for code, (k, _) in EXPANSION.items()}))
    rows.sort(key=lambda r: -r["gain_ha"])
    by_type = {k: ha(types == code) for code, (k, _) in EXPANSION.items()}
    sources = {str(c): ha(gain & (lc[years[1]] == c)) for c in CLASSES if c != 5}
    log(f"  urban: persistent gain {ha(gain)} ha {by_type}")
    return dict(years=years, gain_ha=ha(gain), by_type=by_type, sources_ha=sources, source_year=years[1],
                built_share=[dict(label=y, pct=_share(lc[y] == 5, common)) for y in years],
                layer=web.categorical("urban_expansion", layer, colors), corners=web.corners, districts=rows,
                colors={k: color for k, color in EXPANSION.values()})


def run(log=print) -> dict:
    ctx = load_context()
    out = ctx.out / "modules"
    result = {}
    for name, fn in (("heat", heat), ("water", water), ("urban", urban)):
        result[name] = fn(ctx, out, log)
        write_json(out / f"{name}.json", result[name])
    return result
