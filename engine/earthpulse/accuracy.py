"""Stratified accuracy assessment and area estimation (Olofsson et al., 2014)."""
from __future__ import annotations

import numpy as np


def assess(counts, mapped_area_ha) -> dict:
    """counts[i][j]: sample units mapped as class i whose reference label is j.

    mapped_area_ha[i] is the mapped area of stratum i. Strata need at least two labelled units for a
    standard error; a stratum with none makes the area-weighted estimates undefined.
    """
    n = np.asarray(counts, float)
    area = np.asarray(mapped_area_ha, float)
    rows = n.sum(1)
    if np.any((rows < 2) & (area > 0)):
        raise ValueError("Every mapped class needs at least two labelled sample points")
    total = area.sum()
    w = area / total
    use = rows > 1
    share = np.zeros_like(n)
    share[use] = n[use] / rows[use, None]
    p = w[:, None] * share
    col = p.sum(0)
    var_h = np.zeros_like(n)
    var_h[use] = share[use] * (1 - share[use]) / (rows[use, None] - 1)

    users = np.diag(share)
    producers = np.divide(np.diag(p), col, out=np.zeros(len(col)), where=col > 0)
    overall = float(np.trace(p))
    se_overall = float(np.sqrt(np.sum(w ** 2 * np.diag(var_h))))
    se_users = np.sqrt(np.diag(var_h))
    se_prop = np.sqrt(np.sum(w[:, None] ** 2 * var_h, axis=0))

    se_prod = np.zeros(len(col))
    for j in range(len(col)):
        if col[j] <= 0 or not use[j]:
            continue
        nj = np.sum(np.where(use, area * share[:, j], 0))  # estimated reference total
        t1 = area[j] ** 2 * (1 - producers[j]) ** 2 * var_h[j, j]
        others = [i for i in range(len(col)) if i != j and use[i]]
        t2 = producers[j] ** 2 * sum(area[i] ** 2 * var_h[i, j] for i in others)
        se_prod[j] = np.sqrt((t1 + t2) / nj ** 2)
    ci = 1.96
    return dict(
        overall=dict(value=overall, ci95=ci * se_overall),
        users=[dict(value=float(v), ci95=float(ci * s)) for v, s in zip(users, se_users)],
        producers=[dict(value=float(v), ci95=float(ci * s)) for v, s in zip(producers, se_prod)],
        adjusted_area_ha=[dict(value=float(c * total), ci95=float(ci * s * total), mapped=float(a))
                          for c, s, a in zip(col, se_prop, area)],
        error_matrix_area_proportions=p.tolist(), n=int(n.sum()))
