"""GeoTIFF (COG), vector and web-map exports."""
from __future__ import annotations

import json
from pathlib import Path

import fiona
import numpy as np
import rasterio
import rasterio.shutil
from matplotlib import colormaps
from PIL import Image
from rasterio.enums import Resampling
from rasterio.features import shapes
from rasterio.warp import calculate_default_transform, reproject, transform as warp_points
from shapely.geometry import mapping, shape

from .config import CLASSES
from .grid import Grid, to_crs


def hex_rgb(h: str) -> tuple[int, int, int]:
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def write_cog(path: Path, arr: np.ndarray, grid: Grid, nodata, tags: dict, colormap: dict | None = None,
              scale: float | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.tif")
    with rasterio.open(tmp, "w", **grid.profile(arr.dtype.name, nodata)) as dst:
        dst.write(arr, 1)
        dst.update_tags(**{k: str(v) for k, v in tags.items()})
        if colormap:
            dst.write_colormap(1, colormap)
        if scale:
            dst.scales = (scale,)
    with rasterio.open(tmp) as src:
        rasterio.shutil.copy(src, path, driver="COG", compress="DEFLATE",
                             overview_resampling="NEAREST" if arr.dtype == np.uint8 else "AVERAGE")
    tmp.unlink()


def quantise(arr: np.ndarray, factor: float, dtype: str, nodata: int) -> np.ndarray:
    """Store a float layer as integers (value = stored / factor); NaN becomes nodata."""
    out = np.full(arr.shape, nodata, dtype)
    m = np.isfinite(arr)
    out[m] = np.round(arr[m] * factor)
    return out


def class_colormap() -> dict:
    cm = {0: (0, 0, 0, 0)}
    cm.update({c: (*hex_rgb(v[3]), 255) for c, v in CLASSES.items()})
    return cm


def write_vectors(mask: np.ndarray, grid: Grid, geojson_path: Path, gpkg_path: Path, props: dict) -> int:
    """Polygonise a boolean change mask; GeoJSON in WGS84, GeoPackage in the analysis CRS."""
    geoms = [shape(g) for g, v in shapes(mask.astype("uint8"), mask=mask, connectivity=8,
                                         transform=grid.transform) if v == 1]
    feats = []
    for i, g in enumerate(geoms):
        attrs = dict(id=i + 1, area_ha=round(g.area / 10_000, 4), **props)
        feats.append((g, attrs))
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": a,
         "geometry": mapping(to_crs(g.simplify(grid.res / 2), 4326, src=grid.crs.to_epsg()))} for g, a in feats]}
    geojson_path.write_text(json.dumps(fc))
    schema = {"geometry": "Unknown", "properties": {"id": "int", "area_ha": "float", **{k: "str" for k in props}}}
    if gpkg_path.exists():
        gpkg_path.unlink()
    with fiona.open(gpkg_path, "w", driver="GPKG", schema=schema, crs_wkt=grid.crs.to_wkt(),
                    layer=geojson_path.stem) as dst:
        for g, a in feats:
            dst.write({"geometry": mapping(g), "properties": a})
    return len(feats)


class WebMapper:
    """Reprojects analysis arrays to Web Mercator images and records their geographic corners.

    Class and inspection layers are lossless PNG; photographic and continuous layers are lossy WebP to stay light.
    """

    def __init__(self, grid: Grid, out: Path):
        self.grid, self.out = grid, out
        out.mkdir(parents=True, exist_ok=True)
        left, top = grid.transform.c, grid.transform.f
        right, bottom = left + grid.width * grid.res, top - grid.height * grid.res
        self.transform, self.width, self.height = calculate_default_transform(
            grid.crs.to_wkt(), "EPSG:3857", grid.width, grid.height, left, bottom, right, top)
        x0, y0 = self.transform.c, self.transform.f
        x1, y1 = x0 + self.width * self.transform.a, y0 + self.height * self.transform.e
        lons, lats = warp_points("EPSG:3857", "EPSG:4326", [x0, x1, x1, x0], [y0, y0, y1, y1])
        self.corners = [[round(a, 7), round(b, 7)] for a, b in zip(lons, lats)]
        self.mercator_bounds = [x0, y1, x1, y0]

    def _warp(self, arr: np.ndarray) -> np.ndarray:
        out = np.zeros((self.height, self.width), arr.dtype)
        reproject(arr, out, src_transform=self.grid.transform, src_crs=self.grid.crs.to_wkt(),
                  dst_transform=self.transform, dst_crs="EPSG:3857", resampling=Resampling.nearest)
        return out

    def save(self, name: str, rgba: np.ndarray, lossy: bool = False) -> str:
        warped = np.dstack([self._warp(rgba[..., i]) for i in range(4)])
        img = Image.fromarray(warped, "RGBA")
        if lossy:
            img.save(self.out / f"{name}.webp", quality=80, method=4)
            return f"{name}.webp"
        img.save(self.out / f"{name}.png", optimize=True)
        return f"{name}.png"

    def categorical(self, name: str, cls: np.ndarray, colors: dict[int, str]) -> str:
        rgba = np.zeros((*cls.shape, 4), "uint8")
        for code, color in colors.items():
            rgba[cls == code] = (*hex_rgb(color), 255)
        return self.save(name, rgba)

    def continuous(self, name: str, arr: np.ndarray, vmin: float, vmax: float, cmap: str) -> str:
        valid = np.isfinite(arr) & self.grid.mask
        norm = np.clip((np.nan_to_num(arr) - vmin) / (vmax - vmin), 0, 1)
        rgba = (colormaps[cmap](norm) * 255).astype("uint8")
        rgba[..., 3] = np.where(valid, 255, 0)
        return self.save(name, rgba, lossy=True)

    def rgb(self, name: str, red, green, blue, vmax: float = 0.3, gamma: float = 1.4) -> str:
        valid = np.isfinite(red) & np.isfinite(green) & np.isfinite(blue) & self.grid.mask
        chan = [(np.clip(np.nan_to_num(a) / vmax, 0, 1) ** (1 / gamma) * 255).astype("uint8")
                for a in (red, green, blue)]
        return self.save(name, np.dstack(chan + [np.where(valid, 255, 0).astype("uint8")]), lossy=True)

    def data(self, name: str, cls, confidence, count) -> str:
        """Lossless values for click inspection: R=class, G=confidence*254+1, B=clear observations."""
        g = np.where(np.isfinite(confidence), np.nan_to_num(confidence) * 254 + 1, 0).astype("uint8")
        a = np.where(self.grid.mask, 255, 0).astype("uint8")
        return self.save(name, np.dstack([cls, g, np.minimum(count, 255).astype("uint8"), a]))
