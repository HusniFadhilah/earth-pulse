# Known limitations

## Science
- No independent reference data: no validated accuracy, no accuracy-adjusted area.
- Cross-validation scores measure agreement with WorldCover, including WorldCover's own errors.
- "Other vegetation" and "bare" agree poorly with the reference; do not rely on their areas.
- The model is trained on one year and applied to others. Dry-season greenness differs between years, so swings among
  trees, cropland and other vegetation are partly artefacts. The raw map difference overstates real change.
- 10 m mixed pixels (kampung housing under tree canopy), fishponds counted as water, mangrove merged into trees.
- District polygons (OpenStreetMap) cover about 90% of the city polygon; district figures do not sum to city figures.

## Software
- Single-worker, in-memory job queue: jobs are lost on restart. No accounts, tenant isolation, billing, retention
  schedule or audit log.
- Cancel takes effect between processing steps, not instantly.
- Saved areas of interest live in the browser only.
- The runtime/disk estimate is a rough heuristic.
- The Dockerfile has not been built. Browser testing used headless Chromium only.
