"""Flood candidates from Sentinel-1: new open water on a pass, relative to a dry-season baseline."""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from .change import sieve_mask


def smooth_db(vh_db: np.ndarray, size: int = 3) -> np.ndarray:
    """Median filter against speckle; pixels without an observation stay NaN."""
    out = ndimage.median_filter(np.where(np.isfinite(vh_db), vh_db, 0.0), size)
    return np.where(np.isfinite(vh_db), out, np.nan)


def candidates(event_db: np.ndarray, baseline_db: np.ndarray, allowed: np.ndarray, water_db: float,
               drop_db: float = 3.0, min_px: int = 10) -> np.ndarray:
    """Water-like on the event pass, clearly darker than usual, and not normally water.

    Open water reflects the radar pulse away. Water under trees or between buildings can instead
    brighten the return and is not detected by this rule.
    """
    e, b = smooth_db(event_db), smooth_db(baseline_db)
    with np.errstate(invalid="ignore"):
        new_water = (e < water_db) & (b >= water_db) & (b - e >= drop_db)
    return sieve_mask(new_water & allowed, min_px) & allowed
