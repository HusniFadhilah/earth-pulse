"""End-to-end run: discover, composite, classify, detect change, measure, export."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
import sklearn
from openpyxl import Workbook
from rasterio.features import geometry_mask
from shapely.geometry import mapping, shape

from . import __version__, change, classify, indices
from .composite import composite, scenes_fingerprint
from .config import CLASSES, STAC_URL, RunConfig
from .export import WebMapper, class_colormap, quantise, write_cog, write_vectors
from .grid import load_aoi, make_grid, to_crs

INDEX_RANGES = {"ndvi": (-0.2, 0.9, "RdYlGn"), "evi": (-0.2, 0.8, "RdYlGn"), "ndwi": (-0.6, 0.6, "RdBu"),
                "mndwi": (-0.6, 0.6, "RdBu"), "ndbi": (-0.5, 0.4, "PuOr_r")}


class Cancelled(RuntimeError):
    pass


def index_stats(arr: np.ndarray, mask: np.ndarray) -> dict:
    v = arr[mask & np.isfinite(arr)]
    if v.size == 0:
        return {}
    hist, edges = np.histogram(v, bins=40, range=(-1, 1))
    p10, p50, p90 = np.percentile(v, [10, 50, 90])
    return dict(mean=round(float(v.mean()), 4), std=round(float(v.std()), 4), p10=round(float(p10), 4),
                median=round(float(p50), 4), p90=round(float(p90), 4), histogram=hist.tolist(),
                bin_edges=[round(float(e), 3) for e in edges])


def run(cfg: RunConfig, aoi_geojson: dict, out: Path, cache: Path, districts: dict | None = None,
        log=print, should_cancel=lambda: False, reports: bool = True) -> dict:
    t_start = time.time()

    def check():
        if should_cancel():
            raise Cancelled("Run cancelled")

    out.mkdir(parents=True, exist_ok=True)
    aoi = load_aoi(aoi_geojson)
    grid = make_grid(aoi, cfg.resolution)
    log(f"Grid {grid.width} x {grid.height} px at {cfg.resolution:g} m, {grid.crs.to_string()}, "
        f"AOI {grid.mask.sum() * grid.pixel_area_ha:,.0f} ha")
    labels_of = [p.label for p in cfg.periods]
    if cfg.training_period not in labels_of:
        raise ValueError("training_period must be one of the periods")

    comps = {}
    for p in cfg.periods:
        check()
        comps[p.label] = composite(aoi.bounds, p, grid, cfg, cache, log)

    check()
    log("Reading ESA WorldCover 2021 pseudo-labels")
    wc = classify.pseudo_labels(grid, aoi.bounds, cache)
    log("Spatial cross-validation and model training")
    trained = classify.train_and_validate(comps[cfg.training_period], wc, grid, cfg, log)
    preds = {}
    for lbl in labels_of:
        check()
        log(f"[{lbl}] classifying")
        preds[lbl] = classify.predict(trained, comps[lbl], grid)

    check()
    log("Change detection, areas and exports")
    px = grid.pixel_area_ha
    classes_present = [int(c) for c in trained["classes"]]
    common = change.common_mask(*[preds[l]["cls"] for l in labels_of]) & grid.mask
    aoi_px = int(grid.mask.sum())
    first, last = labels_of[0], labels_of[-1]
    shutil.rmtree(out / "web", ignore_errors=True)  # no stale layers from an earlier run
    web = WebMapper(grid, out / "web")
    rasters = out / "rasters"
    colors = {c: v[3] for c, v in CLASSES.items()}

    periods_out, layers = [], {}
    for p in cfg.periods:
        l, comp, pred = p.label, comps[p.label], preds[p.label]
        b = comp["bands"]
        idx = {n: indices.compute(n, b) for n in indices.FORMULAS}
        for n in idx:
            idx[n][~grid.mask] = np.nan
        shares = pred["ensemble_shares"]
        common_ha = common.sum() * px
        intervals = {}
        for k, c in enumerate(trained["classes"]):
            lo, hi = np.percentile(shares[:, k], [5, 95])
            observed_ha = pred["valid"].sum() * px
            intervals[int(c)] = [round(float(lo * observed_ha), 1), round(float(hi * observed_ha), 1)]
        conf = pred["confidence"][pred["valid"]]
        periods_out.append(dict(
            label=l, start=p.start, end=p.end, n_candidates=comp["n_candidates"], scenes=comp["scenes"],
            scene_fingerprint=scenes_fingerprint(comp["scenes"]),
            observed_pct=round(float(pred["valid"].sum() / aoi_px * 100), 2),
            clear_observations=dict(median=float(np.median(comp["count"][grid.mask])),
                                    pct_fewer_than_3=round(float((comp["count"][grid.mask] < 3).mean() * 100), 2)),
            areas_ha=change.class_areas(pred["cls"], px),
            areas_common_ha=change.class_areas(pred["cls"], px, common),
            area_interval_ha=intervals,
            mean_confidence=round(float(conf.mean()), 4),
            low_confidence_pct=round(float((conf < cfg.confident_threshold).mean() * 100), 2),
            indices={n: index_stats(a, grid.mask) for n, a in idx.items()},
            series=comp["series"],
            landscape={CLASSES[c][0]: change.patch_metrics(pred["cls"], c, px, grid.res, common)
                       for c in (2, 4, 5)},
            shannon_diversity=change.shannon_diversity(pred["cls"], common)))

        tags = dict(period=f"{p.start}/{p.end}", resolution_m=cfg.resolution, software=f"earthpulse {__version__}",
                    source="Contains modified Copernicus Sentinel data", status="preliminary mapped estimate")
        write_cog(rasters / f"landcover_{l}.tif", pred["cls"], grid, 0,
                  dict(tags, classes=json.dumps({c: v[1] for c, v in CLASSES.items()})), class_colormap())
        for stem, arr in (("confidence", pred["confidence"]), ("entropy", pred["entropy"])):
            write_cog(rasters / f"{stem}_{l}.tif", quantise(arr, 100, "uint8", 255), grid, 255,
                      dict(tags, units="value = stored * 0.01"), scale=0.01)
        write_cog(rasters / f"ndvi_{l}.tif", quantise(idx["ndvi"], 10000, "int16", -32768), grid, -32768,
                  dict(tags, formula=indices.FORMULAS["ndvi"], units="value = stored * 0.0001"), scale=0.0001)
        write_cog(rasters / f"observations_{l}.tif", comp["count"].astype("int16"), grid, -1, tags)

        lay = dict(truecolor=web.rgb(f"truecolor_{l}", b["red"], b["green"], b["blue"]),
                   falsecolor=web.rgb(f"falsecolor_{l}", b["nir"], b["red"], b["green"], vmax=0.45),
                   landcover=web.categorical(f"landcover_{l}", pred["cls"], colors),
                   confidence=web.continuous(f"confidence_{l}", pred["confidence"], 0.3, 1.0, "viridis"),
                   entropy=web.continuous(f"entropy_{l}", pred["entropy"], 0, 1, "Purples"),
                   observations=web.continuous(f"observations_{l}",
                                               np.where(grid.mask, comp["count"].astype("float32"), np.nan),
                                               0, cfg.max_scenes, "cividis"),
                   data=web.data(f"data_{l}", pred["cls"], pred["confidence"], comp["count"]))
        for n, (lo, hi, cm) in INDEX_RANGES.items():
            lay[n] = web.continuous(f"{n}_{l}", idx[n], lo, hi, cm)
        layers[l] = lay

    # ---------------------------------------------------------------- change
    a, z = preds[first], preds[last]
    matrix = change.transition_matrix(a["cls"], z["cls"], px, common)
    cand = change.confident_change(a, z, cfg.confident_threshold, cfg.min_change_patch_px) & common
    confident_matrix = change.transition_matrix(a["cls"], z["cls"], px, cand)
    codes = change.transition_codes(a["cls"], z["cls"])
    write_cog(rasters / f"transitions_{first}_{last}.tif", codes, grid, 255,
              dict(encoding="10*from_class + to_class; 0 unchanged; 255 not comparable"))

    sensitivity = []
    for thr in (0.0, 0.5, 0.6, 0.7, 0.8):
        m = change.confident_change(a, z, thr, cfg.min_change_patch_px) & common
        to_built = m & (z["cls"] == 5)
        sensitivity.append(dict(threshold=thr, changed_ha=round(float(m.sum() * px), 1),
                                to_built_ha=round(float(to_built.sum() * px), 1)))

    gain = (change.persistent_gain([preds[l] for l in labels_of], 5, cfg.confident_threshold,
                                   cfg.min_change_patch_px) & common) if len(labels_of) >= 4 else (cand & (z["cls"] == 5))
    loss_trees = (change.persistent_gain(
        [_as_binary(preds[l], 2) for l in labels_of], 9, cfg.confident_threshold, cfg.min_change_patch_px)
        & common) if len(labels_of) >= 4 else (cand & (a["cls"] == 2))
    vec = out / "vectors"
    vec.mkdir(exist_ok=True)
    n_gain = write_vectors(gain, grid, vec / "builtup_gain.geojson", vec / "builtup_gain.gpkg",
                           dict(change="candidate persistent built-up gain" if len(labels_of) >= 4
                                else "candidate built-up gain (no persistence test)", t1=first, t2=last))

    dndvi = indices.compute("ndvi", comps[last]["bands"]) - indices.compute("ndvi", comps[first]["bands"])
    dndvi[~grid.mask] = np.nan
    write_cog(rasters / f"dndvi_{first}_{last}.tif", quantise(dndvi, 10000, "int16", -32768), grid, -32768,
              dict(definition=f"NDVI {last} - NDVI {first}", units="value = stored * 0.0001"), scale=0.0001)

    change_layers = dict(
        candidate=web.categorical("change_candidate", np.where(cand, z["cls"], 0).astype("uint8"), colors),
        all_change=web.categorical("change_all", np.where(common & (a["cls"] != z["cls"]), z["cls"], 0).astype("uint8"), colors),
        builtup_gain=web.categorical("change_builtup_gain", gain.astype("uint8"), {1: "#ff2d55"}),
        dndvi=web.continuous("change_dndvi", dndvi, -0.5, 0.5, "BrBG"))

    # ---------------------------------------------------------------- districts
    district_rows = []
    for f in (districts or {}).get("features", []):
        g = to_crs(shape(f["geometry"]), grid.crs)
        m = geometry_mask([mapping(g)], out_shape=grid.shape, transform=grid.transform, invert=True) & grid.mask
        if not m.any():
            continue
        cm = m & common
        district_rows.append(dict(
            name=f["properties"]["name"], area_ha=round(float(m.sum() * px), 1),
            comparable_pct=round(float(cm.sum() / m.sum() * 100), 1),
            areas_ha={l: change.class_areas(preds[l]["cls"], px, cm) for l in labels_of},
            builtup_gain_ha=round(float((gain & m).sum() * px), 2),
            tree_loss_ha=round(float((loss_trees & m).sum() * px), 2)))
    district_rows.sort(key=lambda r: -r["builtup_gain_ha"])

    west, south, east, north = aoi.bounds
    summary = dict(
        meta=dict(name=cfg.name, created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  software=f"earthpulse {__version__}", bounds=[west, south, east, north], crs=grid.crs.to_string(),
                  resolution_m=cfg.resolution, aoi_area_ha=round(float(aoi_px * px), 1), periods=labels_of,
                  training_period=cfg.training_period, confident_threshold=cfg.confident_threshold,
                  min_mapping_unit_ha=round(cfg.min_change_patch_px * px, 3),
                  status="preliminary mapped estimates: no independent reference data"),
        classes={c: dict(key=v[0], en=v[1], id=v[2], color=v[3], modelled=c in classes_present)
                 for c, v in CLASSES.items()},
        periods=periods_out,
        common=dict(ha=round(float(common.sum() * px), 1), pct_of_aoi=round(float(common.sum() / aoi_px * 100), 2)),
        transitions=dict(t1=first, t2=last, order=list(CLASSES), matrix_ha=np.round(matrix, 2).tolist(),
                         confident_matrix_ha=np.round(confident_matrix, 2).tolist()),
        change=dict(persistence_applied=len(labels_of) >= 4,
                    all_changed_ha=round(float((common & (a["cls"] != z["cls"])).sum() * px), 1),
                    candidate_changed_ha=round(float(cand.sum() * px), 1),
                    persistent_builtup_gain_ha=round(float(gain.sum() * px), 1),
                    persistent_tree_loss_ha=round(float(loss_trees.sum() * px), 1),
                    builtup_gain_patches=n_gain, threshold_sensitivity=sensitivity,
                    dndvi=index_stats(dndvi, common)),
        districts=district_rows,
        validation=trained["validation"],
        layers=dict(periods=layers, change=change_layers, corners=web.corners,
                    mercator_bounds=web.mercator_bounds, size=[web.width, web.height]))
    # one representation for every consumer: the same string-keyed structure that is written to disk
    summary = json.loads(json.dumps(summary))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    (out / "aoi.geojson").write_text(json.dumps(aoi_geojson))
    write_tables(summary, out)
    if reports:
        from .report import write_reports
        write_reports(summary, out)
    write_manifest(cfg, summary, out, time.time() - t_start)
    log(f"Done in {time.time() - t_start:.0f}s -> {out}")
    return summary


def _as_binary(pred: dict, code: int) -> dict:
    """Relabel to `code present`(1) vs `code absent`(9) so persistent *loss* reuses persistent_gain."""
    cls = np.where(pred["cls"] == 0, 0, np.where(pred["cls"] == code, 1, 9)).astype("uint8")
    return dict(cls=cls, confidence=pred["confidence"])


def write_tables(s: dict, out: Path) -> None:
    tdir = out / "tables"
    tdir.mkdir(exist_ok=True)
    cls = s["classes"]
    areas = [["period", "class_code", "class", "mapped_area_ha", "mapped_area_common_mask_ha",
              "ensemble_p5_ha", "ensemble_p95_ha"]]
    for p in s["periods"]:
        for c, info in cls.items():
            iv = p["area_interval_ha"].get(c, p["area_interval_ha"].get(str(c), ["", ""]))
            areas.append([p["label"], c, info["en"], p["areas_ha"][c], p["areas_common_ha"][c], *iv])
    t = s["transitions"]
    trans = [["from", "to", "area_ha", "pct_of_initial_class", "pct_of_comparable_area", "confident_area_ha"]]
    for i, a in enumerate(t["order"]):
        row_total = sum(t["matrix_ha"][i])
        for j, b in enumerate(t["order"]):
            v = t["matrix_ha"][i][j]
            trans.append([cls[str(a)]["en"], cls[str(b)]["en"], v, round(v / row_total * 100, 2) if row_total else "",
                          round(v / s["common"]["ha"] * 100, 3),
                          t["confident_matrix_ha"][i][j] if i != j else ""])
    dist = [["district", "area_ha", "comparable_pct", "builtup_gain_ha", "tree_loss_ha",
             *[f"built_{l}_ha" for l in s["meta"]["periods"]]]]
    for d in s["districts"]:
        dist.append([d["name"], d["area_ha"], d["comparable_pct"], d["builtup_gain_ha"], d["tree_loss_ha"],
                     *[d["areas_ha"][l]["5"] for l in s["meta"]["periods"]]])
    scenes = [["period", "scene_id", "datetime", "platform", "tile_cloud_cover_pct", "aoi_clear_fraction",
               "processing_baseline", "stac_item_url"]]
    for p in s["periods"]:
        for x in p["scenes"]:
            scenes.append([p["label"], x["id"], x["datetime"], x["platform"], x["cloud_cover_tile"],
                           x["clear_fraction_aoi"], x["processing_baseline"], x["item_url"]])
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in (("areas", areas), ("transitions", trans), ("districts", dist), ("scenes", scenes)):
        with open(tdir / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
        ws.freeze_panes = "A2"
    wb.save(tdir / "earthpulse_tables.xlsx")


def write_manifest(cfg: RunConfig, s: dict, out: Path, seconds: float) -> None:
    files = {}
    for f in sorted(out.rglob("*")):
        if f.is_file() and f.name != "manifest.json" and "web" not in f.parts:
            files[str(f.relative_to(out))] = hashlib.sha256(f.read_bytes()).hexdigest()
    manifest = dict(
        config=cfg.to_dict(), created=s["meta"]["created"], runtime_seconds=round(seconds, 1),
        environment=dict(python=platform.python_version(), numpy=np.__version__, sklearn=sklearn.__version__,
                         rasterio=rasterio.__version__, gdal=rasterio.__gdal_version__),
        sources=[
            dict(name="Sentinel-2 Level-2A", provider="ESA/Copernicus, COGs hosted by Element 84 on AWS",
                 catalog=STAC_URL, license="Copernicus Sentinel data terms (free, full and open)",
                 attribution=f"Contains modified Copernicus Sentinel data {', '.join(s['meta']['periods'])}",
                 commercial_use=True, redistribution="permitted with attribution",
                 native_resolution_m="10 / 20", retrieved=s["meta"]["created"][:10]),
            dict(name="ESA WorldCover 10 m 2021 v200", provider="ESA WorldCover consortium",
                 url="https://esa-worldcover.org", license="CC BY 4.0", commercial_use=True,
                 use="training and comparison pseudo-labels (not ground truth)",
                 attribution="ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021)"),
            dict(name="Administrative boundaries", provider="OpenStreetMap contributors", license="ODbL 1.0",
                 url="https://www.openstreetmap.org/copyright", commercial_use=True),
        ],
        scenes={p["label"]: [x["id"] for x in p["scenes"]] for p in s["periods"]},
        outputs_sha256=files)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
