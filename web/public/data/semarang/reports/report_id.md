# EARTH PULSE - Kota Semarang: 2019-2026

ESTIMASI PETA AWAL. Tidak ada data referensi lapangan atau citra resolusi tinggi yang independen, sehingga angka di laporan ini bukan estimasi luas tutupan lahan yang tervalidasi.

## 1-2. Wilayah studi dan lokasi

Kota Semarang, batas dari OpenStreetMap. Kotak batas 110.2673, -7.1145 sampai 110.5088, -6.9282 (WGS84). Luas 38.665 ha. Grid analisis EPSG:32749.

## 3-6. Data, tanggal, sensor, dan resolusi

Reflektansi permukaan Sentinel-2 MSI Level-2A (katalog STAC Earth Search, Element 84). Band tampak dan NIR diamati pada 10 m; red-edge dan SWIR pada 20 m lalu di-resample ke grid 10 m, tanpa menambah detail.

| Periode | Tanggal | Adegan dipakai / ditemukan | AOI teramati % | Median pengamatan jernih |
| --- | --- | --- | --- | --- |
| 2019 | 2019-06-01 - 2019-10-31 | 14 / 60 | 99,96 | 14 |
| 2021 | 2021-06-01 - 2021-10-31 | 14 / 42 | 99,96 | 13 |
| 2024 | 2024-06-01 - 2024-10-31 | 14 / 48 | 99,97 | 14 |
| 2026 | 2026-06-01 - 2026-10-31 | 14 / 67 | 99,97 | 14 |

## 7. Pra-pemrosesan

Adegan diurutkan menurut fraksi jernih di dalam AOI. Kelas SCL 4-7 dipakai; masker awan, bayangan, dan sirus diperluas 30 m. Offset BOA ditangani per item. Komposit median per piksel dari pengamatan jernih; persentil NDVI ke-10 dan ke-90 menggambarkan rentang dalam musim. Piksel tanpa pengamatan jernih diberi NoData dan dikeluarkan dari semua perbandingan.

NDVI = (B08 - B04) / (B08 + B04); EVI = 2.5 (B08 - B04) / (B08 + 6 B04 - 7.5 B02 + 1); SAVI = 1.5 (B08 - B04) / (B08 + B04 + 0.5); NDWI = (B03 - B08) / (B03 + B08); MNDWI = (B03 - B11) / (B03 + B11); NDBI = (B11 - B08) / (B11 + B08); NDMI = (B08 - B11) / (B08 + B11); NBR = (B08 - B12) / (B08 + B12); BSI = ((B11 + B04) - (B08 + B02)) / ((B11 + B04) + (B08 + B02)); NDRE = (B08 - B05) / (B08 + B05)

## 8-9. Metode klasifikasi dan deteksi perubahan

Random forest dilatih pada komposit 2021 dengan label semu ESA WorldCover 2021, lalu diterapkan ke semua periode. Temperature scaling hanya diterapkan bila memperbaiki kalibrasi pada data yang ditahan. Deteksi perubahan bersifat pasca-klasifikasi pada masker pengamatan bersama. Kandidat perubahan mensyaratkan keyakinan >= 0.6 pada kedua tanggal dan petak >= 0.05 ha. Pertambahan lahan terbangun persisten mensyaratkan bukan terbangun pada dua periode pertama dan terbangun pada dua periode terakhir.

## 10-11. Strategi validasi dan kinerja

Acuan: ESA WorldCover 2021 v200 (pseudo-labels, NOT independent ground truth). Desain: 5-fold GroupKFold on 2000 m spatial blocks; 60,000 randomly drawn test pixels from 123 blocks. Skor berikut mengukur KESESUAIAN dengan peta lain, bukan akurasi di lapangan.

| Model | OA | Akurasi seimbang | mIoU | Macro F1 |
| --- | --- | --- | --- | --- |
| logistic_regression | 0,810 | 0,758 | 0,538 | 0,651 |
| gradient_boosting | 0,825 | 0,768 | 0,556 | 0,670 |
| random_forest | 0,816 | 0,759 | 0,545 | 0,659 |

| Kelas | Akurasi pengguna | Akurasi produsen | F1/Dice | IoU | n |
| --- | --- | --- | --- | --- | --- |
| Air (termasuk tambak) | 0,898 | 0,929 | 0,914 | 0,841 | 3263 |
| Pepohonan / hutan | 0,937 | 0,766 | 0,843 | 0,729 | 26096 |
| Semak / rumput / lahan basah | 0,365 | 0,674 | 0,474 | 0,310 | 4157 |
| Lahan pertanian | 0,543 | 0,755 | 0,632 | 0,462 | 2849 |
| Lahan terbangun | 0,922 | 0,890 | 0,906 | 0,828 | 23415 |
| Lahan terbuka | 0,111 | 0,541 | 0,184 | 0,101 | 220 |

| Acuan / prediksi | Air (termasuk tambak) | Pepohonan / hutan | Semak / rumput / lahan basah | Lahan pertanian | Lahan terbangun | Lahan terbuka |
| --- | --- | --- | --- | --- | --- | --- |
| Air (termasuk tambak) | 3033 | 6 | 131 | 19 | 7 | 67 |
| Pepohonan / hutan | 170 | 20002 | 3492 | 1028 | 1353 | 51 |
| Semak / rumput / lahan basah | 118 | 481 | 2801 | 460 | 237 | 60 |
| Lahan pertanian | 10 | 130 | 405 | 2151 | 95 | 58 |
| Lahan terbangun | 20 | 719 | 834 | 294 | 20831 | 717 |
| Lahan terbuka | 25 | 0 | 5 | 8 | 63 | 119 |

| Holdout geografis | OA | mIoU |
| --- | --- | --- |
| train_north_test_south | 0,823 | 0,567 |
| train_south_test_north | 0,802 | 0,494 |

## 12. Statistik tutupan lahan (luas terpetakan, ha)

| Kelas | 2019 | 2021 | 2024 | 2026 | Perubahan 2019-2026 |
| --- | --- | --- | --- | --- | --- |
| Air (termasuk tambak) | 2.081 | 2.144 | 2.078 | 1.966 | -115 |
| Pepohonan / hutan | 10.921 | 13.687 | 12.397 | 9.979 | -941 |
| Semak / rumput / lahan basah | 2.607 | 4.962 | 4.681 | 4.009 | 1.402 |
| Lahan pertanian | 7.041 | 2.588 | 3.387 | 5.141 | -1.900 |
| Lahan terbangun | 15.012 | 14.503 | 15.264 | 16.526 | 1.513 |
| Lahan terbuka | 984 | 762 | 839 | 1.025 | 41 |

Dihitung pada piksel yang teramati di semua periode (99,95% AOI), luas piksel 0,01 ha pada UTM (galat skala di bawah sekitar 0,1%).

![Tutupan lahan](fig_landcover_id.png)

## 13. Matriks transisi (ha) 2019 -> 2026

| Dari / ke | Air (termasuk tambak) | Pepohonan / hutan | Semak / rumput / lahan basah | Lahan pertanian | Lahan terbangun | Lahan terbuka |
| --- | --- | --- | --- | --- | --- | --- |
| Air (termasuk tambak) | 1.757 | 8 | 85 | 57 | 26 | 149 |
| Pepohonan / hutan | 14 | 7.889 | 966 | 967 | 1.039 | 46 |
| Semak / rumput / lahan basah | 97 | 375 | 1.247 | 380 | 425 | 82 |
| Lahan pertanian | 53 | 1.493 | 1.279 | 3.231 | 862 | 123 |
| Lahan terbangun | 6 | 207 | 358 | 434 | 13.702 | 305 |
| Lahan terbuka | 39 | 7 | 74 | 72 | 472 | 320 |

## 14. Perubahan geografis

![Kandidat perubahan](fig_change_id.png)

Selisih peta mentah: 10.500 ha. Kandidat (yakin, >= unit pemetaan minimum): 1.797 ha. Pertambahan lahan terbangun persisten: 169 ha. Kehilangan tutupan pohon persisten (bukan bukti deforestasi): 183 ha.

Baca naik-turun luas kelas dengan hati-hati. Median NDVI musim kemarau berbeda antartahun (2019: 0,44, 2021: 0,50, 2024: 0,47, 2026: 0,40), sehingga sebagian pergeseran antara pepohonan, lahan pertanian, dan vegetasi lain kemungkinan berasal dari tingkat kehijauan dan kekeliruan model, bukan alih fungsi lahan. Selisih peta mentah adalah angka atas yang banyak derau.

| Kecamatan | Tambah terbangun (ha) | Hilang pohon (ha) | Sebanding % |
| --- | --- | --- | --- |
| Mijen | 31,2 | 58,4 | 99,9 |
| Gunungpati | 27,1 | 44,9 | 99,8 |
| Tembalang | 14,9 | 15,5 | 100,0 |
| Banyumanik | 12,4 | 17,6 | 100,0 |
| Genuk | 11,9 | 11,1 | 100,0 |
| Tugu | 10,5 | 1,3 | 100,0 |
| Semarang Utara | 8,8 | 0,3 | 100,0 |
| Semarang Barat | 8,3 | 1,6 | 100,0 |
| Ngaliyan | 7,8 | 1,2 | 100,0 |
| Pedurungan | 6,6 | 9,1 | 100,0 |
| Gajahmungkur | 2,5 | 2,2 | 100,0 |
| Gayamsari | 2,4 | 0,4 | 100,0 |
| Candisari | 0,9 | 2,1 | 100,0 |
| Semarang Timur | 0,7 | 0,2 | 100,0 |
| Semarang Selatan | 0,6 | 0,4 | 99,9 |
| Semarang Tengah | 0,4 | 0,1 | 100,0 |

## 15. Ketidakpastian

Temperature scaling (T=1.21) diuji pada blok yang ditahan dan justru memperburuk kalibrasi (ECE 0.0069 menjadi 0.0269), sehingga TIDAK diterapkan.

| Ambang keyakinan | Berubah (ha) | Berubah jadi terbangun (ha) |
| --- | --- | --- |
| 0.0 | 10.064 | 2.686 |
| 0.5 | 4.255 | 1.160 |
| 0.6 | 1.797 | 544 |
| 0.7 | 727 | 238 |
| 0.8 | 300 | 96 |

| Kelas | 2019 (p5-p95 ha) | 2021 (p5-p95 ha) | 2024 (p5-p95 ha) | 2026 (p5-p95 ha) |
| --- | --- | --- | --- | --- |
| Air (termasuk tambak) | 2.059 - 2.199 | 2.108 - 2.223 | 2.082 - 2.188 | 1.953 - 2.060 |
| Pepohonan / hutan | 10.733 - 11.657 | 13.482 - 14.029 | 12.359 - 12.884 | 9.850 - 10.566 |
| Semak / rumput / lahan basah | 2.474 - 2.951 | 4.820 - 5.142 | 4.488 - 4.843 | 3.764 - 4.240 |
| Lahan pertanian | 6.256 - 7.218 | 2.478 - 2.736 | 3.141 - 3.583 | 4.652 - 5.366 |
| Lahan terbangun | 14.794 - 15.312 | 14.248 - 14.728 | 14.901 - 15.396 | 16.287 - 16.787 |
| Lahan terbuka | 748 - 924 | 544 - 714 | 612 - 786 | 767 - 971 |

Rentang p5-p95 adalah variasi model (ensemble bootstrap blok spasial dari random forest kecil pada sampel piksel), BUKAN selang kepercayaan luas sebenarnya.

## 16. Keterbatasan ilmiah

- Tidak ada data referensi independen: luas terkoreksi akurasi dan selang kepercayaan tidak bisa dihitung.

- Label berasal dari WorldCover 2021; galat produk itu ikut terwarisi model.

- Model hanya dilatih pada 2021; penerapan ke tahun lain menambah pergeseran temporal dan atmosfer.

- Piksel campuran 10 m pada permukiman kampung bertajuk pohon membuat terbangun, pohon, dan sawah mudah tertukar.

- Tambak dipetakan sebagai air; mangrove digabung ke pepohonan; semak, rumput, dan lahan basah satu kelas.

- Lahan terbangun adalah kelas tutupan lahan, bukan tapak bangunan atau penggunaan lahan.

- Ketidaktepatan registrasi antartanggal (sekitar satu piksel) dapat memunculkan perubahan palsu di tepi objek.

- Luas air bergantung pada pasang surut dan muka waduk pada tanggal akuisisi.

## 17. Referensi

- Copernicus Sentinel-2 Level-2A, European Space Agency. https://dataspace.copernicus.eu

- Zanaga, D. et al. (2022). ESA WorldCover 10 m 2021 v200. https://doi.org/10.5281/zenodo.7254221

- Breiman, L. (2001). Random forests. Machine Learning 45, 5-32.

- Guo, C. et al. (2017). On calibration of modern neural networks. ICML.

- Olofsson, P. et al. (2014). Good practices for estimating area and assessing accuracy of land change. Remote Sensing of Environment 148, 42-57.

- OpenStreetMap contributors (ODbL). https://www.openstreetmap.org/copyright

## 18. Reproduksibilitas

earthpulse 0.1.0; 2026-12-31T05:01:02+00:00; manifest.json (config, versions, scene IDs, SHA-256).

| Periode | ID adegan |
| --- | --- |
| 2019 | S2A_49MDN_20190906_1_L2A, S2A_49MDN_20190817_1_L2A, S2B_49MDN_20190802_1_L2A, S2B_49MDN_20191011_1_L2A, S2A_49MDN_20190628_1_L2A, S2B_49MDN_20190613_1_L2A, S2A_49MDN_20190708_1_L2A, S2B_49MDN_20190713_1_L2A, S2A_49MDN_20190608_2_L2A, S2A_49MDN_20191006_3_L2A, S2A_49MDN_20190618_1_L2A, S2B_49MDN_20191001_1_L2A, S2A_49MDN_20190718_1_L2A, S2B_49MDN_20190623_2_L2A |
| 2021 | S2B_49MDN_20210920_4_L2A, S2B_49MDN_20210930_1_L2A, S2B_49MDN_20210811_1_L2A, S2A_49MDN_20210727_1_L2A, S2A_49MDN_20210707_1_L2A, S2A_49MDN_20210826_1_L2A, S2B_49MDN_20211010_1_L2A, S2B_49MDN_20210622_1_L2A, S2B_49MDN_20210910_1_L2A, S2B_49MDN_20210712_1_L2A, S2A_49MDN_20210816_1_L2A, S2A_49MDN_20211025_1_L2A, S2B_49MDN_20210801_1_L2A, S2A_49MDN_20210627_1_L2A |
| 2024 | S2A_49MDN_20240919_0_L2A, S2B_49MDN_20240825_0_L2A, S2B_49MDN_20240716_0_L2A, S2A_49MDN_20240721_0_L2A, S2A_49MDN_20240711_0_L2A, S2B_49MDN_20240914_0_L2A, S2B_49MDN_20240616_0_L2A, S2A_49MDN_20240909_0_L2A, S2A_49MDN_20240820_0_L2A, S2B_49MDN_20240606_0_L2A, S2A_49MDN_20240810_0_L2A, S2A_49MDN_20241029_0_L2A, S2B_49MDN_20240626_0_L2A, S2B_49MDN_20240805_0_L2A |
| 2026 | S2B_49MDN_20261014_0_L2A, S2B_49MDN_20260815_0_L2A, S2C_49MDN_20260611_0_L2A, S2B_49MDN_20260805_0_L2A, S2B_49MDN_20260914_0_L2A, S2C_49MDN_20260929_0_L2A, S2A_49MDN_20260802_0_L2A, S2B_49MDN_20260726_0_L2A, S2A_49MDN_20260603_0_L2A, S2B_49MDN_20260626_0_L2A, S2A_49MDN_20260713_0_L2A, S2C_49MDN_20260820_0_L2A, S2B_49MDN_20260716_0_L2A, S2B_49MDN_20261004_0_L2A |
