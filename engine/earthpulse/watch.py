"""Simple, explainable change flags between two composites."""
from __future__ import annotations

import numpy as np


def _nd(a, b):
    with np.errstate(invalid="ignore", divide="ignore"):
        return (a - b) / (a + b)


def flag_changes(now: dict, base: dict, mask: np.ndarray, now_ndvi_p90: np.ndarray | None = None) -> dict:
    ndvi_now, ndvi_base = _nd(now["nir"], now["red"]), _nd(base["nir"], base["red"])
    ndbi_now, ndbi_base = _nd(now["swir16"], now["nir"]), _nd(base["swir16"], base["nir"])
    water = (_nd(now["green"], now["swir16"]) > 0) | (_nd(base["green"], base["swir16"]) > 0)
    comparable = mask & np.isfinite(ndvi_now) & np.isfinite(ndvi_base) & np.isfinite(ndbi_now) & np.isfinite(ndbi_base)
    with np.errstate(invalid="ignore"):
        loss = comparable & ~water & (ndvi_base > 0.5) & (ndvi_now < 0.3) & (ndvi_base - ndvi_now > 0.25)
        if now_ndvi_p90 is not None:
            # never green anywhere in the current window: drops fields that were merely between crops
            loss &= now_ndvi_p90 < 0.4
        construction = loss & (ndbi_now > -0.05) & (ndbi_now - ndbi_base > 0.1)
    return dict(comparable=comparable, vegetation_loss=loss, construction=construction)
