# EARTH PULSE

*A Living Planet. Measured Through Time.* — platform analisis perubahan bumi berbasis citra satelit.

Ini **MVP**, bukan seluruh spesifikasi. Yang sudah jalan: satu alur lengkap dengan data satelit nyata untuk
Kota Semarang (musim kemarau 2019, 2021, 2024, 2026), aplikasi web dwibahasa, API analisis, laporan, dan ekspor GIS.

Tambahan untuk pilot: radar Sentinel-1, riwayat Landsat 1997-2026 beserta suhu permukaan, model U-Net, transformer, dan DeepLab kecil, alat anotasi
dan penilaian akurasi, simulasi pertumbuhan lahan terbangun, pemantauan terjadwal, serta modul Panas, Air, Perkotaan, Ruang Hijau, Pertanian, dan Pesisir per kecamatan.
Semua angka luas adalah **estimasi peta awal**: belum ada data referensi lapangan.

## Menjalankan

```bash
pip install -r requirements.txt
python scripts/run_pilot.py              # unduh Sentinel-2, klasifikasi, laporan (±5 menit di 2 core CPU bila data sudah di-cache; unduhan pertama lebih lama, cache ±3 GB)
python scripts/publish_web_data.py       # salin hasil ke web/public/data/semarang
cd web && npm install && npm run build && cd ..
uvicorn api.main:app                     # http://localhost:8000 (web + API)
python -m pytest -q
```

## Analisis tambahan

```bash
pip install -r requirements-dl.txt              # menambah PyTorch, untuk model deep learning
python scripts/run_extensions.py                # radar, landsat, deep, transformer, deeplab, futures, sample, modules, shift (setelah run_pilot.py)
python scripts/publish_web_data.py
python scripts/train_with_annotations.py anotasi.geojson   # latih ulang dengan poligon dari halaman Anotasi
python scripts/pulse_watch.py                   # satu kali pemantauan
pip install nbformat nbclient ipykernel matplotlib
python scripts/make_notebooks.py                # tulis dan jalankan notebook 00-19 (bisa dipilih: ... 05 09)
```

Pemantauan otomatis: `.github/workflows/pulse-watch.yml` berjalan tanggal 5 dan 20 tiap bulan (bisa juga dipicu
manual di tab Actions). Hasilnya di-commit ke `web/public/data/watch/`, dan sebuah issue dibuka bila luas kandidat
melewati ambang. Repo privat memakai kuota menit GitHub Actions.

Pengembangan frontend: `cd web && NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev`.

## Model foundation, banjir, dan peringatan email

```bash
python -c "import sys;sys.path.insert(0,'engine');from earthpulse import prithvi;prithvi.download()"  # 129 MB, checksum dicek
python scripts/run_extensions.py prithvi prithvi_scratch flood
```

Peta banjir adalah kandidat dan tidak andal (lihat docs/LIMITATIONS.md).

**Peringatan email.** Saat ambang Pulse Watch terlampaui, issue "Pulse Watch alert" menandai pemilik repo, sehingga
GitHub mengirim email sesuai pengaturan notifikasi akun. Uji: Actions > Pulse Watch > Run workflow, centang
`test_email`. Untuk email langsung (opsional), isi sendiri secrets di Settings > Secrets and variables > Actions:
`SMTP_HOST`, `SMTP_PORT` (465 atau 587), `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_EMAIL_TO`.

## Konfigurasi API (variabel lingkungan)

| Variabel | Fungsi | Default |
|---|---|---|
| `EARTHPULSE_API_KEY` | wajib header `X-API-Key` untuk menjalankan/menghapus analisis | kosong (terbuka) |
| `EARTHPULSE_MAX_AREA_KM2` | batas luas area | 150 |
| `EARTHPULSE_DATA` | folder cache dan hasil | `data/` |
| `EARTHPULSE_CORS` | origin yang diizinkan | `http://localhost:3000` |

## Deployment

- **Statis saja** (tanpa analisis baru): unggah `web/out/` ke hosting statis mana pun. Halaman pilot, peta, 3D,
  katalog, dan unduhan berfungsi; tombol analisis menjelaskan bahwa backend tidak tersedia.
- **Lengkap**: `docker build -t earthpulse . && docker run -p 8000:8000 -v ep-data:/app/data earthpulse`
  (Dockerfile belum diuji). Sediakan minimal 2 vCPU, 4 GB RAM.
- API **tidak** punya akun pengguna atau isolasi tenant. Jangan dibuka ke publik tanpa proxy berautentikasi.
- Server tile dan pencarian OpenStreetMap publik hanya untuk pemakaian ringan; ganti penyedia untuk produksi.

## Struktur

`engine/earthpulse/` mesin analisis · `api/` FastAPI · `web/` Next.js + MapLibre · `scripts/` · `tests/` ·
`notebooks/` · `docs/` · `data/aoi/` batas wilayah (OSM, ODbL)

Lihat `docs/METHODOLOGY.md`, `docs/LIMITATIONS.md`, `docs/DATA_SOURCES.md`, `docs/STATUS.md`.
