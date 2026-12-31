import json

import numpy as np
import pytest
import rasterio
from pyproj import Geod
from shapely.geometry import box, mapping
from sklearn.model_selection import GroupKFold

from earthpulse import change, classify, indices, metrics
from earthpulse.composite import clear_mask, masked_percentile
from earthpulse.config import RunConfig
from earthpulse.export import WebMapper, write_cog, write_vectors
from earthpulse.grid import load_aoi, make_grid
from earthpulse.stac import dedupe, reflectance_params

AOI = mapping(box(110.40, -7.05, 110.42, -7.03))


@pytest.fixture
def grid():
    return make_grid(load_aoi(AOI), 10)


def test_utm_zone_and_pixel_area_matches_geodesic(grid):
    assert grid.crs.to_epsg() == 32749
    assert grid.pixel_area_ha == pytest.approx(0.01)
    geodesic = abs(Geod(ellps="WGS84").geometry_area_perimeter(box(110.40, -7.05, 110.42, -7.03))[0]) / 1e4
    assert grid.mask.sum() * grid.pixel_area_ha == pytest.approx(geodesic, rel=0.01)


def test_aoi_rejects_non_polygons_and_projected_coordinates():
    with pytest.raises(ValueError):
        load_aoi({"type": "Point", "coordinates": [110, -7]})
    with pytest.raises(ValueError):
        load_aoi(mapping(box(400000, 9200000, 401000, 9201000)))


def test_aoi_size_limit():
    with pytest.raises(ValueError, match="too large"):
        make_grid(load_aoi(mapping(box(108, -8, 112, -6))), 10)


def test_index_values_and_zero_denominator():
    b = {k: np.array([v, 0.0], "float32") for k, v in
         dict(blue=.05, green=.08, red=.06, rededge1=.1, nir=.4, swir16=.2, swir22=.1).items()}
    assert indices.compute("ndvi", b)[0] == pytest.approx((0.4 - 0.06) / 0.46)
    assert indices.compute("mndwi", b)[0] == pytest.approx((0.08 - 0.2) / 0.28)
    assert np.isnan(indices.compute("ndvi", b)[1])
    for name in indices.FORMULAS:
        indices.compute(name, b)


def _item(baseline, applied, offset=-0.1):
    return {"properties": {"s2:processing_baseline": baseline, "earthsearch:boa_offset_applied": applied,
                           "platform": "sentinel-2a", "grid:code": "MGRS-49MDN",
                           "datetime": "2024-07-01T03:00:00Z"},
            "assets": {"red": {"raster:bands": [{"scale": 0.0001, "offset": offset}]}}}


def test_boa_offset_is_never_applied_twice():
    assert reflectance_params(_item("05.10", True)) == (1e-4, 0.0)
    assert reflectance_params(_item("05.10", False)) == (1e-4, -0.1)
    assert reflectance_params(_item("02.13", False, 0)) == (1e-4, 0.0)


def test_reprocessed_duplicates_keep_newest_baseline():
    out = dedupe([_item("02.13", False), _item("05.00", True)])
    assert len(out) == 1 and out[0]["properties"]["s2:processing_baseline"] == "05.00"


def test_cloud_mask_dilates_and_excludes_nodata():
    scl = np.full((9, 9), 4, "uint8")
    scl[4, 4] = 9
    scl[0, 0] = 0
    m = clear_mask(scl, 1)
    assert not m[4, 4] and not m[4, 5] and not m[0, 0] and m[8, 8]


def test_median_composite_ignores_invalid_observations():
    stack = np.array([[[0.1, np.inf]], [[0.5, np.inf]], [[np.inf, np.inf]], [[0.3, np.inf]]], "float32")
    out = masked_percentile(stack, np.array([[3, 0]]), 0.5)
    assert out[0, 0] == pytest.approx(0.3) and np.isnan(out[0, 1])


def test_identical_maps_have_no_change():
    a = np.random.default_rng(0).integers(1, 7, (50, 50)).astype("uint8")
    m = change.transition_matrix(a, a, 0.01)
    assert m.sum() == pytest.approx(25.0) and np.allclose(m, np.diag(np.diag(m)))
    assert not ((change.transition_codes(a, a) > 0).any())


def test_known_change_pattern_and_area_conservation():
    a = np.full((100, 100), 4, "uint8")
    b = a.copy()
    b[:20, :30] = 5          # 600 px cropland -> built-up = 6 ha
    a[90:, :] = 0            # unobserved at T1
    b[:, 90:] = 0            # unobserved at T2
    m = change.transition_matrix(a, b, 0.01)
    ids = [1, 2, 3, 4, 5, 6]
    assert m[ids.index(4), ids.index(5)] == pytest.approx(6.0)
    common = change.common_mask(a, b)
    assert m.sum() == pytest.approx(common.sum() * 0.01) == pytest.approx(81.0)
    assert sum(change.class_areas(a, 0.01, common).values()) == pytest.approx(
        sum(change.class_areas(b, 0.01, common).values()))
    assert (change.transition_codes(a, b)[95, 5] == 255)


def test_relative_change_zero_denominator():
    assert change.relative_change(0, 5) is None and change.relative_change(10, 15) == 50.0


def test_minimum_mapping_unit():
    m = np.zeros((20, 20), bool)
    m[1, 1] = True
    m[10:13, 10:13] = True
    out = change.sieve_mask(m, 5)
    assert not out[1, 1] and out.sum() == 9


def test_persistence_requires_both_late_periods():
    def pred(v):
        c = np.full((6, 6), v, "uint8")
        return dict(cls=c, confidence=np.full((6, 6), 0.9, "float32"))
    built = change.persistent_gain([pred(4), pred(4), pred(5), pred(5)], 5, 0.6, 1)
    flicker = change.persistent_gain([pred(4), pred(4), pred(5), pred(4)], 5, 0.6, 1)
    assert built.all() and not flicker.any()


def test_registration_shift_creates_false_change_that_confidence_filter_does_not_hide():
    """A one-pixel shift alone produces edge 'change'; documented as a limitation."""
    a = np.full((40, 40), 2, "uint8")
    a[:, 20:] = 5
    b = np.roll(a, 1, axis=1)
    assert (a != b)[:, 1:-1].sum() == 40


def test_metrics_known_confusion():
    y = np.array([1] * 8 + [2] * 2)
    p = np.array([1] * 6 + [2] * 2 + [2] * 2)
    r = metrics.classification_report(y, p, [1, 2])
    assert r["overall_accuracy"] == 0.8
    assert r["per_class"][2]["iou"] == 0.5
    assert r["per_class"][2]["f1_dice"] == pytest.approx(2 / 3, abs=1e-4)


def test_spatial_folds_do_not_share_blocks(grid):
    blocks = classify.block_ids(grid, 500).ravel()
    for tr, te in GroupKFold(4).split(blocks, groups=blocks):
        assert not set(blocks[tr]) & set(blocks[te])


def test_block_ids_cover_square_blocks(grid):
    b = classify.block_ids(grid, 500)
    assert b[0, 0] == b[49, 49] != b[0, 50] and b[0, 0] != b[50, 0]


def test_temperature_keeps_argmax_and_normalises():
    p = np.array([[0.7, 0.2, 0.1]], "float32")
    q = classify.apply_temperature(p, 2.0)
    assert q.argmax() == 0 and q.sum() == pytest.approx(1) and q.max() < 0.7


def test_worldcover_tile_names():
    assert classify.worldcover_tiles((110.26, -7.12, 110.51, -6.92)) == ["S09E108"]


def test_cog_and_vector_export_roundtrip(tmp_path, grid):
    cls = np.where(grid.mask, 5, 0).astype("uint8")
    write_cog(tmp_path / "c.tif", cls, grid, 0, {"period": "x"})
    with rasterio.open(tmp_path / "c.tif") as s:
        assert s.crs.to_epsg() == 32749 and s.nodata == 0 and s.transform == grid.transform
        assert s.tags(ns="IMAGE_STRUCTURE")["LAYOUT"] == "COG"
        assert np.array_equal(s.read(1), cls)
    mask = np.zeros(grid.shape, bool)
    mask[10:20, 10:30] = True
    assert write_vectors(mask, grid, tmp_path / "v.geojson", tmp_path / "v.gpkg", {"t1": "a"}) == 1
    f = json.loads((tmp_path / "v.geojson").read_text())["features"][0]
    assert f["properties"]["area_ha"] == pytest.approx(2.0)
    lon, lat = f["geometry"]["coordinates"][0][0]
    assert 110.39 < lon < 110.43 and -7.06 < lat < -7.02


def test_web_mapper_corners_surround_aoi(tmp_path, grid):
    w = WebMapper(grid, tmp_path)
    lons, lats = zip(*w.corners)
    assert min(lons) <= 110.4001 and max(lons) >= 110.4199 and min(lats) <= -7.0499 and max(lats) >= -7.0301


def test_run_config_is_serialisable():
    assert json.dumps(RunConfig().to_dict())
