# Known limitations

## Science
- No independent reference data: no validated accuracy, no accuracy-adjusted area.
- Cross-validation scores measure agreement with WorldCover, including WorldCover's own errors.
- "Other vegetation" and "bare" agree poorly with the reference; do not rely on their areas.
- The model is trained on one year and applied to others. Dry-season greenness differs between years, so swings among
  trees, cropland and other vegetation are partly artefacts. The raw map difference overstates real change.
- 10 m mixed pixels (kampung housing under tree canopy), fishponds counted as water, mangrove merged into trees.
- District polygons (OpenStreetMap) cover about 90% of the city polygon; district figures do not sum to city figures.

- U-Net, transformer and DeepLab scores (like the random forest's) are agreement with pseudo-labels, not accuracy on the ground.
- Radar water differs from optical water; fishponds, wet soil, smooth surfaces and radar shadow all affect it.
- Landsat cropland, other vegetation and bare classes are unreliable. Sensors and composite windows differ between
  periods, so long-term differences are indicative only.
- The simulation is a weak predictor of exact places (Figure of Merit about 0.2, versus 0.03 for random). Read it as
  areas under pressure, not a parcel forecast.
- Monitoring candidates are unverified. Harvest, drought or remaining cloud can trigger them.

- Paddy candidates have no field reference; the mapped area changes several-fold with the radar thresholds.
- Green-space access uses straight-line distance and counts private vegetation; it is not park access.
- Coast change includes fishpond filling and draining and tide differences; it does not measure erosion or subsidence.

- **Flood mapping does not work well enough here.** The radar rule was run on images around three reported floods and
  on ordinary dates. Flood images did not clearly exceed the ordinary-date range. Water between buildings often
  raises rather than lowers backscatter, fish ponds and rice fields vary on their own, and passes are days apart.
  There is no ground truth. The candidate layers must not be used to decide where it flooded.
- **Foundation model.** Prithvi-EO 2.0 was pretrained on 30 m HLS imagery; here it reads upsampled 10 m Sentinel-2
  with one token per 80 m, one training run per setting, scored against WorldCover pseudo-labels.

## Software
- Single-worker, in-memory job queue: jobs are lost on restart. No accounts, tenant isolation, billing, retention
  schedule or audit log.
- Cancel takes effect between processing steps, not instantly.
- Saved areas of interest, annotations and reference labels live in the browser only; export them to keep them.
- The runtime/disk estimate is a rough heuristic.
- The Dockerfile has not been built. Browser testing used headless Chromium only.
