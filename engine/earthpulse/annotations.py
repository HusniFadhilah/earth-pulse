"""Turn polygons drawn in the web app into label rasters on the analysis grid."""
from __future__ import annotations

import numpy as np
from rasterio.features import rasterize
from shapely.geometry import shape

from .config import CLASSES
from .grid import Grid, to_crs


def rasterise(features: list[dict], grid: Grid) -> tuple[np.ndarray, np.ndarray]:
    """(class raster, polygon-number raster). Later polygons overwrite earlier ones."""
    if len(features) > 5000:
        raise ValueError("Too many polygons")
    classes, numbers = [], []
    for i, f in enumerate(features, 1):
        geom = shape(f["geometry"])
        c = int(f["properties"]["class"])
        if geom.geom_type not in ("Polygon", "MultiPolygon") or c not in CLASSES or not geom.is_valid:
            raise ValueError(f"Feature {i}: need a valid polygon with a known class")
        projected = to_crs(geom, grid.crs)
        classes.append((projected, c))
        numbers.append((projected, i))
    kw = dict(out_shape=grid.shape, transform=grid.transform, fill=0)
    return rasterize(classes, dtype="uint8", **kw), rasterize(numbers, dtype="int32", **kw)
