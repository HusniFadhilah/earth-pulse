import numpy as np
import pytest
from affine import Affine
from pyproj import CRS
from shapely.geometry import Polygon, mapping

from earthpulse import futures, landsat, radar
from earthpulse.accuracy import assess
from earthpulse.annotations import rasterise
from earthpulse.grid import Grid
from earthpulse.watch import flag_changes


def test_radar_db_threshold_and_water():
    db = radar.to_db(np.array([1.0, 0.1, 0.0, -1.0]))
    assert db[:2].tolist() == [0.0, -10.0] and np.isnan(db[2:]).all()
    vh = np.full((40, 40), -12.0, "float32")
    vh[:, :15] = -24
    ref = vh < -20
    t = radar.calibrate_threshold(vh, ref, np.ones(vh.shape, bool))
    assert -24 < t <= -12
    assert radar.water_mask(vh, -18)[:, :14].all() and not radar.water_mask(vh, -18)[:, 17:].any()


def test_landsat_qa_and_scaling():
    qa = np.array([0, 1, 1 << 3, 1 << 4, 1 << 6], "uint16")  # nodata, fill, cloud, shadow, clear
    assert landsat.clear_mask(qa).tolist() == [False, False, False, False, True]
    assert landsat.reflectance(np.array([10000]))[0] == pytest.approx(0.075, abs=1e-6)
    assert landsat.surface_temperature_c(np.array([44000]))[0] == pytest.approx(26.25, abs=0.05)


def test_accuracy_matches_olofsson_2014_example():
    r = assess([[66, 0, 5, 4], [0, 55, 8, 12], [1, 0, 153, 11], [2, 1, 9, 313]], [18000, 13500, 288000, 580500])
    assert r["overall"]["value"] == pytest.approx(0.95, abs=0.005) and r["overall"]["ci95"] == pytest.approx(0.02, abs=0.005)
    assert r["users"][0]["value"] == pytest.approx(0.88) and r["users"][0]["ci95"] == pytest.approx(0.07, abs=0.005)
    assert r["producers"][0]["value"] == pytest.approx(0.75, abs=0.005)
    assert r["adjusted_area_ha"][0]["value"] == pytest.approx(21158, abs=1)
    assert r["adjusted_area_ha"][0]["ci95"] == pytest.approx(6158, abs=1)
    with pytest.raises(ValueError):
        assess([[0, 0], [0, 5]], [10, 10])


def test_allocation_takes_best_cells_only_where_eligible():
    pot = np.tile(np.linspace(0.01, 0.99, 100), (10, 1))
    eligible = np.ones(pot.shape, bool)
    eligible[0] = False
    out = futures.allocate(pot, eligible, 90, np.random.default_rng(0), noise=0.0)
    assert out.sum() == 90 and not out[0].any() and out[:, 90:].sum() == 90
    m = futures.figure_of_merit(out, out)
    assert m["figure_of_merit"] == 1.0 and m["misses"] == 0


def test_watch_flags_bare_but_not_water_or_refielded():
    def px(nir, red, swir, green):
        return {k: np.array([[v]], "float32") for k, v in dict(nir=nir, red=red, swir16=swir, green=green).items()}
    veg, bare, water = px(0.4, 0.05, 0.15, 0.08), px(0.2, 0.18, 0.3, 0.12), px(0.02, 0.04, 0.01, 0.08)
    mask = np.ones((1, 1), bool)
    assert flag_changes(bare, veg, mask)["construction"].all()
    assert not flag_changes(water, veg, mask)["vegetation_loss"].any()
    assert not flag_changes(bare, veg, mask, np.array([[0.8]]))["vegetation_loss"].any()


def test_rasterise_polygons_and_reject_bad_class():
    grid = Grid(CRS.from_epsg(32749), Affine(10, 0, 430000, 0, -10, 9230000), 100, 100, np.ones((100, 100), bool))
    from pyproj import Transformer
    back = Transformer.from_crs(32749, 4326, always_xy=True)
    square = Polygon([back.transform(x, y) for x, y in
                      [(430100, 9229900), (430300, 9229900), (430300, 9229700), (430100, 9229700)]])
    feature = dict(geometry=mapping(square), properties={"class": 5})
    cls, poly = rasterise([feature], grid)
    assert (cls == 5).sum() == pytest.approx(400, abs=25) and poly.max() == 1
    with pytest.raises(ValueError):
        rasterise([dict(feature, properties={"class": 99})], grid)


def test_unet_learns_a_trivial_split():
    torch = pytest.importorskip("torch")
    from earthpulse import deep
    x = np.zeros((2, 96, 96), "float32")
    x[0, :, 48:] = 1
    y = (x[0] > 0).astype("uint8")
    model = deep.train(x, y, 2, steps=40, batch=4, patch=32, log=lambda m: None)
    proba = deep.predict_proba(model, x, tile=64, margin=16)
    assert proba.shape == (2, 96, 96) and (proba.argmax(0) == y).mean() > 0.95


def test_expansion_types_infill_edge_outlying():
    from earthpulse import modules

    old = np.zeros((20, 20), bool)
    old[2:9, 2:9] = True
    old[4, 4] = False
    new = np.zeros_like(old)
    new[4, 4] = True  # hole inside built-up
    new[5, 9] = True  # touching the edge
    new[16, 16] = True  # detached
    out = modules.expansion_types(new, old)
    assert (out[4, 4], out[5, 9], out[16, 16]) == (1, 2, 3)
    assert out[~new].max() == 0


def test_persistent_hotspot_and_agreed_water():
    from earthpulse import modules

    land = np.ones((1, 10), bool)
    base = np.arange(10, dtype="float32")[None, :]
    # the same pixel is hottest in every period even though the whole city is warmer later
    anomaly, hot, persistent, common = modules.heat_stats({"a": base, "b": base + 5}, land, min_periods=2)
    assert persistent.sum() == 1 and persistent[0, 9]
    assert np.allclose(anomaly["a"], anomaly["b"])

    obs = np.ones((1, 4), bool)
    optical = {"2019": np.array([[1, 0, 1, 0]], bool), "2026": np.array([[1, 1, 0, 1]], bool)}
    radar = {"2019": np.array([[1, 0, 1, 0]], bool), "2026": np.array([[1, 1, 0, 0]], bool)}
    w = modules.water_classes(optical, radar, obs)
    assert list(w["permanent"][0]) == [True, False, False, False]
    assert list(w["new"][0]) == [False, True, False, False]  # optical-only water in 2026 does not count
    assert list(w["lost"][0]) == [False, False, True, False]


def test_green_access_ignores_small_patches_and_measures_distance():
    from earthpulse.modules import green_access
    green = np.zeros((20, 60), bool)
    green[0:5, 0:10] = True      # 50 px patch
    green[15, 55] = True         # too small to count
    built = np.zeros_like(green)
    built[2, 30] = built[2, 45] = built[15, 56] = True
    patches, near, far = green_access(green, built, 10.0, 50, 300)
    assert patches.sum() == 50 and near[2, 30] and far[2, 45] and far[15, 56]


def test_paddy_cycles_needs_flood_then_growth():
    from earthpulse.modules import paddy_cycles
    days = np.arange(0, 360, 12)
    series = np.full((days.size, 1, 3), -14.0, "float32")
    for start in (2, 17):                       # two flood-then-growth seasons
        series[start:start + 2, 0, 0] = -22
        series[start + 2:start + 9, 0, 0] = -13
    series[:, 0, 1] = -22                       # open water: stays low
    assert paddy_cycles(series, days)[0].tolist() == [2, 0, 0]


def test_transformer_keeps_resolution_and_class_count():
    import torch

    from earthpulse.deep import MiniSegFormer

    model = MiniSegFormer(12, 6).eval()
    with torch.no_grad():
        assert model(torch.zeros(2, 12, 64, 64)).shape == (2, 6, 64, 64)


def test_psi_is_zero_for_the_same_data_and_grows_with_shift():
    from earthpulse.stage_shift import psi
    x = np.random.default_rng(0).normal(size=5000)
    assert psi(x, x) == pytest.approx(0, abs=1e-9)
    assert psi(x, x + 1.0) > psi(x, x + 0.1) > 0


def test_deeplab_keeps_resolution_and_class_count():
    torch = pytest.importorskip("torch")
    from earthpulse.deep import MiniDeepLab
    out = MiniDeepLab(12, 6).eval()(torch.zeros(1, 12, 64, 64))
    assert out.shape == (1, 6, 64, 64)
