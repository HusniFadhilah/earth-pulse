"""U-Net vs random forest on the same spatial folds and the same held-out test pixels."""
from __future__ import annotations

import time

import numpy as np
import torch

from . import deep
from .classify import block_ids, features, homogeneous, pseudo_labels
from .composite import composite
from .config import CLASSES, dry_season
from .ext_common import load_context, write_json
from .export import WebMapper, class_colormap, write_cog
from .metrics import classification_report
from sklearn.model_selection import GroupKFold

STEPS = 900


def spatial_setup(ctx, comp, labels):
    """Test pixels, blocks and training target shared by every deep model."""
    cfg, grid = ctx.cfg, ctx.grid
    # identical test pool and folds as classify.train_and_validate
    rng = np.random.default_rng(cfg.seed)
    _, valid = features(comp, grid.mask)
    y = labels[valid]
    blocks = block_ids(grid, cfg.block_size_m)
    vblocks = blocks[valid]
    labelled = np.flatnonzero(y > 0)
    pool = rng.choice(labelled, min(60_000, labelled.size), replace=False)
    trainable = np.where(valid & grid.mask & homogeneous(labels), labels, 0)
    present = np.array(sorted(c for c in CLASSES if (trainable == c).sum() >= 50))
    pool = pool[np.isin(y[pool], present)]
    index = np.full(max(CLASSES) + 1, deep.IGNORE, "uint8")
    index[present] = np.arange(len(present))
    target = index[trainable]
    pool_rc = np.flatnonzero(valid.ravel())[pool]

    return y, blocks, pool, pool_rc, present, target, vblocks


def run(log=print) -> dict:
    torch.set_num_threads(2)
    ctx = load_context()
    cfg, grid, px = ctx.cfg, ctx.grid, ctx.grid.pixel_area_ha
    out = ctx.out / "deep"
    out.mkdir(exist_ok=True)
    comps = {p.label: composite(ctx.aoi.bounds, p, grid, cfg, ctx.cache, lambda m: None)
             for p in (dry_season(int(q.label)) for q in cfg.periods)}
    comp = comps[cfg.training_period]
    labels = pseudo_labels(grid, ctx.aoi.bounds, ctx.cache)

    y, blocks, pool, pool_rc, present, target, vblocks = spatial_setup(ctx, comp, labels)
    raw = deep.stack_channels(comp)
    oof = np.zeros(len(pool), "uint8")
    folds = list(GroupKFold(cfg.n_folds).split(pool, groups=vblocks[pool]))
    t0 = time.time()
    for k, (_, te) in enumerate(folds):
        held = np.unique(vblocks[pool[te]])
        train_target = np.where(np.isin(blocks, held), deep.IGNORE, target).astype("uint8")
        mean, std = deep.normalisation(raw, train_target != deep.IGNORE)
        x = deep.normalise(raw, mean, std)
        model = deep.train(x, train_target, len(present), STEPS, seed=cfg.seed + k, log=log)
        proba = deep.predict_proba(model, x).reshape(len(present), -1)
        oof[te] = present[proba[:, pool_rc[te]].argmax(0)]
        log(f"  fold {k + 1}/{cfg.n_folds} done, {time.time() - t0:.0f}s")
    report = classification_report(y[pool], oof, present)
    log(f"  U-Net spatial CV: OA {report['overall_accuracy']:.3f} mIoU {report['mean_iou']:.3f}")

    mean, std = deep.normalisation(raw, target != deep.IGNORE)
    model = deep.train(deep.normalise(raw, mean, std), target, len(present), STEPS, seed=cfg.seed, log=log)
    torch.save(dict(state=model.state_dict(), classes=present.tolist(), channels=deep.CHANNELS,
                    mean=mean.tolist(), std=std.tolist(), base=24), out / "unet_semarang.pt")

    web = WebMapper(grid, out / "web")
    colors = {c: v[3] for c, v in CLASSES.items()}
    maps, rf = {}, {}
    for label, c in comps.items():
        x = deep.normalise(deep.stack_channels(c), mean, std)
        proba = deep.predict_proba(model, x)
        _, v = features(c, grid.mask)
        maps[label] = np.where(v, present[proba.argmax(0)], 0).astype("uint8")
        rf[label] = ctx.landcover(label)
    common = np.logical_and.reduce([m > 0 for m in maps.values()] + [m > 0 for m in rf.values()])
    periods, layers = [], {}
    for label, m in maps.items():
        periods.append(dict(label=label,
                            unet_ha={str(c): round(float(((m == c) & common).sum() * px), 1) for c in CLASSES},
                            rf_ha={str(c): round(float(((rf[label] == c) & common).sum() * px), 1) for c in CLASSES},
                            agreement_with_rf=round(float((m[common] == rf[label][common]).mean()), 4)))
        layers[label] = dict(landcover=web.categorical(f"unet_lc_{label}", m, colors))
        write_cog(out / "rasters" / f"unet_landcover_{label}.tif", m, grid, 0,
                  dict(model="U-Net (3 levels, 24 base filters)", labels="ESA WorldCover pseudo-labels"),
                  class_colormap())
    rf_report = ctx.summary()["validation"]["comparison"]["random_forest"]
    summary = dict(
        model=dict(name="U-Net", levels=3, base_filters=24, parameters=int(sum(p.numel() for p in model.parameters())),
                   channels=deep.CHANNELS, patch_px=64, batch=16, steps_per_fit=STEPS, framework=f"PyTorch {torch.__version__}",
                   train_seconds_total=round(time.time() - t0)),
        validation=dict(reference="ESA WorldCover 2021 pseudo-labels, NOT independent ground truth",
                        design=f"same {cfg.n_folds} spatial folds and {len(pool):,} test pixels as the random forest",
                        unet=report, random_forest=rf_report),
        periods=periods, layers=layers, corners=web.corners, common_ha=round(float(common.sum() * px), 1))
    write_json(out / "deep.json", summary)
    return summary
