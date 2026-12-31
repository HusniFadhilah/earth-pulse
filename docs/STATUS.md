# Status against the brief

## Working
STAC search and footprints · cloud masking and median composites · 10 spectral indices (5 mapped) · random forest
with spatial validation · calibration, entropy, ensemble range · change matrix, Sankey, district table, sensitivity ·
persistence filter · landscape metrics · time slider and swipe compare · pixel inspector · 3D terrain and fly-through ·
AOI by place, district, drawing, coordinates, GeoJSON, KML, GeoPackage, zipped shapefile · estimate/run/cancel/delete
jobs · reports (PDF, DOCX, HTML, MD; ID and EN) · CSV, XLSX, COG, GeoJSON, GeoPackage export · ID/EN interface.

## Added for the Semarang pilot
Sentinel-1 RTC processing (radar water and backscatter change) · Landsat history 1997-2026 with land surface
temperature · U-Net, SegFormer-style transformer and DeepLabV3+-style network (all small, trained from scratch) compared with the
random forest · notebooks 00-19 · polygon annotation, retraining script and
accuracy assessment · built-up growth simulation · scheduled change monitoring (GitHub Actions, twice a month) ·
Heat, Water, Urban Growth, Green Space,
Agriculture and Coast modules with district tables · Earth Through Time (Landsat player) · Research Laboratory
(model runs, per-band distribution shift, notebook downloads) · Datasets (checksummed file list) · My Projects
(areas and polygons kept in the browser, with backup and import).
These cover the pilot city only; they are not yet available for user-defined areas in the web app.

## Not built
Pretrained DeepLabV3+ or SegFormer, foundation and zero-shot models · learned optical-radar fusion and flood-event
mapping · super-resolution · shared (server-side) annotation projects and accounts for saved projects · e-mail/push
alerts · automatic experiment tracking (the Research Laboratory lists recorded runs) · PostGIS, Celery, object
storage · accounts, plans, billing, tenant isolation (so the Pricing and Account and Billing routes do not exist) ·
Google Earth Engine adapter · CesiumJS globe.
