# Data sources and licences

| Source | Used for | Licence / terms | Attribution |
|---|---|---|---|
| Copernicus Sentinel-2 L2A (COGs on AWS, Element 84 Earth Search) | all observations | Copernicus Sentinel data terms: free, full, open | "Contains modified Copernicus Sentinel data [years]" |
| ESA WorldCover 10 m 2021 v200 | pseudo-labels | CC BY 4.0 | "ESA WorldCover project 2021" |
| OpenStreetMap / Nominatim / tile.openstreetmap.org | boundaries, place search, basemap | ODbL 1.0; public servers have usage policies (light use) | "© OpenStreetMap contributors" |
| Terrain Tiles (AWS Open Data) | 3D terrain | open data, per-source attribution | Mapzen; SRTM and others |
| Landsat Collection 2 Level 2 (Microsoft Planetary Computer) | history and surface temperature | USGS public domain | "Landsat data courtesy of the U.S. Geological Survey" |
| Sentinel-1 RTC (Microsoft Planetary Computer) | radar water and change | CC BY 4.0; derived from Copernicus Sentinel-1 | "Contains modified Copernicus Sentinel data [years]" |
| Prithvi-EO 2.0 tiny TL weights (ibm-nasa-geospatial on Hugging Face) | pretrained encoder for segmentation | Apache-2.0 | IBM, NASA, Jülich Supercomputing Centre |
| Copernicus DEM GLO-30 (Microsoft Planetary Computer) | elevation and slope in the simulation | Copernicus DEM licence | "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA" |

No Google Earth, Google Maps or Esri imagery is downloaded, used for training or redistributed. No paid service is
called. Re-check each provider's current terms before commercial deployment.
