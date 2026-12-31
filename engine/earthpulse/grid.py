"""Analysis grid: a metric (UTM) grid snapped to the resolution, plus AOI mask and areas."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from affine import Affine
from pyproj import CRS, Transformer
from rasterio.features import geometry_mask
from shapely.geometry import mapping, shape
from shapely.ops import transform as shp_transform
from shapely.ops import unary_union


def utm_crs(lon: float, lat: float) -> CRS:
    zone = int((lon + 180) // 6) + 1
    return CRS.from_epsg((32600 if lat >= 0 else 32700) + zone)


def load_aoi(geojson: dict):
    """Accept a Geometry, Feature or FeatureCollection; return a valid lon/lat (multi)polygon."""
    kind = geojson.get("type")
    if kind == "FeatureCollection":
        geoms = [shape(f["geometry"]) for f in geojson.get("features", []) if f.get("geometry")]
    elif kind == "Feature":
        geoms = [shape(geojson["geometry"])]
    else:
        geoms = [shape(geojson)]
    polys = [g for g in geoms if g.geom_type in ("Polygon", "MultiPolygon")]
    if not polys:
        raise ValueError("AOI must contain at least one polygon")
    geom = unary_union([g if g.is_valid else g.buffer(0) for g in polys])
    minx, miny, maxx, maxy = geom.bounds
    if not (-180 <= minx < maxx <= 180 and -80 <= miny < maxy <= 84):
        raise ValueError("AOI coordinates must be WGS84 longitude/latitude")
    return geom


@dataclass
class Grid:
    crs: CRS
    transform: Affine
    width: int
    height: int
    mask: np.ndarray  # True inside the AOI

    @property
    def res(self) -> float:
        return self.transform.a

    @property
    def pixel_area_ha(self) -> float:
        return abs(self.transform.a * self.transform.e) / 10_000.0

    @property
    def shape(self) -> tuple[int, int]:
        return self.height, self.width

    def profile(self, dtype: str, nodata, count: int = 1) -> dict:
        return dict(driver="GTiff", crs=self.crs.to_wkt(), transform=self.transform,
                    width=self.width, height=self.height, count=count, dtype=dtype, nodata=nodata)


def to_crs(geom, crs: CRS, src: int = 4326):
    t = Transformer.from_crs(src, crs, always_xy=True)
    return shp_transform(t.transform, geom)


def make_grid(aoi_lonlat, res: float = 10.0, max_pixels: int = 12_000_000) -> Grid:
    c = aoi_lonlat.centroid
    crs = utm_crs(c.x, c.y)
    g = to_crs(aoi_lonlat, crs)
    minx, miny, maxx, maxy = g.bounds
    minx, miny = math.floor(minx / res) * res, math.floor(miny / res) * res
    maxx, maxy = math.ceil(maxx / res) * res, math.ceil(maxy / res) * res
    width, height = int(round((maxx - minx) / res)), int(round((maxy - miny) / res))
    if width * height > max_pixels:
        raise ValueError(f"AOI too large: {width * height:,} pixels (limit {max_pixels:,}). "
                         "Use a smaller area or a coarser resolution.")
    tr = Affine(res, 0, minx, 0, -res, maxy)
    mask = geometry_mask([mapping(g)], out_shape=(height, width), transform=tr, invert=True)
    return Grid(crs, tr, width, height, mask)
