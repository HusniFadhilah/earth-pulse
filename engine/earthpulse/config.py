"""Central, explicit configuration. Every value here is recorded in the run manifest."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

STAC_URL = "https://earth-search.aws.element84.com/v1"
COLLECTION = "sentinel-2-l2a"
WORLDCOVER_URL = (
    "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
    "ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
)

# logical band -> (Sentinel-2 band id, native resolution in metres)
BANDS = {
    "blue": ("B02", 10),
    "green": ("B03", 10),
    "red": ("B04", 10),
    "rededge1": ("B05", 20),
    "nir": ("B08", 10),
    "swir16": ("B11", 20),
    "swir22": ("B12", 20),
}

# Scene Classification Layer values accepted as clear observations.
# 4 vegetation, 5 not vegetated, 6 water, 7 unclassified.
SCL_CLEAR = (4, 5, 6, 7)
SCL_CLOUD = (3, 8, 9, 10)  # shadow, medium/high cloud, cirrus: dilated

# code -> (key, English, Indonesian, colour)
CLASSES = {
    1: ("water", "Water (incl. fishponds)", "Air (termasuk tambak)", "#2a78d6"),
    2: ("trees", "Trees / forest", "Pepohonan / hutan", "#008300"),
    3: ("other_veg", "Shrub / grass / wetland", "Semak / rumput / lahan basah", "#e87ba4"),
    4: ("cropland", "Cropland", "Lahan pertanian", "#eda100"),
    5: ("built", "Built-up", "Lahan terbangun", "#e34948"),
    6: ("bare", "Bare / sparse", "Lahan terbuka", "#4a3aa7"),
}
WORLDCOVER_MAP = {10: 2, 95: 2, 20: 3, 30: 3, 90: 3, 40: 4, 50: 5, 60: 6, 80: 1}


@dataclass
class Period:
    label: str
    start: str
    end: str


def dry_season(year: int) -> Period:
    return Period(str(year), f"{year}-06-01", f"{year}-10-31")


@dataclass
class RunConfig:
    name: str = "Kota Semarang"
    periods: list[Period] = field(default_factory=lambda: [dry_season(y) for y in (2019, 2021, 2024, 2026)])
    training_period: str = "2021"  # matches the WorldCover 2021 label year
    resolution: float = 10.0
    max_scenes: int = 14
    max_cloud_cover: float = 60.0
    min_clear_fraction: float = 0.15
    cloud_dilation_px: int = 3
    samples_per_class: int = 4000
    block_size_m: int = 2000
    n_folds: int = 5
    n_trees: int = 120
    min_leaf: int = 3
    ensemble_size: int = 12
    confident_threshold: float = 0.6
    min_change_patch_px: int = 5  # 5 px at 10 m = 0.05 ha
    seed: int = 42

    def to_dict(self) -> dict:
        return asdict(self)
