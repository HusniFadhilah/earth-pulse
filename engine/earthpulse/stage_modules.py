"""Heat, Water, Urban, Green, Agriculture and Coast modules, derived from the pilot, radar and Landsat results."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.warp import reproject
from scipy import ndimage
from shapely.geometry import mapping, shape

from . import modules, radar, sources
from . import change
from .change import sieve_mask
from .composite import grid_key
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


def _published_gain(ctx) -> np.ndarray:
    """The persistent built-up gain polygons that Change Pulse publishes, back on the 10 m grid."""
    features = json.loads((ctx.run / "vectors/builtup_gain.geojson").read_text())["features"]
    return rasterize([(mapping(to_crs(shape(f["geometry"]), ctx.grid.crs)), 1) for f in features],
                     out_shape=ctx.grid.shape, transform=ctx.grid.transform, fill=0, dtype="uint8").astype(bool)


def urban(ctx, out, log):
    grid, px = ctx.grid, ctx.grid.pixel_area_ha
    web = WebMapper(grid, out / "web")
    years = [p.label for p in ctx.cfg.periods]
    lc = {y: ctx.landcover(y) for y in years}
    common = grid.mask & np.logical_and.reduce([lc[y] > 0 for y in years])
    gain = _published_gain(ctx) & common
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


def _ha(mask, px) -> float:
    return round(float(mask.sum() * px), 1)


def green(ctx, out, log):
    grid, px = ctx.grid, ctx.grid.pixel_area_ha
    web = WebMapper(grid, out / "web")
    years = [p.label for p in ctx.cfg.periods]
    lc = {y: ctx.landcover(y) for y in years}
    common = grid.mask & np.logical_and.reduce([lc[y] > 0 for y in years])
    last = years[-1]
    cover = np.isin(lc[last], [2, 3]) & common
    built = (lc[last] == 5) & common
    patches, near, far = modules.green_access(cover, built, ctx.cfg.resolution, int(round(0.5 / px)), 300)

    # same persistence rule as the published Change Pulse figure for tree loss
    preds = []
    for y in years:
        with rasterio.open(ctx.run / "rasters" / f"confidence_{y}.tif") as src:
            conf = src.read(1) * src.scales[0]
        preds.append(dict(cls=np.where(lc[y] == 0, 0, np.where(lc[y] == 2, 1, 9)).astype("uint8"), confidence=conf))
    loss = change.persistent_gain(preds, 9, ctx.cfg.confident_threshold, ctx.cfg.min_change_patch_px) & common

    # totals come from the pipeline (full-precision confidence); the stored rasters only support shares
    published = ctx.summary()
    tree_loss = {d["name"]: d["tree_loss_ha"] for d in published["districts"]}
    access = np.zeros(grid.shape, "uint8")
    access[patches] = 1
    access[near] = 2
    access[far] = 3
    ids, names = _districts(grid)
    rows = []
    for i, name in enumerate(names, 1):
        m = common & (ids == i)
        if not m.any():
            continue
        rows.append(dict(name=name, green_pct=_share(cover, m), tree_pct=_share(lc[last] == 2, m),
                         near_pct=_share(near, built & m), far_ha=_ha(far & m, px), tree_loss_ha=round(tree_loss[name], 1)))
    rows.sort(key=lambda r: -r["far_ha"])
    log(f"  green: {_share(near, built)}% of built-up within 300 m, far {_ha(far, px)} ha")
    return dict(years=years, last=last, min_patch_ha=0.5, distance_m=300, near_pct=_share(near, built),
                far_ha=_ha(far, px), tree_loss_ha=published["change"]["persistent_tree_loss_ha"],
                loss_to_pct={str(c): _share(lc[last] == c, loss) for c in CLASSES if c != 2},
                layer=web.categorical("green_access", access, {1: "#008300", 2: "#3b4a5c", 3: "#d55181"}),
                corners=web.corners, districts=rows)


def _vh_series(ctx, start: str, end: str, log):
    """Every VH scene of the pilot orbit in the window, in dB, lightly despeckled."""
    meta = json.loads((ctx.out / "radar/radar.json").read_text())
    orbit = tuple(meta["orbit"])
    items = [i for i in sources.search(radar.COLLECTION, ctx.aoi.bounds, start, end)
             if "vh" in i["assets"] and radar.orbit_of(i) == orbit]
    items.sort(key=lambda i: i["properties"]["datetime"])
    cache = ctx.cache / grid_key(ctx.grid) / "s1"

    def fetch(item):
        a = sources.read(radar.COLLECTION, item["assets"]["vh"]["href"], ctx.grid, Resampling.average,
                         cache / f"{item['id']}_vh.npz", src_nodata=radar.NODATA)
        db = radar.to_db(a)
        smooth = ndimage.median_filter(np.nan_to_num(db, nan=0.0), 3)
        return np.where(np.isfinite(db), smooth, np.nan).astype("float32")

    with ThreadPoolExecutor(4) as ex:
        stack = np.stack(list(ex.map(fetch, items)))
    dates = [i["properties"]["datetime"][:10] for i in items]
    log(f"  agriculture: {len(items)} radar scenes {dates[0]}..{dates[-1]}")
    return stack, dates, [i["id"] for i in items]


PADDY_RULES = ((-19, 6), (-18, 6), (-20, 6), (-19, 8))  # the first is shown; the others give the range


def agriculture(ctx, out, log):
    grid, px = ctx.grid, ctx.grid.pixel_area_ha
    web = WebMapper(grid, out / "web")
    years = [p.label for p in ctx.cfg.periods]
    lc = {y: ctx.landcover(y) for y in years}
    common = grid.mask & np.logical_and.reduce([lc[y] > 0 for y in years])
    last = years[-1]
    start, end = "2025-11-01", "2026-10-31"
    stack, dates, ids_used = _vh_series(ctx, start, end, log)
    days = np.array([(date.fromisoformat(d) - date.fromisoformat(dates[0])).days for d in dates])
    # ponds and open water (water in any optical map) and built-up land are not counted as fields
    eligible = common & ~np.logical_or.reduce([lc[y] == 1 for y in years]) & (lc[last] != 5)

    def detect(flood, rise):
        n = modules.paddy_cycles(stack, days, flood, rise)
        # opening drops one- or two-pixel strips (canals, river banks, road edges); fields are compact
        m = sieve_mask(ndimage.binary_opening((n > 0) & eligible, structure=np.ones((3, 3), bool)), 20)
        return m, np.where(m, np.minimum(n, 3), 0).astype("uint8")

    paddy, cycles = detect(*PADDY_RULES[0])
    sensitivity = [dict(flood_db=f, rise_db=r, ha=_ha(detect(f, r)[0], px)) for f, r in PADDY_RULES]

    # cropland among the same persistent built-up gain patches the Urban module uses
    converted = _published_gain(ctx) & common & (lc[years[1]] == 4)
    ids, names = _districts(grid)
    rows = []
    for i, name in enumerate(names, 1):
        m = common & (ids == i)
        if not m.any():
            continue
        rows.append(dict(name=name, paddy_ha=_ha(paddy & m, px), one_ha=_ha((cycles == 1) & m, px),
                         multi_ha=_ha((cycles >= 2) & m, px), to_built_ha=_ha(converted & m, px)))
    rows.sort(key=lambda r: -r["paddy_ha"])
    log(f"  agriculture: paddy candidates {_ha(paddy, px)} ha {sensitivity}")
    return dict(window=dict(start=start, end=end, scenes=len(dates), dates=dates, scene_ids=ids_used),
                rule=dict(flood_db=PADDY_RULES[0][0], rise_db=PADDY_RULES[0][1], rise_days=[20, 100], gap_days=90),
                paddy_ha=_ha(paddy, px), sensitivity=sensitivity,
                by_cycles={str(n): _ha(cycles == n, px) for n in (1, 2, 3)},
                cropland_class_pct=_share(lc[last] == 4, paddy), cropland_to_built_ha=_ha(converted, px),
                districts=rows, layer=web.categorical("agri_paddy", cycles, {1: "#c98500", 2: "#199e70", 3: "#3987e5"}),
                corners=web.corners)


COASTAL = ("Tugu", "Semarang Barat", "Semarang Utara", "Genuk")


def coast(ctx, out, log):
    grid = make_grid(ctx.aoi, 30.0)
    px = grid.pixel_area_ha
    web = WebMapper(grid, out / "web")
    periods = [p["label"] for p in json.loads((ctx.out / "landsat/landsat.json").read_text())["periods"]]
    water = {}
    for k in periods:
        with rasterio.open(ctx.out / "landsat/rasters" / f"landsat_landcover_{k}.tif") as src:
            water[k] = src.read(1)
    ids, names = _districts(grid)
    zone = np.isin(ids, [i for i, n in enumerate(names, 1) if n in COASTAL])
    zone &= np.logical_and.reduce([water[k] > 0 for k in periods])
    water = {k: (v == 1) & zone for k, v in water.items()}
    early, late = periods[:2], periods[-2:]
    to_water = sieve_mask(modules.persistent_shift(water[early[0]], water[early[1]], water[late[0]], water[late[1]]) & zone, 5)
    to_land = sieve_mask(water[early[0]] & water[early[1]] & ~water[late[0]] & ~water[late[1]] & zone, 5)

    layer = np.zeros(grid.shape, "uint8")
    layer[water[periods[-1]]] = 3
    layer[to_water] = 1
    layer[to_land] = 2
    rows = [dict(name=n, **{f"water_{k}_ha": _ha(water[k] & (ids == i), px) for k in (periods[0], periods[-1])},
                 to_water_ha=_ha(to_water & (ids == i), px), to_land_ha=_ha(to_land & (ids == i), px))
            for i, n in enumerate(names, 1) if n in COASTAL]
    rows.sort(key=lambda r: -r["to_water_ha"])
    log(f"  coast: to water {_ha(to_water, px)} ha, to land {_ha(to_land, px)} ha")
    return dict(periods=periods, early=early, late=late, zone=list(COASTAL), to_water_ha=_ha(to_water, px),
                to_land_ha=_ha(to_land, px), yearly=[dict(label=k, water_ha=_ha(water[k], px)) for k in periods],
                layer=web.categorical("coast_change", layer, {1: "#d55181", 2: "#c98500", 3: "#2a78d6"}),
                corners=web.corners, districts=rows)


def run(log=print) -> dict:
    ctx = load_context()
    out = ctx.out / "modules"
    result = {}
    for name, fn in (("heat", heat), ("water", water), ("urban", urban), ("green", green),
                     ("agriculture", agriculture), ("coast", coast)):
        result[name] = fn(ctx, out, log)
        write_json(out / f"{name}.json", result[name])
    return result
