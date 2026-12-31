# EARTH PULSE - Kota Semarang: 2019-2026

PRELIMINARY MAPPED ESTIMATES. No independent field or high-resolution reference data were used, so none of these figures is a validated estimate of actual land-cover area.

## 1-2. Study area and location

Kota Semarang, boundary from OpenStreetMap. Bounding box 110.2673, -7.1145 to 110.5088, -6.9282 (WGS84). Area 38,665 ha. Analysis grid EPSG:32749.

## 3-6. Data, dates, sensor and resolution

Sentinel-2 MSI Level-2A surface reflectance (Element 84 Earth Search STAC). Visible and NIR bands are observed at 10 m; red-edge and SWIR at 20 m and are resampled to the 10 m grid, which adds no detail.

| Period | Dates | Scenes used / found | AOI observed % | Median clear obs. |
| --- | --- | --- | --- | --- |
| 2019 | 2019-06-01 - 2019-10-31 | 14 / 60 | 99.96 | 14 |
| 2021 | 2021-06-01 - 2021-10-31 | 14 / 42 | 99.96 | 13 |
| 2024 | 2024-06-01 - 2024-10-31 | 14 / 48 | 99.97 | 14 |
| 2026 | 2026-06-01 - 2026-10-31 | 14 / 67 | 99.97 | 14 |

## 7. Preprocessing

Scenes ranked by clear fraction inside the AOI. Scene Classification Layer classes 4-7 kept; cloud, shadow and cirrus masks dilated by 30 m. BOA offset handled per item. Per-pixel median composite of clear observations; NDVI 10th and 90th percentiles describe the within-season range. Pixels with no clear observation are NoData and excluded from every comparison.

NDVI = (B08 - B04) / (B08 + B04); EVI = 2.5 (B08 - B04) / (B08 + 6 B04 - 7.5 B02 + 1); SAVI = 1.5 (B08 - B04) / (B08 + B04 + 0.5); NDWI = (B03 - B08) / (B03 + B08); MNDWI = (B03 - B11) / (B03 + B11); NDBI = (B11 - B08) / (B11 + B08); NDMI = (B08 - B11) / (B08 + B11); NBR = (B08 - B12) / (B08 + B12); BSI = ((B11 + B04) - (B08 + B02)) / ((B11 + B04) + (B08 + B02)); NDRE = (B08 - B05) / (B08 + B05)

## 8-9. Classification and change detection

Random forest trained on the 2021 composite with ESA WorldCover 2021 pseudo-labels, then applied to all periods. Temperature scaling is applied only if it improves held-out calibration. Change detection is post-classification on the common observed mask. A candidate change requires confidence >= 0.6 on both dates and a patch >= 0.05 ha. Persistent built-up gain requires non-built in the first two periods and built-up in the last two.

## 10-11. Validation and performance

Reference: ESA WorldCover 2021 v200 (pseudo-labels, NOT independent ground truth). Design: 5-fold GroupKFold on 2000 m spatial blocks; 60,000 randomly drawn test pixels from 123 blocks. These scores measure AGREEMENT with another map, not accuracy on the ground.

| Model | OA | Balanced acc. | mIoU | Macro F1 |
| --- | --- | --- | --- | --- |
| logistic_regression | 0.810 | 0.758 | 0.538 | 0.651 |
| gradient_boosting | 0.825 | 0.768 | 0.556 | 0.670 |
| random_forest | 0.816 | 0.759 | 0.545 | 0.659 |

| Class | User's acc. | Producer's acc. | F1/Dice | IoU | n |
| --- | --- | --- | --- | --- | --- |
| Water (incl. fishponds) | 0.898 | 0.929 | 0.914 | 0.841 | 3263 |
| Trees / forest | 0.937 | 0.766 | 0.843 | 0.729 | 26096 |
| Shrub / grass / wetland | 0.365 | 0.674 | 0.474 | 0.310 | 4157 |
| Cropland | 0.543 | 0.755 | 0.632 | 0.462 | 2849 |
| Built-up | 0.922 | 0.890 | 0.906 | 0.828 | 23415 |
| Bare / sparse | 0.111 | 0.541 | 0.184 | 0.101 | 220 |

| Reference / predicted | Water (incl. fishponds) | Trees / forest | Shrub / grass / wetland | Cropland | Built-up | Bare / sparse |
| --- | --- | --- | --- | --- | --- | --- |
| Water (incl. fishponds) | 3033 | 6 | 131 | 19 | 7 | 67 |
| Trees / forest | 170 | 20002 | 3492 | 1028 | 1353 | 51 |
| Shrub / grass / wetland | 118 | 481 | 2801 | 460 | 237 | 60 |
| Cropland | 10 | 130 | 405 | 2151 | 95 | 58 |
| Built-up | 20 | 719 | 834 | 294 | 20831 | 717 |
| Bare / sparse | 25 | 0 | 5 | 8 | 63 | 119 |

| Geographic holdout | OA | mIoU |
| --- | --- | --- |
| train_north_test_south | 0.823 | 0.567 |
| train_south_test_north | 0.802 | 0.494 |

## 12. Land-cover statistics (mapped area, ha)

| Class | 2019 | 2021 | 2024 | 2026 | Change 2019-2026 |
| --- | --- | --- | --- | --- | --- |
| Water (incl. fishponds) | 2,081 | 2,144 | 2,078 | 1,966 | -115 |
| Trees / forest | 10,921 | 13,687 | 12,397 | 9,979 | -941 |
| Shrub / grass / wetland | 2,607 | 4,962 | 4,681 | 4,009 | 1,402 |
| Cropland | 7,041 | 2,588 | 3,387 | 5,141 | -1,900 |
| Built-up | 15,012 | 14,503 | 15,264 | 16,526 | 1,513 |
| Bare / sparse | 984 | 762 | 839 | 1,025 | 41 |

Computed on pixels observed in all periods (99.95% of the AOI), pixel area 0.01 ha in UTM (scale error below about 0.1%).

![Land cover](fig_landcover_en.png)

## 13. Transition matrix (ha) 2019 -> 2026

| From / to | Water (incl. fishponds) | Trees / forest | Shrub / grass / wetland | Cropland | Built-up | Bare / sparse |
| --- | --- | --- | --- | --- | --- | --- |
| Water (incl. fishponds) | 1,757 | 8 | 85 | 57 | 26 | 149 |
| Trees / forest | 14 | 7,889 | 966 | 967 | 1,039 | 46 |
| Shrub / grass / wetland | 97 | 375 | 1,247 | 380 | 425 | 82 |
| Cropland | 53 | 1,493 | 1,279 | 3,231 | 862 | 123 |
| Built-up | 6 | 207 | 358 | 434 | 13,702 | 305 |
| Bare / sparse | 39 | 7 | 74 | 72 | 472 | 320 |

## 14. Geographic change

![Candidate change](fig_change_en.png)

Raw map difference: 10,500 ha. Candidate (confident, >= MMU): 1,797 ha. Persistent built-up gain: 169 ha. Persistent tree-cover loss (not evidence of deforestation): 183 ha.

Read class swings with care. Median dry-season NDVI differs between years (2019: 0.44, 2021: 0.50, 2024: 0.47, 2026: 0.40), so part of the movement between trees, cropland and other vegetation is likely greenness and model confusion, not land conversion. The raw map difference is an upper, noisy figure.

| District | Built-up gain (ha) | Tree loss (ha) | Comparable % |
| --- | --- | --- | --- |
| Mijen | 31.2 | 58.4 | 99.9 |
| Gunungpati | 27.1 | 44.9 | 99.8 |
| Tembalang | 14.9 | 15.5 | 100.0 |
| Banyumanik | 12.4 | 17.6 | 100.0 |
| Genuk | 11.9 | 11.1 | 100.0 |
| Tugu | 10.5 | 1.3 | 100.0 |
| Semarang Utara | 8.8 | 0.3 | 100.0 |
| Semarang Barat | 8.3 | 1.6 | 100.0 |
| Ngaliyan | 7.8 | 1.2 | 100.0 |
| Pedurungan | 6.6 | 9.1 | 100.0 |
| Gajahmungkur | 2.5 | 2.2 | 100.0 |
| Gayamsari | 2.4 | 0.4 | 100.0 |
| Candisari | 0.9 | 2.1 | 100.0 |
| Semarang Timur | 0.7 | 0.2 | 100.0 |
| Semarang Selatan | 0.6 | 0.4 | 99.9 |
| Semarang Tengah | 0.4 | 0.1 | 100.0 |

## 15. Uncertainty

Temperature scaling (T=1.21) was tested on held-out blocks and made calibration worse (ECE 0.0069 to 0.0269), so it was NOT applied.

| Confidence threshold | Changed (ha) | Changed to built-up (ha) |
| --- | --- | --- |
| 0.0 | 10,064 | 2,686 |
| 0.5 | 4,255 | 1,160 |
| 0.6 | 1,797 | 544 |
| 0.7 | 727 | 238 |
| 0.8 | 300 | 96 |

| Class | 2019 (p5-p95 ha) | 2021 (p5-p95 ha) | 2024 (p5-p95 ha) | 2026 (p5-p95 ha) |
| --- | --- | --- | --- | --- |
| Water (incl. fishponds) | 2,059 - 2,199 | 2,108 - 2,223 | 2,082 - 2,188 | 1,953 - 2,060 |
| Trees / forest | 10,733 - 11,657 | 13,482 - 14,029 | 12,359 - 12,884 | 9,850 - 10,566 |
| Shrub / grass / wetland | 2,474 - 2,951 | 4,820 - 5,142 | 4,488 - 4,843 | 3,764 - 4,240 |
| Cropland | 6,256 - 7,218 | 2,478 - 2,736 | 3,141 - 3,583 | 4,652 - 5,366 |
| Built-up | 14,794 - 15,312 | 14,248 - 14,728 | 14,901 - 15,396 | 16,287 - 16,787 |
| Bare / sparse | 748 - 924 | 544 - 714 | 612 - 786 | 767 - 971 |

The p5-p95 range is model variability (spatial block-bootstrap ensemble of small forests on a pixel sample), NOT a confidence interval of true area.

## 16. Limitations

- No independent reference data: accuracy-adjusted areas and confidence intervals cannot be computed.

- Labels come from WorldCover 2021, whose own errors are inherited by the model.

- The model is trained on 2021 only; applying it to other years adds temporal and atmospheric shift.

- Mixed 10 m pixels in kampung housing with tree canopy make built-up, trees and cropland easy to confuse.

- Fishponds are mapped as water; mangrove is merged into trees; shrub, grass and wetland are one class.

- Built-up is a land-cover class, not building footprints or land use.

- Spatial registration between dates (about one pixel) can create false change along edges.

- Water extent depends on tides and reservoir levels on the acquisition dates.

## 17. References

- Copernicus Sentinel-2 Level-2A, European Space Agency. https://dataspace.copernicus.eu

- Zanaga, D. et al. (2022). ESA WorldCover 10 m 2021 v200. https://doi.org/10.5281/zenodo.7254221

- Breiman, L. (2001). Random forests. Machine Learning 45, 5-32.

- Guo, C. et al. (2017). On calibration of modern neural networks. ICML.

- Olofsson, P. et al. (2014). Good practices for estimating area and assessing accuracy of land change. Remote Sensing of Environment 148, 42-57.

- OpenStreetMap contributors (ODbL). https://www.openstreetmap.org/copyright

## 18. Reproducibility

earthpulse 0.1.0; 2026-12-31T05:01:02+00:00; manifest.json (config, versions, scene IDs, SHA-256).

| Period | Scene IDs |
| --- | --- |
| 2019 | S2A_49MDN_20190906_1_L2A, S2A_49MDN_20190817_1_L2A, S2B_49MDN_20190802_1_L2A, S2B_49MDN_20191011_1_L2A, S2A_49MDN_20190628_1_L2A, S2B_49MDN_20190613_1_L2A, S2A_49MDN_20190708_1_L2A, S2B_49MDN_20190713_1_L2A, S2A_49MDN_20190608_2_L2A, S2A_49MDN_20191006_3_L2A, S2A_49MDN_20190618_1_L2A, S2B_49MDN_20191001_1_L2A, S2A_49MDN_20190718_1_L2A, S2B_49MDN_20190623_2_L2A |
| 2021 | S2B_49MDN_20210920_4_L2A, S2B_49MDN_20210930_1_L2A, S2B_49MDN_20210811_1_L2A, S2A_49MDN_20210727_1_L2A, S2A_49MDN_20210707_1_L2A, S2A_49MDN_20210826_1_L2A, S2B_49MDN_20211010_1_L2A, S2B_49MDN_20210622_1_L2A, S2B_49MDN_20210910_1_L2A, S2B_49MDN_20210712_1_L2A, S2A_49MDN_20210816_1_L2A, S2A_49MDN_20211025_1_L2A, S2B_49MDN_20210801_1_L2A, S2A_49MDN_20210627_1_L2A |
| 2024 | S2A_49MDN_20240919_0_L2A, S2B_49MDN_20240825_0_L2A, S2B_49MDN_20240716_0_L2A, S2A_49MDN_20240721_0_L2A, S2A_49MDN_20240711_0_L2A, S2B_49MDN_20240914_0_L2A, S2B_49MDN_20240616_0_L2A, S2A_49MDN_20240909_0_L2A, S2A_49MDN_20240820_0_L2A, S2B_49MDN_20240606_0_L2A, S2A_49MDN_20240810_0_L2A, S2A_49MDN_20241029_0_L2A, S2B_49MDN_20240626_0_L2A, S2B_49MDN_20240805_0_L2A |
| 2026 | S2B_49MDN_20261014_0_L2A, S2B_49MDN_20260815_0_L2A, S2C_49MDN_20260611_0_L2A, S2B_49MDN_20260805_0_L2A, S2B_49MDN_20260914_0_L2A, S2C_49MDN_20260929_0_L2A, S2A_49MDN_20260802_0_L2A, S2B_49MDN_20260726_0_L2A, S2A_49MDN_20260603_0_L2A, S2B_49MDN_20260626_0_L2A, S2A_49MDN_20260713_0_L2A, S2C_49MDN_20260820_0_L2A, S2B_49MDN_20260716_0_L2A, S2B_49MDN_20261004_0_L2A |
