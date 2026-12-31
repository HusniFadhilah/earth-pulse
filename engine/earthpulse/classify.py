"""Features, pseudo-label sampling, spatially blocked validation, calibration and prediction."""
from __future__ import annotations

import numpy as np
from rasterio.enums import Resampling
from scipy import ndimage, optimize
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .composite import grid_key, read_on_grid
from .config import BANDS, CLASSES, WORLDCOVER_MAP, WORLDCOVER_URL, RunConfig
from .indices import compute
from .metrics import classification_report, expected_calibration_error

FEATURES = list(BANDS) + ["ndvi", "mndwi", "ndbi", "ndvi_p10", "ndvi_p90", "ndvi_mean5", "ndvi_std5"]


def features(comp: dict, mask: np.ndarray):
    """(n_valid_pixels, n_features) matrix and the boolean raster it came from."""
    b = comp["bands"]
    ndvi = compute("ndvi", b)
    filled = np.nan_to_num(ndvi, nan=0.0)
    mean5 = ndimage.uniform_filter(filled, 5)
    std5 = np.sqrt(np.maximum(ndimage.uniform_filter(filled * filled, 5) - mean5 * mean5, 0))
    layers = [b[n] for n in BANDS] + [ndvi, compute("mndwi", b), compute("ndbi", b),
                                      comp["ndvi_p10"], comp["ndvi_p90"], mean5, std5]
    valid = mask & (comp["count"] > 0)
    for lyr in layers:
        valid &= np.isfinite(lyr)
    X = np.stack([lyr[valid] for lyr in layers], axis=1).astype("float32")
    return X, valid


def worldcover_tiles(bounds_lonlat) -> list[str]:
    minx, miny, maxx, maxy = bounds_lonlat
    tiles = []
    for lat in range(int(np.floor(miny / 3) * 3), int(np.floor(maxy / 3) * 3) + 1, 3):
        for lon in range(int(np.floor(minx / 3) * 3), int(np.floor(maxx / 3) * 3) + 1, 3):
            tiles.append(f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}")
    return tiles


def pseudo_labels(grid, bounds_lonlat, cache) -> np.ndarray:
    """ESA WorldCover 2021 harmonised to the Earth Pulse taxonomy (0 = unlabelled)."""
    out = np.zeros(grid.shape, "uint8")
    for tile in worldcover_tiles(bounds_lonlat):
        raw = read_on_grid(WORLDCOVER_URL.format(tile=tile), grid, Resampling.nearest,
                           cache / grid_key(grid) / f"worldcover_{tile}.npz")
        for src, dst in WORLDCOVER_MAP.items():
            out[raw == src] = dst
    return out


def block_ids(grid, block_m: int) -> np.ndarray:
    step = max(int(round(block_m / grid.res)), 1)
    rows, cols = np.indices(grid.shape)
    return (rows // step) * (grid.width // step + 1) + cols // step


def homogeneous(labels: np.ndarray) -> np.ndarray:
    """Pixels whose 3x3 neighbourhood has a single label; trims mixed boundary pixels."""
    return ndimage.maximum_filter(labels, 3) == ndimage.minimum_filter(labels, 3)


def sample_indices(y: np.ndarray, per_class: int, rng) -> np.ndarray:
    idx = []
    for c in CLASSES:
        pool = np.flatnonzero(y == c)
        if pool.size:
            idx.append(rng.choice(pool, min(per_class, pool.size), replace=False))
    return np.concatenate(idx)


def make_model(name: str, cfg: RunConfig, seed: int | None = None, trees: int | None = None):
    seed = cfg.seed if seed is None else seed
    if name == "logistic_regression":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=600, class_weight="balanced"))
    if name == "gradient_boosting":
        return HistGradientBoostingClassifier(max_iter=120, learning_rate=0.08, class_weight="balanced",
                                              early_stopping=False, random_state=seed)
    if name == "random_forest":
        return RandomForestClassifier(n_estimators=trees or cfg.n_trees, min_samples_leaf=cfg.min_leaf,
                                      class_weight="balanced_subsample", n_jobs=-1, random_state=seed)
    raise KeyError(name)


def apply_temperature(p: np.ndarray, t: float) -> np.ndarray:
    logp = np.log(np.clip(p, 1e-6, 1.0)) / t
    logp -= logp.max(axis=1, keepdims=True)
    q = np.exp(logp)
    return (q / q.sum(axis=1, keepdims=True)).astype("float32")


def fit_temperature(p: np.ndarray, y_idx: np.ndarray) -> float:
    def nll(t):
        q = apply_temperature(p, t)
        return -np.mean(np.log(np.clip(q[np.arange(len(y_idx)), y_idx], 1e-9, 1)))
    return float(optimize.minimize_scalar(nll, bounds=(0.25, 5.0), method="bounded").x)


def train_and_validate(comp: dict, labels: np.ndarray, grid, cfg: RunConfig, log=print) -> dict:
    """Spatial block cross-validation against pseudo-labels, then a final model.

    Training folds use class-balanced, boundary-trimmed pixels. Test pixels are a random draw
    of *all* labelled pixels (boundaries included) from held-out blocks, so scores are not
    flattered by easy pixels. None of this is independent ground truth.
    """
    rng = np.random.default_rng(cfg.seed)
    X, valid = features(comp, grid.mask)
    y = labels[valid]
    blocks = block_ids(grid, cfg.block_size_m)[valid]
    pure = homogeneous(labels)[valid]

    labelled = np.flatnonzero(y > 0)
    pool = rng.choice(labelled, min(60_000, labelled.size), replace=False)  # evaluation pool
    trainable = np.where(pure, y, 0)
    present = np.array(sorted(c for c in CLASSES if (trainable == c).sum() >= 50))
    trainable = np.where(np.isin(trainable, present), trainable, 0)
    pool = pool[np.isin(y[pool], present)]
    n_blocks = len(np.unique(blocks[pool]))
    if len(present) < 2 or n_blocks < cfg.n_folds:
        raise RuntimeError("Not enough labelled classes or spatial blocks to validate in this AOI")

    folds = list(GroupKFold(cfg.n_folds).split(pool, groups=blocks[pool]))
    comparison, oof_rf = {}, None
    for name in ("logistic_regression", "gradient_boosting", "random_forest"):
        oof = np.zeros((len(pool), len(present)), "float32")
        for tr_blocks_idx, te_idx in folds:
            held = np.unique(blocks[pool[te_idx]])
            train_y = np.where(np.isin(blocks, held), 0, trainable)
            idx = sample_indices(train_y, cfg.samples_per_class, rng)
            m = make_model(name, cfg).fit(X[idx], y[idx])
            proba = m.predict_proba(X[pool[te_idx]])
            oof[np.ix_(te_idx, np.searchsorted(present, m.classes_))] = proba
        pred = present[oof.argmax(1)]
        comparison[name] = classification_report(y[pool], pred, present)
        log(f"  spatial CV {name}: OA {comparison[name]['overall_accuracy']:.3f} "
            f"mIoU {comparison[name]['mean_iou']:.3f}")
        if name == "random_forest":
            oof_rf = oof

    # Calibrate on even blocks, evaluate calibration on odd blocks.
    y_idx = np.searchsorted(present, y[pool])
    fit_half = blocks[pool] % 2 == 0
    t = fit_temperature(oof_rf[fit_half], y_idx[fit_half])
    raw, cal = oof_rf[~fit_half], apply_temperature(oof_rf[~fit_half], t)
    correct = raw.argmax(1) == y_idx[~fit_half]
    before = expected_calibration_error(raw.max(1), correct)
    candidate = expected_calibration_error(cal.max(1), correct)
    applied = candidate < before
    calibration = dict(
        temperature=round(t, 3) if applied else 1.0, candidate_temperature=round(t, 3), applied=bool(applied),
        ece_before=round(before, 4), ece_after=round(candidate if applied else before, 4),
        ece_candidate=round(candidate, 4),
        reliability=_reliability(cal.max(1) if applied else raw.max(1), correct))
    if not applied:
        t = 1.0  # scaling did not help on held-out blocks, so probabilities are left as they are

    # Geographic transfer: train on one half of the city, test on the other.
    rows = np.indices(grid.shape)[0][valid]
    split = int(np.median(rows[pool]))
    transfer = {}
    for label, train_side in (("train_north_test_south", rows < split), ("train_south_test_north", rows >= split)):
        buffer = np.abs(rows - split) < 25  # 250 m buffer
        idx = sample_indices(np.where(train_side & ~buffer, trainable, 0), cfg.samples_per_class, rng)
        te = pool[~train_side[pool] & ~buffer[pool]]
        m = make_model("random_forest", cfg).fit(X[idx], y[idx])
        transfer[label] = classification_report(y[te], m.predict(X[te]), present)

    idx = sample_indices(trainable, cfg.samples_per_class, rng)
    model = make_model("random_forest", cfg).fit(X[idx], y[idx])
    ensemble = _block_bootstrap(X, y, trainable, blocks, present, cfg, rng)

    support = {int(c): int((y[idx] == c).sum()) for c in present}
    importance = sorted(zip(FEATURES, model.feature_importances_.round(4).tolist()), key=lambda kv: -kv[1])
    return dict(
        model=model, ensemble=ensemble, temperature=t, classes=present,
        validation=dict(
            reference="ESA WorldCover 2021 v200 (pseudo-labels, NOT independent ground truth)",
            design=f"{cfg.n_folds}-fold GroupKFold on {cfg.block_size_m} m spatial blocks; "
                   f"{len(pool):,} randomly drawn test pixels from {n_blocks} blocks",
            comparison=comparison, calibration=calibration, geographic_transfer=transfer,
            training_samples=support, feature_importance=importance))


def _reliability(conf, correct, bins: int = 10):
    edges = np.linspace(0, 1, bins + 1)
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.sum():
            out.append(dict(confidence=round(float(conf[m].mean()), 3),
                            agreement=round(float(correct[m].mean()), 3), n=int(m.sum())))
    return out


def _block_bootstrap(X, y, trainable, blocks, present, cfg, rng):
    """Small forests, each fitted on spatial blocks resampled with replacement."""
    ids = np.unique(blocks[trainable > 0])
    order = np.argsort(blocks, kind="stable")
    starts = np.searchsorted(blocks[order], ids, "left")
    stops = np.searchsorted(blocks[order], ids, "right")
    models = []
    for k in range(cfg.ensemble_size):
        picks = rng.integers(0, len(ids), len(ids))
        rows = np.concatenate([order[starts[i]:stops[i]] for i in picks])
        ty = trainable[rows]
        idx = []
        for c in present:
            pool = rows[ty == c]
            if pool.size:
                idx.append(rng.choice(pool, min(cfg.samples_per_class, pool.size), replace=False))
        idx = np.concatenate(idx)
        models.append(make_model("random_forest", cfg, seed=cfg.seed + k + 1, trees=30).fit(X[idx], y[idx]))
    return models


def predict(trained: dict, comp: dict, grid, chunk: int = 200_000) -> dict:
    """Class map (0 = no observation), calibrated confidence, entropy and runner-up class."""
    X, valid = features(comp, grid.mask)
    classes = trained["classes"]
    n = X.shape[0]
    cls, second = np.zeros(n, "uint8"), np.zeros(n, "uint8")
    conf, ent = np.zeros(n, "float32"), np.zeros(n, "float32")
    for s in range(0, n, chunk):
        p = apply_temperature(trained["model"].predict_proba(X[s:s + chunk]), trained["temperature"])
        order = np.argsort(p, axis=1)
        cls[s:s + chunk] = classes[order[:, -1]]
        second[s:s + chunk] = classes[order[:, -2]]
        conf[s:s + chunk] = p.max(1)
        ent[s:s + chunk] = -(p * np.log(np.clip(p, 1e-9, 1))).sum(1) / np.log(len(classes))

    def raster(v, dtype, fill):
        out = np.full(grid.shape, fill, dtype)
        out[valid] = v
        return out

    # Block-bootstrap area shares on a fixed random pixel sample.
    rng = np.random.default_rng(0)
    sample = rng.choice(n, min(60_000, n), replace=False)
    shares = []
    for m in trained["ensemble"]:
        pred = m.predict(X[sample])
        shares.append([float((pred == c).mean()) for c in classes])

    return dict(cls=raster(cls, "uint8", 0), second=raster(second, "uint8", 0),
                confidence=raster(conf, "float32", np.nan), entropy=raster(ent, "float32", np.nan),
                valid=valid, ensemble_shares=np.array(shares))
