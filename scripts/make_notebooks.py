#!/usr/bin/env python3
"""Write and execute the notebooks (they need a finished pilot run in data/runs/semarang)."""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
SETUP = '''import sys, json
from pathlib import Path
ROOT = Path.cwd().resolve().parent
sys.path.insert(0, str(ROOT / "engine"))
RUN = ROOT / "data/runs/semarang"
import numpy as np, matplotlib.pyplot as plt'''

NB = {
    "00_setup_and_data_access": ["# Setup and data access\nChecks libraries and that the public sources answer.", SETUP,
        '''import requests, rasterio, sklearn
from earthpulse.config import STAC_URL
print(rasterio.__version__, sklearn.__version__, requests.get(STAC_URL, timeout=30).status_code)'''],
    "01_stac_search": ["# STAC search\nReal Sentinel-2 scenes over Kota Semarang; nothing is fabricated.", SETUP,
        '''from earthpulse.config import dry_season
from earthpulse.grid import load_aoi
from earthpulse.stac import search, dedupe
aoi = load_aoi(json.loads((ROOT / "data/aoi/kota_semarang.geojson").read_text()))
p = dry_season(2026)
items = dedupe(search(aoi.bounds, p.start, p.end, 60))
print(len(items), "scenes after removing reprocessed duplicates")
for it in items[:8]:
    print(it["id"], it["properties"]["datetime"][:10], round(it["properties"]["eo:cloud_cover"], 1))'''],
    "02_composite_and_indices": ["# Composite and spectral indices\nReads the exported products.", SETUP,
        '''import rasterio
fig, ax = plt.subplots(1, 2, figsize=(12, 5))
for a, year in zip(ax, (2019, 2026)):
    with rasterio.open(RUN / f"rasters/ndvi_{year}.tif") as src:
        x = src.read(1, masked=True) * src.scales[0]
    im = a.imshow(x, vmin=-0.2, vmax=0.9, cmap="RdYlGn"); a.set_title(f"NDVI {year}"); a.axis("off")
    print(year, "median NDVI", round(float(np.ma.median(x)), 3))
fig.colorbar(im, ax=ax, shrink=0.7); plt.show()'''],
    "03_classification_validation": ["# Classification and spatial validation\nScores are agreement with ESA WorldCover, not ground accuracy.", SETUP,
        '''s = json.loads((RUN / "summary.json").read_text())
for name, r in s["validation"]["comparison"].items():
    print(f"{name:22s} OA {r['overall_accuracy']:.3f}  mIoU {r['mean_iou']:.3f}")
for c, r in s["validation"]["comparison"]["random_forest"]["per_class"].items():
    print(f"{s['classes'][c]['en']:28s} user {r['precision_users']:.2f} producer {r['recall_producers']:.2f}")
s["validation"]["calibration"] | {"reliability": "..."}'''],
    "04_change_analysis": ["# Change analysis\nRecomputes class areas from the GeoTIFFs and checks them against the summary.", SETUP,
        '''import rasterio
from earthpulse.change import class_areas, transition_matrix
s = json.loads((RUN / "summary.json").read_text())
years = s["meta"]["periods"]
maps = {}
for y in years:
    with rasterio.open(RUN / f"rasters/landcover_{y}.tif") as src:
        maps[y] = src.read(1); px_ha = abs(src.transform.a * src.transform.e) / 1e4
common = np.all([maps[y] > 0 for y in years], axis=0)
for y in years:
    built = (maps[y][common] == 5).sum() * px_ha
    print(y, "built-up", round(float(built)), "ha")
    assert abs(built - s["periods"][years.index(y)]["areas_common_ha"]["5"]) < 1
print("areas reproduce the summary")'''],
}

COMP = '''from earthpulse.ext_common import load_context
from earthpulse.composite import composite
from earthpulse.config import CLASSES, dry_season
from earthpulse.classify import features, pseudo_labels, homogeneous, block_ids, sample_indices, make_model
ctx = load_context(); cfg, grid = ctx.cfg, ctx.grid
def comp_for(year):
    return composite(ctx.aoi.bounds, dry_season(year), grid, cfg, ctx.cache, lambda m: None)
NAMES = {c: v[1] for c, v in CLASSES.items()}
from matplotlib.colors import ListedColormap
CMAP = ListedColormap([v[3] for v in CLASSES.values()])'''
READ = '''import rasterio
def raster(name):
    with rasterio.open(RUN / f"rasters/{name}.tif") as src:
        return src.read(1, masked=True) * src.scales[0]
def classes(year):
    with rasterio.open(RUN / f"rasters/landcover_{year}.tif") as src:
        return src.read(1)
S = json.loads((RUN / "summary.json").read_text())'''

NB.update({
    "05_training_data_preparation": ["# Training data preparation\\nPseudo-labels from ESA WorldCover 2021, boundary trimming, class balancing and spatial blocks. These are **not** field observations.", SETUP, COMP,
        '''labels = pseudo_labels(grid, ctx.aoi.bounds, ctx.cache)
pure = homogeneous(labels)
for c, n in NAMES.items():
    all_px = int(((labels == c) & grid.mask).sum()); kept = int(((labels == c) & grid.mask & pure).sum())
    print(f"{n:28s} labelled {all_px:>9,}  homogeneous {kept:>9,}  used per fit <= {min(kept, cfg.samples_per_class):,}")''',
        '''blocks = block_ids(grid, cfg.block_size_m)
print(len(np.unique(blocks[grid.mask])), "spatial blocks of", cfg.block_size_m, "m")
fig, ax = plt.subplots(1, 2, figsize=(12, 5))
ax[0].imshow(np.where(grid.mask & (labels > 0), labels, np.nan), cmap=CMAP, vmin=.5, vmax=6.5, interpolation="nearest"); ax[0].set_title("pseudo-labels")
shade = np.random.default_rng(0).integers(0, 10, blocks.max() + 1)[blocks]
ax[1].imshow(np.where(grid.mask, shade, np.nan), cmap="tab10", interpolation="nearest"); ax[1].set_title("spatial blocks")
for a in ax: a.axis("off")
plt.show()'''],
    "06_spectral_index_analysis": ["# Spectral index analysis\\nHow NDVI, MNDWI and NDBI separate the mapped classes in the 2026 dry-season composite.", SETUP, COMP + "\n" + READ,
        '''from earthpulse.indices import compute
bands = comp_for(2026)["bands"]; lc = classes("2026")
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
for a, name in zip(ax, ("ndvi", "mndwi", "ndbi")):
    x = compute(name, bands)
    data = [x[(lc == c) & np.isfinite(x)] for c in NAMES]
    a.boxplot(data, showfliers=False); a.set_title(name.upper()); a.set_xticks(range(1, 7), list(NAMES.values()), rotation=60)
    print(name.upper(), {NAMES[c]: round(float(np.median(d)), 2) for c, d in zip(NAMES, data)})
plt.show()'''],
    "07_random_forest_baseline": ["# Random forest baseline\\nRe-runs the 5-fold spatial cross-validation on the same 60,000 test pixels (imagery of the training year, the year of the reference map) and compares with the stored result.", SETUP, COMP,
        '''from earthpulse.stage_deep import spatial_setup
from earthpulse.metrics import classification_report
from sklearn.model_selection import GroupKFold
comp = comp_for(int(cfg.training_period)); labels = pseudo_labels(grid, ctx.aoi.bounds, ctx.cache)
y, blocks, pool, pool_rc, present, target, vblocks = spatial_setup(ctx, comp, labels)
X, valid = features(comp, grid.mask)
trainable = np.where(homogeneous(labels)[valid] & np.isin(y, present), y, 0)
rng = np.random.default_rng(cfg.seed); oof = np.zeros(len(pool), "uint8")
for tr, te in GroupKFold(cfg.n_folds).split(pool, groups=vblocks[pool]):
    held = np.unique(vblocks[pool[te]])
    idx = sample_indices(np.where(np.isin(vblocks, held), 0, trainable), cfg.samples_per_class, rng)
    oof[te] = make_model("random_forest", cfg).fit(X[idx], y[idx]).predict(X[pool[te]])
r = classification_report(y[pool], oof, present)
stored = ctx.summary()["validation"]["comparison"]["random_forest"]
print(f"re-run  OA {r['overall_accuracy']:.3f}  mIoU {r['mean_iou']:.3f}")
print(f"stored  OA {stored['overall_accuracy']:.3f}  mIoU {stored['mean_iou']:.3f}  (training samples are drawn in a different order, so small differences are expected)")'''],
    "08_unet_segmentation": ["# U-Net segmentation\\nLoads the trained checkpoint and repeats inference for 2026. Training is in `engine/earthpulse/stage_deep.py` (about 20 minutes on 2 CPU cores).", SETUP, COMP + "\n" + READ,
        '''import torch
from earthpulse import deep
ck = torch.load(ctx.out / "deep/unet_semarang.pt", weights_only=True)
model = deep.UNet(len(ck["channels"]), len(ck["classes"]), ck["base"]); model.load_state_dict(ck["state"]); model.eval()
comp = comp_for(2026)
x = deep.normalise(deep.stack_channels(comp), np.array(ck["mean"], "float32"), np.array(ck["std"], "float32"))
_, valid = features(comp, grid.mask)
pred = np.where(valid, np.array(ck["classes"])[deep.predict_proba(model, x).argmax(0)], 0).astype("uint8")
with rasterio.open(ctx.out / "deep/rasters/unet_landcover_2026.tif") as src:
    stored = src.read(1)
print("share of pixels identical to the stored map:", round(float((pred == stored)[valid].mean()), 5))
v = json.loads((ctx.out / "deep/deep.json").read_text())["validation"]
for m in ("unet", "random_forest"):
    print(f"{m:14s} OA {v[m]['overall_accuracy']:.3f}  mIoU {v[m]['mean_iou']:.3f}")
plt.figure(figsize=(7, 6)); plt.imshow(np.where(valid, pred, np.nan), cmap=CMAP, vmin=.5, vmax=6.5, interpolation="nearest"); plt.axis("off"); plt.show()'''],
    "09_transformer_segmentation": ["# Transformer segmentation\\nA compact SegFormer-style network trained **from scratch** (not the published SegFormer-B0, no pretrained weights). Training: `engine/earthpulse/stage_transformer.py`.", SETUP,
        '''import torch
from earthpulse import deep
from earthpulse.ext_common import load_context
ctx = load_context()
ck = torch.load(ctx.out / "deep/segformer_semarang.pt", weights_only=True)
model = deep.MiniSegFormer(len(ck["channels"]), len(ck["classes"])); model.load_state_dict(ck["state"])
print("parameters", sum(p.numel() for p in model.parameters()))
d = json.loads((ctx.out / "deep/segformer.json").read_text())
v = d["validation"]
print(v["design"]); print(v["reference"])
rows = [("random forest", v["rf_oa"], v["rf_mean_iou"]), ("U-Net", v["unet_oa"], v["unet_mean_iou"]),
        ("transformer", v["transformer"]["overall_accuracy"], v["transformer"]["mean_iou"])]
for n, oa, miou in rows:
    print(f"{n:14s} OA {oa:.3f}  mIoU {miou:.3f}")
print("training time", d["model"]["train_seconds_total"], "s")'''],
    "10_spatial_cross_validation": ["# Spatial cross-validation\\nWhy test blocks are held out whole: a random pixel split lets the model see neighbours of every test pixel.", SETUP, COMP,
        '''from earthpulse.metrics import classification_report
from sklearn.model_selection import GroupKFold, KFold
comp = comp_for(int(cfg.training_period)); labels = pseudo_labels(grid, ctx.aoi.bounds, ctx.cache)
X, valid = features(comp, grid.mask); y = labels[valid]; blocks = block_ids(grid, cfg.block_size_m)[valid]
rng = np.random.default_rng(cfg.seed)
pool = rng.choice(np.flatnonzero(y > 0), 40_000, replace=False)
def score(splits):
    pred = np.zeros(len(pool), "uint8")
    for tr, te in splits:
        idx = pool[tr][sample_indices(y[pool[tr]], 2000, rng)]
        pred[te] = make_model("random_forest", cfg, trees=100).fit(X[idx], y[idx]).predict(X[pool[te]])
    return classification_report(y[pool], pred, np.array(sorted(NAMES)))
for name, splits in (("random pixels", KFold(5, shuffle=True, random_state=1).split(pool)),
                     ("spatial blocks", GroupKFold(5).split(pool, groups=blocks[pool]))):
    r = score(splits); print(f"{name:15s} OA {r['overall_accuracy']:.3f}  mIoU {r['mean_iou']:.3f}")'''],
    "11_land_cover_change_detection": ["# Land-cover change detection\\nHow much apparent change disappears once confidence, patch size and persistence are required.", SETUP, READ,
        '''c = S["change"]
for k in ("all_changed_ha", "candidate_changed_ha", "persistent_builtup_gain_ha", "persistent_tree_loss_ha"):
    print(f"{k:28s} {c[k]:>10,.1f} ha")''',
        '''t = c["threshold_sensitivity"]
plt.plot([r["threshold"] for r in t], [r["changed_ha"] for r in t], marker="o", label="all changes")
plt.plot([r["threshold"] for r in t], [r["to_built_ha"] for r in t], marker="o", label="to built-up")
plt.xlabel("confidence required"); plt.ylabel("ha"); plt.legend(); plt.show()'''],
    "12_transition_matrix": ["# Transition matrix 2019 to 2026\\nRecomputed from the GeoTIFFs and checked against the published matrix.", SETUP, READ,
        '''from earthpulse.change import transition_matrix, common_mask
from earthpulse.config import CLASSES
maps = [classes(y) for y in S["meta"]["periods"]]
with rasterio.open(RUN / "rasters/landcover_2019.tif") as src:
    px = abs(src.transform.a * src.transform.e) / 1e4
m = transition_matrix(maps[0], maps[-1], px, common_mask(*maps))
published = np.array(S["transitions"]["matrix_ha"])
print("largest difference from published (ha):", round(float(np.abs(m - published).max()), 2))
assert np.abs(m - published).max() < 1
names = [v[1] for v in CLASSES.values()]
plt.imshow(np.log10(m + 1), cmap="Blues"); plt.xticks(range(6), names, rotation=60); plt.yticks(range(6), names)
plt.xlabel("2026"); plt.ylabel("2019")
for i in range(6):
    for j in range(6):
        plt.text(j, i, f"{m[i, j]:,.0f}", ha="center", va="center", fontsize=7, color="white" if m[i, j] > 1500 else "black")
plt.show()'''],
    "13_uncertainty_quantification": ["# Uncertainty quantification\\nConfidence, entropy, calibration and agreement between models. None of these measures error against the ground.", SETUP, READ,
        '''from earthpulse.config import CLASSES
lc = classes("2026"); conf = raster("confidence_2026"); ent = raster("entropy_2026")
for c, v in CLASSES.items():
    m = (lc == c) & ~np.ma.getmaskarray(conf)
    print(f"{v[1]:28s} median confidence {np.median(conf.data[m]):.2f}  median entropy {np.median(ent.data[m]):.2f}")
cal = S["validation"]["calibration"]
print("expected calibration error", cal["ece_before"], "->", cal["ece_after"], "| temperature scaling applied:", cal["applied"])''',
        '''with rasterio.open(RUN / "ext/deep/rasters/unet_landcover_2026.tif") as src:
    unet = src.read(1)
both = (lc > 0) & (unet > 0)
for lo, hi in ((0, .5), (.5, .7), (.7, .9), (.9, 1.01)):
    m = both & (conf.filled(-1) >= lo) & (conf.filled(-1) < hi)
    print(f"RF confidence {lo:.1f}-{min(hi, 1):.1f}: U-Net agrees on {float((lc[m] == unet[m]).mean()):.1%} of {int(m.sum()):,} pixels")'''],
    "14_distribution_shift_analysis": ["# Distribution shift\\nThe models learned from 2021 imagery. Population stability index (PSI) shows how far each other period sits from it, per band. The 0.1 and 0.25 cut-offs are a common rule of thumb, not a physical limit.", SETUP, COMP,
        '''def psi(ref, other, bins=10):
    edges = np.quantile(ref, np.linspace(0, 1, bins + 1)); edges[0], edges[-1] = -np.inf, np.inf
    a = np.histogram(ref, edges)[0] / ref.size + 1e-6; b = np.histogram(other, edges)[0] / other.size + 1e-6
    return float(((b - a) * np.log(b / a)).sum())
train_year = int(cfg.training_period)
others = [int(p.label) for p in cfg.periods if int(p.label) != train_year]
ref = comp_for(train_year); bands = list(ref["bands"])
table = {}
for year in others:
    other = comp_for(year); common = grid.mask & (ref["count"] > 0) & (other["count"] > 0)
    for b in bands:
        x, z = ref["bands"][b][common], other["bands"][b][common]
        ok = np.isfinite(x) & np.isfinite(z)
        table.setdefault(b, {})[year] = psi(x[ok], z[ok])
print("reference", train_year, "\\nband      " + "".join(f"{y:>8}" for y in others))
for b, r in table.items():
    print(f"{b:10s}" + "".join(f"{r[y]:8.3f}" for y in others))
worst = max(v for r in table.values() for v in r.values())
print("largest PSI:", round(worst, 3))'''],
    "15_environmental_time_series": ["# Environmental time series\\nFour dry seasons of vegetation and land cover, plus water. Single-season composites: not a climate trend.", SETUP, READ,
        '''years = S["meta"]["periods"]
ndvi = [float(np.ma.median(raster(f"ndvi_{y}"))) for y in years]
built = [p["areas_common_ha"]["5"] for p in S["periods"]]
trees = [p["areas_common_ha"]["2"] for p in S["periods"]]
water = json.loads((RUN / "ext/modules/water.json").read_text())["yearly"]
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
ax[0].plot(years, ndvi, marker="o"); ax[0].set_title("median NDVI")
ax[1].plot(years, built, marker="o", label="built-up"); ax[1].plot(years, trees, marker="o", label="trees"); ax[1].set_title("mapped area, ha"); ax[1].legend()
ax[2].plot(years, [w["optical_ha"] for w in water], marker="o", label="optical"); ax[2].plot(years, [w["radar_ha"] for w in water], marker="o", label="radar"); ax[2].set_title("water, ha"); ax[2].legend()
plt.show()
for row in zip(years, ndvi, built, trees):
    print(row[0], f"NDVI {row[1]:.3f}  built-up {row[2]:,.0f} ha  trees {row[3]:,.0f} ha")'''],
    "16_scientific_figure_generation": ["# Figure generation\\nBuilds a publication figure from stored results and saves it next to the reports.", SETUP, READ,
        '''from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from earthpulse.config import CLASSES
cmap = ListedColormap([v[3] for v in CLASSES.values()])
years = S["meta"]["periods"]
fig, ax = plt.subplots(2, 2, figsize=(10, 9))
for a, y in zip(ax.ravel(), years):
    lc = classes(y); a.imshow(np.where(lc > 0, lc, np.nan), cmap=cmap, vmin=.5, vmax=6.5, interpolation="nearest"); a.set_title(f"dry season {y}"); a.axis("off")
fig.legend(handles=[Patch(color=v[3], label=v[1]) for v in CLASSES.values()], loc="lower center", ncol=3, frameon=False)
fig.suptitle("Kota Semarang preliminary land cover (no field reference)")
fig.text(.5, -.02, "Contains modified Copernicus Sentinel data. Training labels: ESA WorldCover 2021 (CC BY 4.0).", ha="center", fontsize=7)
fig.savefig(RUN / "reports/figure_landcover.png", dpi=200, bbox_inches="tight"); plt.show()'''],
    "17_reproducibility_audit": ["# Reproducibility audit\\nChecks every file listed in the provenance manifest against its recorded SHA-256.", SETUP,
        '''import hashlib
m = json.loads((RUN / "manifest.json").read_text())
bad, missing = [], []
for rel, digest in m["outputs_sha256"].items():
    f = RUN / rel
    if not f.exists(): missing.append(rel)
    elif hashlib.sha256(f.read_bytes()).hexdigest() != digest: bad.append(rel)
print(len(m["outputs_sha256"]), "files listed |", len(bad), "changed |", len(missing), "missing")
for rel in bad + missing: print("  ", rel)''',
        '''print("created", m["created"], "| runtime", m["runtime_seconds"], "s")
print("environment", m["environment"])
print("seed", m["config"]["seed"], "| scenes per period", {k: len(v) for k, v in m["scenes"].items()})
for s in m["sources"]: print("-", s["name"], "|", s["license"])'''],
})

import sys
NB.update({
    "18_radar_preprocessing": ["# Radar preprocessing\nSentinel-1 RTC gamma0 (already terrain corrected by the provider): median of one orbit track, linear power to decibels, then a VH threshold for open water. The threshold was tuned against WorldCover water, so this is not an independent check.", SETUP,
        '''from earthpulse import radar
from earthpulse.config import dry_season
from earthpulse.ext_common import load_context
ctx = load_context(); grid = ctx.grid
R = json.loads((RUN / "ext/radar/radar.json").read_text())
p = dry_season(2026)
comp = radar.composite(ctx.aoi.bounds, p.start, p.end, grid, ctx.cache, tuple(R["orbit"]))
print("scenes", len(comp["scenes"]), "orbit", comp["orbit"])''',
        '''vh = radar.to_db(comp["vh"])
water = radar.water_mask(vh, R["threshold_vh_db"]) & grid.mask
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
ax[0].imshow(np.where(grid.mask, comp["vh"], np.nan), vmax=0.08, cmap="gray"); ax[0].set_title("VH, linear power")
ax[1].imshow(np.where(grid.mask, vh, np.nan), vmin=-26, vmax=-6, cmap="gray"); ax[1].set_title("VH, dB")
ax[2].imshow(np.where(grid.mask, water.astype(float), np.nan), cmap="Blues"); ax[2].set_title(f"water: VH < {R['threshold_vh_db']} dB")
for a in ax: a.axis("off")
plt.show()''',
        '''import rasterio
with rasterio.open(RUN / "ext/radar/rasters/s1_vh_db_2026.tif") as src:
    stored = src.read(1, masked=True) * src.scales[0]
both = grid.mask & np.isfinite(vh) & ~np.ma.getmaskarray(stored)
print("largest difference to the stored GeoTIFF: %.4f dB" % float(np.max(np.abs(vh[both] - stored.data[both]))))
print("median difference between neighbouring pixels (remaining speckle and texture), dB:", round(float(np.nanmedian(np.abs(np.diff(np.where(grid.mask, vh, np.nan), axis=1)))), 2))
print("open water now %.0f ha, published %.0f ha (published figure counts pixels observed in all years)" % (water.sum() * grid.pixel_area_ha, R["periods"][-1]["water_ha"]))'''],
    "19_data_acquisition": ["# Data acquisition\nWhich real scenes the sources return for the pilot, what one scene offers, and what has been cached. Public catalogues only; nothing is downloaded from restricted services.", SETUP,
        '''from earthpulse import sources, stac
from earthpulse.config import dry_season
from earthpulse.grid import load_aoi
aoi = load_aoi(json.loads((ROOT / "data/aoi/kota_semarang.geojson").read_text()))
p = dry_season(2026)
s2 = stac.dedupe(stac.search(aoi.bounds, p.start, p.end, 60))
s1 = sources.search("sentinel-1-rtc", aoi.bounds, p.start, p.end)
ls = sources.search("landsat-c2-l2", aoi.bounds, p.start, p.end, {"eo:cloud_cover": {"lt": 60}})
for name, items in (("Sentinel-2 L2A", s2), ("Sentinel-1 RTC", s1), ("Landsat C2 L2", ls)):
    print(f"{name:16s} {len(items):3d} scenes in {p.start} .. {p.end}")
print(s2[0]["id"], sorted(s2[0]["assets"])[:12])''',
        '''cache = ROOT / "data/cache"
for d in sorted(cache.iterdir()):
    size = sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) if d.is_dir() else d.stat().st_size
    print(f"{size / 1e6:9.0f} MB  {d.name}")''',
        '''for s in json.loads((RUN / "manifest.json").read_text())["sources"]:
    print("-", s["name"], "|", s["license"])'''],
})

for name, cells in NB.items():
    if sys.argv[1:] and not name.startswith(tuple(sys.argv[1:])):
        continue
    nb = nbf.v4.new_notebook(cells=[nbf.v4.new_markdown_cell(cells[0])] + [nbf.v4.new_code_cell(c) for c in cells[1:]])
    NotebookClient(nb, timeout=1800, resources={"metadata": {"path": str(ROOT / "notebooks")}}).execute()
    nbf.write(nb, ROOT / "notebooks" / f"{name}.ipynb")
    print("executed", name)
