"""Microsoft Planetary Computer access (Sentinel-1 RTC, Landsat Collection 2) with anonymous SAS signing."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT

from .grid import Grid
from .stac import _post

PC = "https://planetarycomputer.microsoft.com/api"
_tokens: dict[str, tuple[float, str]] = {}


def search(collection: str, bbox, start: str, end: str, query: dict | None = None, max_items: int = 400) -> list[dict]:
    body = {"collections": [collection], "bbox": list(bbox),
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z", "limit": 100}
    if query:
        body["query"] = query
    url, items = f"{PC}/stac/v1/search", []
    while url and len(items) < max_items:
        page = _post(url, body)
        items.extend(page.get("features", []))
        nxt = next((l for l in page.get("links", []) if l.get("rel") == "next"), None)
        url = nxt.get("href") if nxt else None
        if nxt and nxt.get("body"):
            body = {**body, **nxt["body"]}
    return items[:max_items]


def sign(collection: str, href: str) -> str:
    """Append a short-lived read token. Tokens are cached in memory only, never written to disk."""
    expiry, token = _tokens.get(collection, (0.0, ""))
    if time.time() > expiry:
        for i in range(5):
            r = requests.get(f"{PC}/sas/v1/token/{collection}", timeout=60)
            if r.ok:
                break
            time.sleep(3 * 2 ** i)
        r.raise_for_status()
        token = r.json()["token"]
        _tokens[collection] = (time.time() + 900, token)
    return f"{href}?{token}"


def read(collection: str, href: str, grid: Grid, resampling: Resampling, cache: Path,
         src_nodata: float = 0, tries: int = 4) -> np.ndarray:
    if cache.exists():
        return np.load(cache)["a"]
    last = None
    for i in range(tries):
        try:
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4",
                              GDAL_HTTP_RETRY_DELAY="2", GDAL_HTTP_TIMEOUT="90"), \
                    rasterio.open(sign(collection, href)) as src, WarpedVRT(
                        src, crs=grid.crs.to_wkt(), transform=grid.transform, width=grid.width,
                        height=grid.height, resampling=resampling, src_nodata=src_nodata,
                        nodata=src_nodata) as vrt:
                arr = vrt.read(1)
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(cache, a=arr)
            return arr
        except Exception as exc:  # network and GDAL errors surface as many types
            last = type(exc).__name__  # the message may contain the signed URL
            time.sleep(2 ** i)
    raise RuntimeError(f"Could not read {href}: {last}")
