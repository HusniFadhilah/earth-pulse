"""Extra segmentation models (transformer, DeepLab) on the same spatial folds and test pixels as the U-Net."""
from __future__ import annotations

import json
import time
from functools import partial

import numpy as np
import torch
from sklearn.model_selection import GroupKFold

from . import deep, prithvi
from .classify import features, pseudo_labels
from .composite import composite
from .config import CLASSES, dry_season
from .ext_common import load_context, write_json
from .export import WebMapper
from .metrics import classification_report
from .stage_deep import STEPS, spatial_setup

MODELS = dict(
    transformer=dict(file="segformer", factory=deep.MiniSegFormer, lr=2e-3, name="SegFormer-style transformer"),
    deeplab=dict(file="deeplab", factory=deep.MiniDeepLab, lr=3e-3, name="DeepLabV3+-style network"),
    prithvi=dict(file="prithvi", factory=prithvi.PrithviSeg, lr=3e-3, pretrained=True,
                 normalisation=prithvi.normalisation, name="Prithvi-EO 2.0 tiny (fine-tuned)"),
    # same architecture without the pretrained weights: shows what pretraining itself adds
    prithvi_scratch=dict(file="prithvi_scratch", factory=partial(prithvi.PrithviSeg, weights=None), lr=3e-3,
                         normalisation=prithvi.normalisation, name="Same network, random initialisation"))
TILE, MARGIN = 64, 8        # infer at the training patch size so attention sees the same context


def predict_maps(model, comps, grid, present, mean, std) -> dict:
    maps = {}
    for label, c in comps.items():
        x = deep.normalise(deep.stack_channels(c), mean, std)
        _, v = features(c, grid.mask)
        maps[label] = np.where(v, present[deep.predict_proba(model, x, TILE, MARGIN).argmax(0)], 0).astype("uint8")
    return maps


def web_layers(key: str, maps: dict, grid, out) -> tuple[dict, list]:
    web = WebMapper(grid, out / "web")
    colors = {c: v[3] for c, v in CLASSES.items()}
    layers = {label: dict(landcover=web.categorical(f"{MODELS[key]['file']}_lc_{label}", m, colors))
              for label, m in maps.items()}
    return layers, web.corners


def composites(ctx) -> dict:
    return {p.label: composite(ctx.aoi.bounds, p, ctx.grid, ctx.cfg, ctx.cache, lambda m: None)
            for p in (dry_season(int(q.label)) for q in ctx.cfg.periods)}


def run(log=print, key: str = "transformer") -> dict:
    torch.set_num_threads(2)
    spec = MODELS[key]
    ctx = load_context()
    cfg, grid, px = ctx.cfg, ctx.grid, ctx.grid.pixel_area_ha
    out = ctx.out / "deep"
    comps = composites(ctx)
    comp = comps[cfg.training_period]
    labels = pseudo_labels(grid, ctx.aoi.bounds, ctx.cache)
    y, blocks, pool, pool_rc, present, target, vblocks = spatial_setup(ctx, comp, labels)

    raw = deep.stack_channels(comp)
    normalisation = spec.get("normalisation", deep.normalisation)
    oof = np.zeros(len(pool), "uint8")
    t0 = time.time()
    for k, (_, te) in enumerate(GroupKFold(cfg.n_folds).split(pool, groups=vblocks[pool])):
        held = np.unique(vblocks[pool[te]])
        train_target = np.where(np.isin(blocks, held), deep.IGNORE, target).astype("uint8")
        mean, std = normalisation(raw, train_target != deep.IGNORE)
        x = deep.normalise(raw, mean, std)
        model = deep.train(x, train_target, len(present), STEPS, seed=cfg.seed + k, log=log,
                           factory=spec["factory"], lr=spec["lr"])
        proba = deep.predict_proba(model, x, TILE, MARGIN).reshape(len(present), -1)
        oof[te] = present[proba[:, pool_rc[te]].argmax(0)]
        log(f"  fold {k + 1}/{cfg.n_folds} done, {time.time() - t0:.0f}s")
    report = classification_report(y[pool], oof, present)
    log(f"  {key} spatial CV: OA {report['overall_accuracy']:.3f} mIoU {report['mean_iou']:.3f}")

    mean, std = normalisation(raw, target != deep.IGNORE)
    model = deep.train(deep.normalise(raw, mean, std), target, len(present), STEPS, seed=cfg.seed, log=log,
                       factory=spec["factory"], lr=spec["lr"])
    torch.save(dict(state=model.state_dict(), classes=present.tolist(), channels=deep.CHANNELS,
                    mean=mean.tolist(), std=std.tolist()), out / f"{spec['file']}_semarang.pt")

    maps = predict_maps(model, comps, grid, present, mean, std)
    rf = {label: ctx.landcover(label) for label in maps}
    common = np.logical_and.reduce([m > 0 for m in maps.values()] + [m > 0 for m in rf.values()])
    periods = [{"label": label,
                f"{key}_ha": {str(c): round(float(((m == c) & common).sum() * px), 1) for c in CLASSES},
                "agreement_with_rf": round(float((m[common] == rf[label][common]).mean()), 4)}
               for label, m in maps.items()]
    previous = json.loads((out / "deep.json").read_text())["validation"]
    layers, corners = web_layers(key, maps, grid, out)
    result = dict(
        model=dict(name=spec["name"], pretrained=spec.get("pretrained", False),
                   parameters=int(sum(p.numel() for p in model.parameters())), channels=deep.CHANNELS,
                   patch_px=TILE, batch=16, steps_per_fit=STEPS, learning_rate=spec["lr"],
                   framework=f"PyTorch {torch.__version__}", train_seconds_total=round(time.time() - t0)),
        validation={"reference": "ESA WorldCover 2021 pseudo-labels, NOT independent ground truth",
                    "design": f"same {cfg.n_folds} spatial folds and {len(pool):,} test pixels as U-Net and random forest",
                    key: report,
                    "unet_mean_iou": previous["unet"]["mean_iou"], "unet_oa": previous["unet"]["overall_accuracy"],
                    "rf_mean_iou": previous["random_forest"]["mean_iou"],
                    "rf_oa": previous["random_forest"]["overall_accuracy"]},
        periods=periods, layers=layers, corners=corners)
    write_json(out / f"{spec['file']}.json", result)
    return result
