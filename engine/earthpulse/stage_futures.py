from __future__ import annotations

import numpy as np
from rasterio.enums import Resampling
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

from . import futures, sources
from .composite import grid_key
from .config import CLASSES
from .export import WebMapper, write_cog
from .ext_common import load_context, write_json

DEM = "cop-dem-glo-30"


def terrain(ctx) -> tuple[np.ndarray, np.ndarray]:
    grid = ctx.grid
    elevation = np.full(grid.shape, -32767.0, "float32")
    for item in sources.search(DEM, ctx.aoi.bounds, "2000-01-01", "2035-12-31"):
        part = sources.read(DEM, item["assets"]["data"]["href"], grid, Resampling.bilinear,
                            ctx.cache / grid_key(grid) / "dem" / f"{item['id']}.npz", src_nodata=-32767)
        fill = (elevation <= -32000) & (part > -32000)
        elevation[fill] = part[fill]
    elevation[elevation <= -32000] = 0
    gy, gx = np.gradient(elevation, grid.res)
    return elevation, (np.hypot(gx, gy) * 100).astype("float32")


def run(log=print) -> dict:
    ctx = load_context()
    grid, px = ctx.grid, ctx.grid.pixel_area_ha
    out = ctx.out / "futures"
    labels = [p.label for p in ctx.cfg.periods]  # 2019, 2021, 2024, 2026
    maps = {y: ctx.landcover(y) for y in labels}
    common = np.logical_and.reduce([m > 0 for m in maps.values()]) & grid.mask
    built = {y: (m == futures.BUILT) & common for y, m in maps.items()}
    elevation, slope = terrain(ctx)
    a, b, c, d = labels
    rng = np.random.default_rng(42)

    def stack(state, cls, mask):
        return np.stack([lyr[mask] for lyr in futures.drivers(state, cls, elevation, slope, grid.res)], 1)

    # ---- calibration: what turned built between the first period and the third
    start = built[a] | (built[b] & built[c])
    eligible = common & ~built[a] & ~built[b] & (maps[a] != futures.WATER)
    gained = eligible & built[c]
    X = stack(built[a], maps[a], eligible)
    y = gained[eligible]
    pos, neg = np.flatnonzero(y), np.flatnonzero(~y)
    take = min(40_000, pos.size)
    idx = np.concatenate([rng.choice(pos, take, replace=False), rng.choice(neg, min(take * 2, neg.size), replace=False)])
    model = RandomForestClassifier(n_estimators=80, min_samples_leaf=50, n_jobs=-1, random_state=42).fit(X[idx], y[idx])

    def potential(state, cls, mask):
        p = np.zeros(grid.shape, "float32")
        data = stack(state, cls, mask)
        p[mask] = np.concatenate([model.predict_proba(data[i:i + 400_000])[:, 1]
                                  for i in range(0, len(data), 400_000)])
        return p

    # ---- validation on the held-out period c -> d, quantity taken from the observed map
    elig_v = common & ~built[c] & ~built[a] & ~built[b] & (maps[c] != futures.WATER)
    observed = elig_v & built[d]
    pot = potential(built[c], maps[c], elig_v)
    n = int(observed.sum())
    sim = futures.allocate(pot, elig_v, n, rng)
    random_sim = futures.allocate(np.full(grid.shape, 0.5, "float32"), elig_v, n, rng, noise=1.0)
    s = rng.choice(np.flatnonzero(elig_v), min(200_000, int(elig_v.sum())), replace=False)
    validation = dict(
        calibration=f"{a}->{c}", test=f"{c}->{d}", observed_new_built_ha=round(n * px, 1),
        model=futures.figure_of_merit(observed, sim), random_baseline=futures.figure_of_merit(observed, random_sim),
        auc=round(float(roc_auc_score(observed.ravel()[s], pot.ravel()[s])), 4),
        note="Quantity is given; the score measures only where growth is placed. 'Observed' change comes from "
             "classified maps and contains classification noise, not surveyed construction.")
    log(f"  futures validation FoM {validation['model']['figure_of_merit']} "
        f"vs random {validation['random_baseline']['figure_of_merit']}, AUC {validation['auc']}")

    # ---- demand from the net built-up trend over all observed periods
    years = np.array([int(y) for y in labels], float)
    areas = np.array([built[y].sum() * px for y in labels])
    rate = float(np.polyfit(years, areas, 1)[0])
    base_year = int(d)
    scenarios = dict(
        trend=dict(label_en="Historical trend", label_id="Tren historis", factor=1.0, protect=False),
        rapid=dict(label_en="Faster growth (1.5x)", label_id="Pertumbuhan cepat (1,5x)", factor=1.5, protect=False),
        conservation=dict(label_en="Slower growth, trees and steep land protected",
                          label_id="Pertumbuhan lambat, pohon & lereng curam dilindungi", factor=0.6, protect=True))
    web = WebMapper(grid, out / "web")
    layers = {}
    horizon = [base_year + 5, base_year + 10]
    for key, sc in scenarios.items():
        state, cls = built[d].copy(), maps[d].copy()
        sc["results"] = []
        local = np.random.default_rng(7)
        newly = np.zeros(grid.shape, "uint8")
        for step, year in enumerate(horizon, 1):
            elig = common & ~state & (cls != futures.WATER)
            if sc["protect"]:
                elig &= (cls != 2) & (slope < 25)
            for _ in range(5):  # annual steps, so new cells attract their neighbours
                p = potential(state, cls, elig)
                add = futures.allocate(p, elig, round(rate * sc["factor"] / px), local)
                state |= add
                elig &= ~add
                newly[add] = step
                cls[add] = futures.BUILT
            converted = {str(k): round(float(((newly > 0) & (maps[d] == k)).sum() * px), 1)
                         for k in CLASSES if k not in (futures.WATER, futures.BUILT)}
            sc["results"].append(dict(year=year, built_ha=round(float(state.sum() * px), 1),
                                      added_since_base_ha=round(float((newly > 0).sum() * px), 1),
                                      converted_from_ha=converted))
        layers[key] = web.categorical(f"future_{key}", np.where(built[d], 3, newly).astype("uint8"),
                                      {3: "#9ca3af", 1: "#f97316", 2: "#8b5cf6"})
        write_cog(out / "rasters" / f"future_{key}.tif", np.where(built[d], 3, newly).astype("uint8"), grid, 0,
                  dict(codes=f"3=built in {base_year}; 1=added by {horizon[0]}; 2=added by {horizon[1]}",
                       kind="SIMULATION, not an observation or forecast"))
    summary = dict(base_year=base_year, horizon=horizon, rate_ha_per_year=round(rate, 1),
                   observed=[dict(year=int(y), built_ha=round(float(a_), 1)) for y, a_ in zip(labels, areas)],
                   drivers=dict(zip(futures.DRIVER_NAMES, model.feature_importances_.round(4).tolist())),
                   validation=validation, scenarios=scenarios, layers=layers, corners=web.corners,
                   caveats=["These are what-if scenarios, not forecasts. Demand is a linear trend from four dates.",
                            "Roads, zoning, land prices, flooding and policy are not included.",
                            "Trees that are misclassified in the source maps carry into the conversion figures."])
    write_json(out / "futures.json", summary)
    return summary
