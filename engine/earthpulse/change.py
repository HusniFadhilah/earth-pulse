"""Post-classification change, spectral change, persistence, areas and transition matrices."""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from .config import CLASSES


def common_mask(*maps) -> np.ndarray:
    """Pixels observed (class > 0) in every map. Clouds can therefore never count as change."""
    m = maps[0] > 0
    for other in maps[1:]:
        m &= other > 0
    return m


def class_areas(cls: np.ndarray, pixel_area_ha: float, mask: np.ndarray | None = None) -> dict[int, float]:
    v = cls[mask] if mask is not None else cls[cls > 0]
    counts = np.bincount(v.ravel(), minlength=max(CLASSES) + 1)
    return {c: round(float(counts[c] * pixel_area_ha), 2) for c in CLASSES}


def relative_change(a: float, b: float) -> float | None:
    return None if a == 0 else round((b - a) / a * 100, 2)


def transition_matrix(t1: np.ndarray, t2: np.ndarray, pixel_area_ha: float, mask=None) -> np.ndarray:
    """Hectares; rows = class at T1, columns = class at T2, ordered as CLASSES."""
    if t1.shape != t2.shape:
        raise ValueError("Maps must share the same analysis grid")
    m = common_mask(t1, t2) if mask is None else mask & common_mask(t1, t2)
    k = max(CLASSES) + 1
    counts = np.bincount(t1[m].astype(int) * k + t2[m].astype(int), minlength=k * k).reshape(k, k)
    ids = list(CLASSES)
    return counts[np.ix_(ids, ids)] * pixel_area_ha


def sieve_mask(mask: np.ndarray, min_px: int) -> np.ndarray:
    """Drop connected patches (8-neighbour) smaller than the minimum mapping unit."""
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    if n == 0:
        return mask
    sizes = np.bincount(lab.ravel())
    keep = sizes >= min_px
    keep[0] = False
    return keep[lab]


def transition_codes(t1, t2) -> np.ndarray:
    """10*from + to for changed pixels, 0 for unchanged, 255 where not comparable."""
    out = np.full(t1.shape, 255, "uint8")
    m = common_mask(t1, t2)
    out[m] = 0
    ch = m & (t1 != t2)
    out[ch] = t1[ch] * 10 + t2[ch]
    return out


def confident_change(pred1: dict, pred2: dict, threshold: float, min_px: int) -> np.ndarray:
    """Candidate changes: classes differ, both dates confident, patch at least the MMU."""
    a, b = pred1["cls"], pred2["cls"]
    with np.errstate(invalid="ignore"):
        m = common_mask(a, b) & (a != b) & (pred1["confidence"] >= threshold) & (pred2["confidence"] >= threshold)
    return sieve_mask(m, min_px)


def persistent_gain(preds: list[dict], target: int, threshold: float, min_px: int) -> np.ndarray:
    """Not `target` in the first two periods and `target` in the last two (needs >= 4 periods)."""
    if len(preds) < 4:
        raise ValueError("Persistence needs at least four periods")
    early, late = preds[:2], preds[-2:]
    m = common_mask(*[p["cls"] for p in preds])
    for p in early:
        m &= p["cls"] != target
    for p in late:
        m &= p["cls"] == target
    with np.errstate(invalid="ignore"):
        m &= (preds[-1]["confidence"] >= threshold) & (preds[0]["confidence"] >= threshold)
    return sieve_mask(m, min_px)


def patch_metrics(cls: np.ndarray, target: int, pixel_area_ha: float, res: float, mask: np.ndarray) -> dict:
    """Landscape metrics for one class, 8-neighbour patches, at the analysis resolution."""
    m = (cls == target) & mask
    lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    total_ha = float(mask.sum() * pixel_area_ha)
    if n == 0 or total_ha == 0:
        return dict(patches=0, patch_density_per_100ha=0.0, mean_patch_ha=0.0, largest_patch_index_pct=0.0,
                    edge_density_m_per_ha=0.0)
    sizes = np.bincount(lab.ravel())[1:] * pixel_area_ha
    edges = 0
    for axis in (0, 1):
        a = np.swapaxes(m, 0, axis)
        v = np.swapaxes(mask, 0, axis)
        edges += int(((a[1:] != a[:-1]) & v[1:] & v[:-1]).sum())
    return dict(patches=int(n), patch_density_per_100ha=round(n / total_ha * 100, 3),
                mean_patch_ha=round(float(sizes.mean()), 3),
                largest_patch_index_pct=round(float(sizes.max() / total_ha * 100), 2),
                edge_density_m_per_ha=round(edges * res / total_ha, 2))


def shannon_diversity(cls: np.ndarray, mask: np.ndarray) -> float:
    v = cls[mask & (cls > 0)]
    if v.size == 0:
        return 0.0
    p = np.bincount(v) / v.size
    p = p[p > 0]
    return round(float(-(p * np.log(p)).sum()), 4)
