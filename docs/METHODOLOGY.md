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

`manifest.json` in every run records configuration, library versions, scene IDs and SHA-256 of outputs.
