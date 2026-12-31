#!/usr/bin/env python3
"""Retrain the random forest with polygons exported from the Annotate page."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from earthpulse.annotations import rasterise  # noqa: E402
from earthpulse.classify import features, homogeneous, make_model, pseudo_labels, sample_indices  # noqa: E402
from earthpulse.composite import composite  # noqa: E402
from earthpulse.config import CLASSES, dry_season  # noqa: E402
from earthpulse.export import class_colormap, write_cog  # noqa: E402
from earthpulse.ext_common import load_context, write_json  # noqa: E402
from earthpulse.metrics import classification_report  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("geojson")
    ap.add_argument("--only-annotations", action="store_true", help="ignore WorldCover pseudo-labels")
    a = ap.parse_args()
    ctx = load_context()
    year = ctx.cfg.training_period
    fc = json.loads(Path(a.geojson).read_text())
    feats = [f for f in fc.get("features", []) if str(f["properties"].get("year", year)) == year]
    if not feats:
        sys.exit(f"No polygons drawn on {year} imagery (the training year).")
    labels, polygon = rasterise(feats, ctx.grid)
    comp = composite(ctx.aoi.bounds, dry_season(int(year)), ctx.grid, ctx.cfg, ctx.cache)
    X, valid = features(comp, ctx.grid.mask)
    y, group = labels[valid], polygon[valid]
    mine = np.flatnonzero(y > 0)
    present, result = sorted(set(y[mine].tolist())), dict(polygons=len(feats), pixels=int(mine.size))
    if len(present) < 2:
        sys.exit("Draw polygons for at least two classes.")
    rng = np.random.default_rng(ctx.cfg.seed)

    base = np.zeros_like(y) if a.only_annotations else np.where(
        homogeneous(pseudo_labels(ctx.grid, ctx.aoi.bounds, ctx.cache))[valid],
        pseudo_labels(ctx.grid, ctx.aoi.bounds, ctx.cache)[valid], 0)
    base[mine] = 0

    def fit(train_mine: np.ndarray):
        idx = sample_indices(y[train_mine], ctx.cfg.samples_per_class, rng)
        rows = train_mine[idx]
        other = sample_indices(base, ctx.cfg.samples_per_class, rng) if base.any() else np.array([], int)
        tx = np.concatenate([X[rows], X[other]])
        ty = np.concatenate([y[rows], base[other]])
        weight = np.concatenate([np.full(rows.size, 3.0), np.ones(other.size)])
        return make_model("random_forest", ctx.cfg).fit(tx, ty, sample_weight=weight)

    per_class = {c: len(set(group[y == c].tolist())) for c in present}
    if min(per_class.values()) >= 2:
        folds = GroupKFold(min(5, len(set(group[mine].tolist()))))
        truth, pred = [], []
        for tr, te in folds.split(mine, groups=group[mine]):
            if len(set(y[mine[tr]].tolist())) < 2:
                continue
            pred.append(fit(mine[tr]).predict(X[mine[te]]))
            truth.append(y[mine[te]])
        t, p = np.concatenate(truth), np.concatenate(pred)
        classes = sorted(set(t.tolist()) | set(p.tolist()))
        result["leave_polygons_out"] = classification_report(t, p, classes)
    else:
        result["leave_polygons_out"] = None
        result["note"] = "No evaluation: draw at least two polygons per class."
    model = fit(mine)
    out = ctx.out / "custom"
    cls = np.zeros(ctx.grid.shape, "uint8")
    cls[valid] = np.concatenate([model.predict(X[i:i + 500_000]) for i in range(0, len(X), 500_000)])
    write_cog(out / f"landcover_custom_{year}.tif", cls, ctx.grid, 0, dict(labels="user annotations"), class_colormap())
    result["areas_ha"] = {CLASSES[c][0]: round(float((cls == c).sum() * ctx.grid.pixel_area_ha), 1) for c in CLASSES}
    write_json(out / "report.json", result)
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
