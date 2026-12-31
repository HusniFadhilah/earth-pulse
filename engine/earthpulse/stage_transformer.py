"""SegFormer-style transformer on the same spatial folds and test pixels as the U-Net and random forest."""
from __future__ import annotations

import json
import time

import numpy as np
import torch
from sklearn.model_selection import GroupKFold

from . import deep
from .classify import features, pseudo_labels
from .composite import composite
from .config import CLASSES, dry_season
from .ext_common import load_context, write_json
from .metrics import classification_report
from .stage_deep import STEPS, spatial_setup

LR = 2e-3
TILE, MARGIN = 64, 8        # infer at the training patch size so attention sees the same context


def run(log=print) -> dict:
    torch.set_num_threads(2)
    ctx = load_context()
    cfg, grid, px = ctx.cfg, ctx.grid, ctx.grid.pixel_area_ha
    out = ctx.out / "deep"
    comps = {p.label: composite(ctx.aoi.bounds, p, grid, cfg, ctx.cache, lambda m: None)
             for p in (dry_season(int(q.label)) for q in cfg.periods)}
    comp = comps[cfg.training_period]
    labels = pseudo_labels(grid, ctx.aoi.bounds, ctx.cache)
    y, blocks, pool, pool_rc, present, target, vblocks = spatial_setup(ctx, comp, labels)

    raw = deep.stack_channels(comp)
    oof = np.zeros(len(pool), "uint8")
    t0 = time.time()
    for k, (_, te) in enumerate(GroupKFold(cfg.n_folds).split(pool, groups=vblocks[pool])):
        held = np.unique(vblocks[pool[te]])
        train_target = np.where(np.isin(blocks, held), deep.IGNORE, target).astype("uint8")
        mean, std = deep.normalisation(raw, train_target != deep.IGNORE)
        x = deep.normalise(raw, mean, std)
        model = deep.train(x, train_target, len(present), STEPS, seed=cfg.seed + k, log=log,
                           factory=deep.MiniSegFormer, lr=LR)
        proba = deep.predict_proba(model, x, TILE, MARGIN).reshape(len(present), -1)
        oof[te] = present[proba[:, pool_rc[te]].argmax(0)]
        log(f"  fold {k + 1}/{cfg.n_folds} done, {time.time() - t0:.0f}s")
    report = classification_report(y[pool], oof, present)
    log(f"  transformer spatial CV: OA {report['overall_accuracy']:.3f} mIoU {report['mean_iou']:.3f}")

    mean, std = deep.normalisation(raw, target != deep.IGNORE)
    model = deep.train(deep.normalise(raw, mean, std), target, len(present), STEPS, seed=cfg.seed, log=log,
                       factory=deep.MiniSegFormer, lr=LR)
    torch.save(dict(state=model.state_dict(), classes=present.tolist(), channels=deep.CHANNELS,
                    mean=mean.tolist(), std=std.tolist()), out / "segformer_semarang.pt")

    maps = {}
    for label, c in comps.items():
        x = deep.normalise(deep.stack_channels(c), mean, std)
        _, v = features(c, grid.mask)
        maps[label] = np.where(v, present[deep.predict_proba(model, x, TILE, MARGIN).argmax(0)], 0).astype("uint8")
    rf = {label: ctx.landcover(label) for label in maps}
    common = np.logical_and.reduce([m > 0 for m in maps.values()] + [m > 0 for m in rf.values()])
    periods = [dict(label=label,
                    transformer_ha={str(c): round(float(((m == c) & common).sum() * px), 1) for c in CLASSES},
                    agreement_with_rf=round(float((m[common] == rf[label][common]).mean()), 4))
               for label, m in maps.items()]
    previous = json.loads((out / "deep.json").read_text())["validation"]
    result = dict(
        model=dict(name="SegFormer-style transformer", pretrained=False,
                   parameters=int(sum(p.numel() for p in model.parameters())), channels=deep.CHANNELS,
                   patch_px=TILE, batch=16, steps_per_fit=STEPS, learning_rate=LR,
                   framework=f"PyTorch {torch.__version__}", train_seconds_total=round(time.time() - t0)),
        validation=dict(reference="ESA WorldCover 2021 pseudo-labels, NOT independent ground truth",
                        design=f"same {cfg.n_folds} spatial folds and {len(pool):,} test pixels as U-Net and random forest",
                        transformer=report,
                        unet_mean_iou=previous["unet"]["mean_iou"], unet_oa=previous["unet"]["overall_accuracy"],
                        rf_mean_iou=previous["random_forest"]["mean_iou"],
                        rf_oa=previous["random_forest"]["overall_accuracy"]),
        periods=periods)
    write_json(out / "segformer.json", result)
    return result
