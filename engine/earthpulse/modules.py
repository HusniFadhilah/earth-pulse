"""Pure calculations for the Heat, Water and Urban modules."""
from __future__ import annotations

import numpy as np
from scipy import ndimage


def heat_stats(lst: dict[str, np.ndarray], land: np.ndarray, quantile: float = 0.9, min_periods: int = 4):
    """Per period: anomaly from the city land median, and the hottest decile.

    Anomalies compare places within one composite, so different scene dates between periods do not shift them.
    A persistent hotspot is in the hottest decile in at least `min_periods` periods.
    """
    common = land & np.logical_and.reduce([np.isfinite(v) for v in lst.values()])
    if not common.any():
        raise ValueError("no land pixel observed in every period")
    anomaly = {k: np.where(common, v - np.median(v[common]), np.nan) for k, v in lst.items()}
    hot = {k: common & (v >= np.quantile(v[common], quantile)) for k, v in lst.items()}
    persistent = sum(h.astype("uint8") for h in hot.values()) >= min_periods
    return anomaly, hot, persistent, common


def water_classes(optical: dict[str, np.ndarray], radar: dict[str, np.ndarray], observed: np.ndarray):
    """Water counts only where optical and radar agree. New/lost require both sensors to agree on the other date too."""
    years = list(optical)
    both = {y: optical[y] & radar[y] & observed for y in years}
    count = sum(both[y].astype("uint8") for y in years)
    first, last = years[0], years[-1]
    return dict(both=both, permanent=count == len(years), intermittent=(count > 0) & (count < len(years)),
                new=both[last] & ~optical[first] & ~radar[first], lost=both[first] & ~optical[last] & ~radar[last])


def expansion_types(new: np.ndarray, old: np.ndarray) -> np.ndarray:
    """Landscape expansion index (Liu et al. 2010) on raster patches.

    For each new patch, the share of its one-pixel ring that was already built: more than half is infill (1),
    some is edge expansion (2), none is outlying (3). Pixels outside new patches are 0.
    """
    square = np.ones((3, 3), bool)
    labels, _ = ndimage.label(new, structure=square)
    out = np.zeros(new.shape, "uint8")
    for i, sl in enumerate(ndimage.find_objects(labels), 1):
        win = tuple(slice(max(s.start - 1, 0), min(s.stop + 1, n)) for s, n in zip(sl, new.shape))
        patch = labels[win] == i
        ring = ndimage.binary_dilation(patch, structure=square) & (labels[win] == 0)
        share = old[win][ring].mean() if ring.any() else 0.0
        out[win][patch] = 1 if share > 0.5 else 2 if share > 0 else 3
    return out


def green_access(green: np.ndarray, built: np.ndarray, pixel_m: float, min_patch_px: int, max_dist_m: float):
    """Green patches of at least `min_patch_px`, and the built pixels within `max_dist_m` (straight line) of one."""
    labels, n = ndimage.label(green, structure=np.ones((3, 3), bool))
    sizes = np.bincount(labels.ravel(), minlength=n + 1)
    sizes[0] = 0
    patches = sizes[labels] >= min_patch_px
    if not patches.any():
        return patches, np.zeros_like(built), built.copy()
    near = built & (ndimage.distance_transform_edt(~patches) * pixel_m <= max_dist_m)
    return patches, near, built & ~near


def paddy_cycles(vh_db: np.ndarray, days: np.ndarray, flood_db: float = -19.0, rise_db: float = 6.0,
                 window: tuple[int, int] = (20, 100), gap_days: int = 90) -> np.ndarray:
    """Count flood-then-growth events per pixel in a radar time series shaped (time, rows, cols).

    An event starts at a low (flooded) VH value that rises by at least `rise_db` within `window` days.
    Events closer than `gap_days` count once. This is the usual paddy signature, not a confirmed crop map.
    """
    count = np.zeros(vh_db.shape[1:], "uint8")
    last = np.full(vh_db.shape[1:], -10**6, "int32")
    for i, day in enumerate(days):
        later = (days >= day + window[0]) & (days <= day + window[1])
        if not later.any():
            continue
        peak = np.nanmax(np.where(np.isfinite(vh_db[later]), vh_db[later], -99.0), axis=0)
        event = (vh_db[i] < flood_db) & (peak - vh_db[i] >= rise_db) & (day - last >= gap_days)
        count += event
        last[event] = day
    return count


def persistent_shift(a1: np.ndarray, a2: np.ndarray, b1: np.ndarray, b2: np.ndarray) -> np.ndarray:
    """True where the property is absent in both early maps and present in both late maps."""
    return ~a1 & ~a2 & b1 & b2
