# Methodology

1. **Search** Sentinel-2 L2A via Earth Search STAC (paged, retried). Per platform, tile and acquisition time only the
   newest processing baseline is kept.
2. **Radiometry**: reflectance = DN × 0.0001. The −0.1 BOA offset is applied only when the item has not already had it
   removed (`earthsearch:boa_offset_applied`).
3. **Scene selection**: ranked by clear fraction inside the AOI (SCL 4–7), not by tile-wide cloud cover; up to 14 per
   dry season (1 June – 31 October).
4. **Masking**: SCL 3, 8, 9, 10 dilated by 30 m. Unobserved pixels are NoData everywhere downstream.
5. **Composite**: per-pixel median on a 10 m UTM grid; NDVI P10/P90 for within-season range. B05/B11/B12 are 20 m
   native; resampling adds no detail.
6. **Labels**: ESA WorldCover 2021 v200, remapped to six classes. These are pseudo-labels, not ground truth.
7. **Models**: logistic regression, histogram gradient boosting and random forest compared with 5-fold spatial block
   cross-validation (2 km blocks), plus a north/south geographic holdout with a 250 m buffer. Random forest is the
   production model.
8. **Calibration**: temperature scaling fitted on half the blocks and applied only if it lowers expected calibration
   error on the other half.
9. **Uncertainty**: confidence, entropy, and a p5–p95 range from a spatial block-bootstrap ensemble. None of these is
   a confidence interval of true area.
10. **Change**: post-classification on the common observed mask. Candidate = confidence ≥ 0.6 on both dates and patch
    ≥ 0.05 ha. Persistent built-up gain = not built in the first two periods, built in the last two (only with four
    periods; otherwise labelled as untested).
11. **Areas**: pixel counting in UTM. Accuracy-adjusted areas (Olofsson et al. 2014) need an independent reference
    sample and are not computed.

## Extensions (Semarang pilot)

**Foundation model.** The Prithvi-EO 2.0 tiny encoder (re-implemented in `prithvi.py`; outputs checked identical to
the published code) reads six reflectance bands upsampled 2x; its features are fused with a small full-resolution
branch over all 12 input channels. Encoder learning rate is one third of the rest. The control run uses the same
network with random initialisation. Folds, test pixels and steps match the other networks.

**Flood candidates.** VH below the open-water threshold, at least 3 dB darker than the same-orbit dry-season median,
slope at most 8%, patches of at least 0.1 ha, excluding permanent water and land that looked like water on at least
20% of 2022 passes. The same rule on non-event periods gives the background level.


- **Sentinel-1**: radiometrically terrain-corrected gamma0 (Planetary Computer), one orbit track for all years,
  median of up to 12 dry-season scenes in linear power. Radar water = VH below a threshold calibrated once against
  WorldCover water on 2021.
- **Landsat**: Collection 2 Level 2, QA_PIXEL masking, ETM+ harmonised to OLI (Roy et al. 2016), multi-year median
  composites at 30 m for 1995-99, 2004-06, 2014-16, 2021 and 2025-26; surface temperature from the thermal band.
- **U-Net**: 12 input channels, about 265,000 parameters, trained on WorldCover pseudo-labels with the same spatial
  blocks as the random forest and scored on the same test pixels.
- **Transformer**: a compact SegFormer-style network (about 438,000 parameters) trained from scratch, with the same
  folds, test pixels and step count as the U-Net. It is not the published SegFormer and has no pretrained weights.
- **DeepLab**: a compact DeepLabV3+-style network (dilated convolutions, atrous pyramid pooling, low-level skip,
  about 614,000 parameters), trained from scratch on the same folds and test pixels. Not the published DeepLabV3+.
- **Distribution shift**: population stability index per band against the 2021 composite, using its deciles.
- **Annotation and accuracy**: stratified random sample points and hand-drawn polygons, both kept in the browser.
  Accuracy and area estimates follow Olofsson et al. (2014) from the labelled points.
- **Simulation**: demand is a linear trend of built-up area; a random forest scores where new built-up appears; a
  cellular allocation places it. Calibrated on 2019-2024, checked on 2024-2026 with the Figure of Merit.
- **Monitoring**: latest 90 days against the same window a year earlier at 20 m. A pixel is a candidate only when
  NDVI drops from above 0.5 to below 0.3 and stays low for the whole window.

- **Heat**: Landsat surface temperature minus the city land median of the same period; a persistent hotspot is in
  the hottest 10% in at least 4 of 5 periods. Tree-cover comparison uses land below 50 m to limit the effect of hills.
- **Water**: counted only where optical and radar water agree; new or lost water needs both sensors on both dates.
- **Green space**: patches of trees or shrub/grass of at least 0.5 ha; built-up pixels are near if a patch is within
  300 m in a straight line. Tree-loss totals are the pipeline's persistent figures.
- **Agriculture**: a paddy candidate has a Sentinel-1 VH value below -19 dB that rises at least 6 dB within 20 to 100
  days (one year of scenes, one orbit). Ponds, built-up land and strips thinner than three pixels are excluded.
  Results are shown with other thresholds because the area depends strongly on them.
- **Coast**: Landsat water/land in four coastal districts, counted as changed only if consistent in the two earliest
  and the two latest periods.
- **Urban growth**: the persistent built-up gain patches, typed by how much of their one-pixel ring was already built
  (over half: infill; some: edge; none: outlying; Liu et al. 2010).

`manifest.json` in every run records configuration, library versions, scene IDs and SHA-256 of outputs.
