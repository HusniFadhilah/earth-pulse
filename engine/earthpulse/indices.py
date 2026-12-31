"""Spectral indices. Zero denominators and invalid inputs become NaN."""
from __future__ import annotations

import numpy as np


def _ratio(num, den):
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(np.abs(den) > 1e-6, num / den, np.nan)
    return out.astype("float32")


def normalized_difference(a, b):
    return _ratio(a - b, a + b)


FORMULAS = {
    "ndvi": "(B08 - B04) / (B08 + B04)",
    "evi": "2.5 (B08 - B04) / (B08 + 6 B04 - 7.5 B02 + 1)",
    "savi": "1.5 (B08 - B04) / (B08 + B04 + 0.5)",
    "ndwi": "(B03 - B08) / (B03 + B08)",
    "mndwi": "(B03 - B11) / (B03 + B11)",
    "ndbi": "(B11 - B08) / (B11 + B08)",
    "ndmi": "(B08 - B11) / (B08 + B11)",
    "nbr": "(B08 - B12) / (B08 + B12)",
    "bsi": "((B11 + B04) - (B08 + B02)) / ((B11 + B04) + (B08 + B02))",
    "ndre": "(B08 - B05) / (B08 + B05)",
}


def compute(name: str, b: dict) -> np.ndarray:
    if name == "ndvi":
        return normalized_difference(b["nir"], b["red"])
    if name == "evi":
        return _ratio(2.5 * (b["nir"] - b["red"]), b["nir"] + 6 * b["red"] - 7.5 * b["blue"] + 1)
    if name == "savi":
        return _ratio(1.5 * (b["nir"] - b["red"]), b["nir"] + b["red"] + 0.5)
    if name == "ndwi":
        return normalized_difference(b["green"], b["nir"])
    if name == "mndwi":
        return normalized_difference(b["green"], b["swir16"])
    if name == "ndbi":
        return normalized_difference(b["swir16"], b["nir"])
    if name == "ndmi":
        return normalized_difference(b["nir"], b["swir16"])
    if name == "nbr":
        return normalized_difference(b["nir"], b["swir22"])
    if name == "bsi":
        return _ratio((b["swir16"] + b["red"]) - (b["nir"] + b["blue"]),
                      (b["swir16"] + b["red"]) + (b["nir"] + b["blue"]))
    if name == "ndre":
        return normalized_difference(b["nir"], b["rededge1"])
    raise KeyError(f"Unknown index: {name}")
