"""STAC discovery against Earth Search, with retries, paging and reprocessing de-duplication."""
from __future__ import annotations

import time

import requests

from .config import COLLECTION, STAC_URL


class CatalogError(RuntimeError):
    pass


def _post(url: str, body: dict, tries: int = 4) -> dict:
    last = None
    for i in range(tries):
        try:
            r = requests.post(url, json=body, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                last = f"HTTP {r.status_code}"
            else:
                r.raise_for_status()
                return r.json()
        except requests.RequestException as exc:
            last = str(exc)
        time.sleep(2 ** i)
    raise CatalogError(f"STAC request failed after {tries} attempts: {last}")


def search(bbox, start: str, end: str, max_cloud: float = 60, limit: int = 100,
           max_items: int = 500) -> list[dict]:
    body = {
        "collections": [COLLECTION],
        "bbox": list(bbox),
        "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
        "limit": limit,
        "query": {"eo:cloud_cover": {"lt": max_cloud}},
    }
    url, items = f"{STAC_URL}/search", []
    while url and len(items) < max_items:
        page = _post(url, body)
        items.extend(page.get("features", []))
        nxt = next((l for l in page.get("links", []) if l.get("rel") == "next"), None)
        url = nxt.get("href") if nxt else None
        if nxt and nxt.get("body"):
            body = nxt["body"]
    return items[:max_items]


def _baseline(item: dict) -> float:
    try:
        return float(item["properties"].get("s2:processing_baseline", 0))
    except (TypeError, ValueError):
        return 0.0


def dedupe(items: list[dict]) -> list[dict]:
    """The same acquisition can be listed once per processing baseline: keep the newest."""
    best: dict[tuple, dict] = {}
    for it in items:
        p = it["properties"]
        key = (p.get("platform"), p.get("grid:code"), p["datetime"][:16])
        if key not in best or _baseline(it) > _baseline(best[key]):
            best[key] = it
    return sorted(best.values(), key=lambda i: i["properties"]["datetime"])


def reflectance_params(item: dict) -> tuple[float, float]:
    """(scale, offset) to turn a stored digital number into surface reflectance.

    Earth Search removes the baseline >= 04.00 BOA offset from the pixels and sets
    `earthsearch:boa_offset_applied`, yet `raster:bands` may still advertise offset -0.1.
    Applying it again would bias reflectance by -0.1, so the flag wins.
    """
    p = item["properties"]
    scale, offset = 1e-4, 0.0
    bands = item.get("assets", {}).get("red", {}).get("raster:bands") or [{}]
    scale = bands[0].get("scale", scale)
    if not p.get("earthsearch:boa_offset_applied", False) and _baseline(item) >= 4.0:
        offset = bands[0].get("offset", -0.1)
    return scale, offset
