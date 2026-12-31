"""Radar flood-candidate maps for reported flood events in Semarang."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import numpy as np
from rasterio.enums import Resampling

from . import flood, futures, radar, sources
from .classify import pseudo_labels
from .composite import grid_key
from .config import CLASSES
from .export import WebMapper, write_cog, write_vectors
from .ext_common import load_context, write_json
from .stage_futures import terrain
from .stage_modules import _districts

MAX_SLOPE_PCT, DROP_DB, MIN_PX = 8.0, 3.0, 10
WATER = 1
REFERENCE, WET_SHARE = ("2022-01-01", "2022-12-20"), 0.2  # no event below falls in this window

# Dates come from press reports; each pass was chosen from the Sentinel-1 archive around them.
EVENTS = [
    dict(id="2021-02", start="2021-02-06", land_cover="2021", baseline=("2020-06-01", "2020-09-30"),
         passes=["2021-02-11", "2021-02-15"], control=("2020-10-01", "2020-10-31"),
         report="https://www.viva.co.id/berita/nasional/1346157-banjir-kepung-kota-semarang",
         note=dict(en="Heavy rain on 5-6 February; the first usable pass is five days later (the 9 February pass has no VH band).",
                   id="Hujan lebat 5-6 Februari; citra pertama yang bisa dipakai lima hari sesudahnya (lintasan 9 Februari tidak punya kanal VH).")),
    dict(id="2024-03", start="2024-03-13", land_cover="2024", baseline=("2023-06-01", "2023-09-30"),
         passes=["2024-03-15", "2024-03-19"], control=("2023-10-01", "2023-10-31"),
         report="https://www.thestar.com.my/aseanplus/aseanplus-news/2024/03/16/flooding-inundates-central-javas-capital",
         note=dict(en="Flooding reported 13-15 March; the first pass is the morning of 16 March local time.",
                   id="Banjir diberitakan 13-15 Maret; citra pertama pagi 16 Maret waktu setempat.")),
    dict(id="2025-10", start="2025-10-21", land_cover="2024", baseline=("2025-06-01", "2025-08-31"),
         passes=["2025-10-22", "2025-10-24", "2025-10-28", "2025-11-03"], control=("2025-09-12", "2025-09-30"),
         report="https://www.thejakartapost.com/indonesia/2025/10/28/authorities-to-conduct-weather-modification-after-7-days-of-flooding-in-semarang-demak",
         note=dict(en="Two-week flood from 21 October, worst around Kaligawe and Genuk.",
                   id="Banjir sekitar dua pekan sejak 21 Oktober, terparah di Kaligawe dan Genuk.")),
]


def _local(stamp: str) -> str:
    return (datetime.fromisoformat(stamp.replace("Z", "+00:00")) + timedelta(hours=7)).strftime("%Y-%m-%d %H:%M WIB")


def run(log=print) -> dict:
    ctx = load_context()
    grid, px, bbox = ctx.grid, ctx.grid.pixel_area_ha, ctx.aoi.bounds
    out = ctx.out / "flood"
    web = WebMapper(grid, out / "web")
    water_db = json.loads((ctx.out / "radar" / "radar.json").read_text())["threshold_vh_db"]
    _, slope = terrain(ctx)
    permanent = pseudo_labels(grid, bbox, ctx.cache) == WATER
    ids, names = _districts(grid)
    ha = lambda m: round(float(m.sum() * px), 1)

    def passes_between(start, end):
        items = sources.search(radar.COLLECTION, bbox, start, end)
        return sorted((i for i in items if "vh" in i["assets"]), key=lambda i: i["properties"]["datetime"])

    def vh_db(item):
        cache = ctx.cache / grid_key(grid) / "s1" / f"{item['id']}_vh.npz"
        linear = sources.read(radar.COLLECTION, item["assets"]["vh"]["href"], grid, Resampling.average, cache,
                              src_nodata=radar.NODATA)
        return radar.to_db(linear)

    baselines: dict[tuple, tuple] = {}
    frequent: dict[tuple, np.ndarray] = {}

    def baseline(event, orbit):
        key = (event["id"], orbit)
        if key not in baselines:
            c = radar.composite(bbox, *event["baseline"], grid, ctx.cache, orbit, log=log)
            baselines[key] = (radar.to_db(c["vh"]), len(c["scenes"]))
        return baselines[key]

    def often_wet(orbit):
        """Land that looks like water on many ordinary dates (fish ponds, flooded rice), from an independent year."""
        if orbit not in frequent:
            items = [i for i in passes_between(*REFERENCE) if radar.orbit_of(i) == orbit]
            with ThreadPoolExecutor(6) as ex:
                stack = list(ex.map(vh_db, items))
            seen = np.sum([np.isfinite(v) for v in stack], axis=0)
            wet = np.sum([flood.smooth_db(v) < water_db for v in stack], axis=0)
            frequent[orbit] = wet >= WET_SHARE * np.maximum(seen, 1)
            log(f"  reference orbit {orbit}: {len(items)} passes, often wet {ha(frequent[orbit] & grid.mask)} ha")
            references[f"{orbit[0]} {orbit[1]}"] = dict(passes=len(items), often_wet_ha=ha(frequent[orbit] & grid.mask))
        return frequent[orbit]

    references: dict[str, dict] = {}
    events = []
    for event in EVENTS:
        lc = ctx.landcover(event["land_cover"])
        dry = lc != WATER
        passes, controls, flags, seen = [], [], [], []

        def detect(item):
            orbit = radar.orbit_of(item)
            base, n = baseline(event, orbit)
            vh = vh_db(item)
            observed = np.isfinite(vh) & np.isfinite(base) & grid.mask
            allowed = observed & dry & ~permanent & ~often_wet(orbit) & (slope <= MAX_SLOPE_PCT)
            return flood.candidates(vh, base, allowed, water_db, DROP_DB, MIN_PX), observed, n

        for date in event["passes"]:
            item = passes_between(date, date)[0]
            orbit = radar.orbit_of(item)
            found, observed, n = detect(item)
            flags.append(found)
            seen.append(observed)
            passes.append(dict(date=date, time=_local(item["properties"]["datetime"]), orbit=list(orbit),
                               scene_id=item["id"], baseline_scenes=n,
                               observed_ha=ha(observed), candidate_ha=ha(found),
                               layer=web.categorical(f"flood_{date}", found.astype("uint8"), {1: "#00e5ff"})))

        # the same rule on every pass of a period with no reported flood gives the background level
        orbits = {tuple(p["orbit"]) for p in passes}
        for item in passes_between(*event["control"]):
            if radar.orbit_of(item) not in orbits:
                continue
            found, _, _ = detect(item)
            controls.append(dict(date=item["properties"]["datetime"][:10], orbit=list(radar.orbit_of(item)),
                                 candidate_ha=ha(found)))
        for p in passes:
            same = [c["candidate_ha"] for c in controls if c["orbit"] == p["orbit"]]
            p["background_ha"] = [min(same), max(same)]
            p["above_background"] = p["candidate_ha"] > max(same)
            log(f"  {event['id']} {p['date']}: {p['candidate_ha']} ha (background {min(same)}-{max(same)} ha)")

        union = np.logical_or.reduce(flags)
        count = np.sum(flags, axis=0).astype("uint8")
        any_seen = np.logical_or.reduce(seen)
        districts = sorted((dict(name=name, candidate_ha=ha(union & (ids == i)),
                                 share_pct=round(float((union & (ids == i)).sum() / max((any_seen & (ids == i)).sum(), 1) * 100), 2))
                            for i, name in enumerate(names, 1)), key=lambda d: -d["candidate_ha"])
        write_cog(out / "rasters" / f"flood_{event['id']}_count.tif", np.where(grid.mask, count, 255).astype("uint8"),
                  grid, 255, dict(meaning="number of event passes flagged as flood candidate",
                                  source="Sentinel-1 RTC (Copernicus)"))
        write_vectors(union, grid, out / f"flood_{event['id']}.geojson", out / f"flood_{event['id']}.gpkg",
                      dict(event=event["id"], method="Sentinel-1 VH change", status="candidate, not verified"))
        events.append(dict(
            id=event["id"], start=event["start"], report=event["report"], note=event["note"],
            baseline=dict(start=event["baseline"][0], end=event["baseline"][1]), land_cover_year=event["land_cover"],
            passes=passes, controls=controls, union_ha=ha(union),
            detectable=any(p["above_background"] for p in passes),
            by_class={str(k): ha(union & (lc == k)) for k in CLASSES if k != WATER},
            districts=districts,
            layer=web.categorical(f"flood_union_{event['id']}", union.astype("uint8"), {1: "#00e5ff"})))

    summary = dict(
        source="Sentinel-1 RTC gamma0 VH (Microsoft Planetary Computer); Copernicus DEM GLO-30",
        rule=dict(water_db=water_db, drop_db=DROP_DB, min_ha=round(MIN_PX * px, 2), max_slope_pct=MAX_SLOPE_PCT,
                  reference=list(REFERENCE), often_wet_share=WET_SHARE),
        references=references, events=events, corners=web.corners,
        excluded=[dict(event="2023-01", reason="first same-area pass is a week after the reported peak"),
                  dict(event="2021-02-09 pass", reason="single polarisation (VV only)")])
    write_json(out / "flood.json", summary)
    return summary
