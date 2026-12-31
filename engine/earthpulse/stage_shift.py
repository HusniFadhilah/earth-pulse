"""Distribution shift: how far each period sits from the training year, per input band (PSI)."""
from __future__ import annotations

import numpy as np

from .composite import composite
from .config import dry_season
from .ext_common import load_context, write_json


def psi(ref: np.ndarray, other: np.ndarray, bins: int = 10) -> float:
    """Population stability index against the reference deciles. Zero means the same distribution."""
    edges = np.quantile(ref, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    a = np.histogram(ref, edges)[0] / ref.size + 1e-6
    b = np.histogram(other, edges)[0] / other.size + 1e-6
    return float(((b - a) * np.log(b / a)).sum())


def run(log=print) -> dict:
    ctx = load_context()
    cfg, grid = ctx.cfg, ctx.grid
    train = cfg.training_period

    def comp(label):
        return composite(ctx.aoi.bounds, dry_season(int(label)), grid, cfg, ctx.cache, lambda m: None)

    ref = comp(train)
    others = [p.label for p in cfg.periods if p.label != train]
    table: dict[str, dict[str, float]] = {}
    for label in others:
        other = comp(label)
        common = grid.mask & (ref["count"] > 0) & (other["count"] > 0)
        for band, x in ref["bands"].items():
            a, b = x[common], other["bands"][band][common]
            ok = np.isfinite(a) & np.isfinite(b)
            table.setdefault(band, {})[label] = round(psi(a[ok], b[ok]), 4)
        log(f"  PSI {label} vs {train} done")
    result = dict(reference=train, periods=others, psi=table,
                  rule="0.1 and 0.25 are a common rule of thumb for small and large shift, not a physical limit")
    write_json(ctx.out / "research" / "shift.json", result)
    return result
