"""Built-up expansion scenarios: a transition-potential model plus cellular-automata allocation."""
from __future__ import annotations

import numpy as np
from scipy import ndimage

WATER, BUILT = 1, 5


def neighbourhood(built: np.ndarray, size: int) -> np.ndarray:
    return ndimage.uniform_filter(built.astype("float32"), size)


def drivers(built: np.ndarray, cls: np.ndarray, elevation: np.ndarray, slope: np.ndarray, res: float) -> list:
    """Raster drivers of expansion, all computed from the map at the start of the step."""
    dist_built = ndimage.distance_transform_edt(~built).astype("float32") * res
    dist_water = ndimage.distance_transform_edt(cls != WATER).astype("float32") * res
    return [neighbourhood(built, 5), neighbourhood(built, 25), neighbourhood(built, 101),
            np.log1p(dist_built), np.log1p(dist_water), elevation, slope,
            (cls == 2).astype("float32"), (cls == 3).astype("float32"), (cls == 4).astype("float32"),
            (cls == 6).astype("float32")]


DRIVER_NAMES = ["built_share_50m", "built_share_250m", "built_share_1km", "log_distance_built",
                "log_distance_water", "elevation_m", "slope_pct", "is_trees", "is_other_vegetation",
                "is_cropland", "is_bare"]


def allocate(potential: np.ndarray, eligible: np.ndarray, n: int, rng, noise: float = 0.35) -> np.ndarray:
    """Convert the n eligible pixels with the highest perturbed potential (Gumbel noise on the logit)."""
    idx = np.flatnonzero(eligible)
    n = int(min(max(n, 0), idx.size))
    out = np.zeros(eligible.shape, bool)
    if n == 0:
        return out
    p = np.clip(potential.ravel()[idx], 1e-6, 1 - 1e-6)
    score = np.log(p / (1 - p)) + noise * rng.gumbel(size=idx.size)
    out.ravel()[idx[np.argpartition(score, -n)[-n:]]] = True
    return out


def figure_of_merit(observed: np.ndarray, simulated: np.ndarray) -> dict:
    hits = int((observed & simulated).sum())
    misses = int((observed & ~simulated).sum())
    false = int((~observed & simulated).sum())
    total = hits + misses + false
    return dict(hits=hits, misses=misses, false_alarms=false,
                figure_of_merit=round(hits / total, 4) if total else 0.0)
