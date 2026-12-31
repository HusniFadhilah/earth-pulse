"use client";

import { Title, WithData } from "@/components/ui";
import { useApp } from "@/lib/core";

export default function Page() {
  const { t, num } = useApp();
  const steps: [string, string][] = [
    ["Search Sentinel-2 L2A in a STAC catalog; keep the newest processing baseline per acquisition.", "Cari Sentinel-2 L2A di katalog STAC; simpan baseline pemrosesan terbaru untuk tiap akuisisi."],
    ["Rank scenes by clear fraction inside the AOI; mask cloud, shadow and cirrus with a 30 m buffer.", "Urutkan adegan menurut fraksi jernih di AOI; masker awan, bayangan, dan sirus dengan penyangga 30 m."],
    ["Median composite per dry season on a 10 m UTM grid; keep NoData where nothing was observed.", "Komposit median per musim kemarau pada grid UTM 10 m; pertahankan NoData bila tak teramati."],
    ["Random forest on spectral, index, seasonal-range and 50 m context features; pseudo-labels from ESA WorldCover 2021.", "Random forest pada fitur spektral, indeks, rentang musiman, dan konteks 50 m; label semu dari ESA WorldCover 2021."],
    ["Spatial block cross-validation, north/south holdout, temperature scaling only when it helps.", "Validasi silang blok spasial, holdout utara/selatan, temperature scaling hanya bila membantu."],
    ["Post-classification change on the common mask; confidence filter, minimum mapping unit and temporal persistence.", "Perubahan pasca-klasifikasi pada masker bersama; filter keyakinan, unit pemetaan minimum, dan persistensi."],
  ];
  const sources: [string, string, string, string][] = [
    ["Copernicus Sentinel-2 L2A (AWS, Element 84)", "Free, full and open; attribution required", "https://dataspace.copernicus.eu", "10/20 m"],
    ["ESA WorldCover 2021 v200", "CC BY 4.0", "https://esa-worldcover.org", "10 m"],
    ["OpenStreetMap (boundaries, basemap, place search)", "ODbL 1.0; public tile and Nominatim servers are for light use only", "https://www.openstreetmap.org/copyright", "vector"],
    ["Terrain Tiles on AWS (3D)", "Open data; attribution to Mapzen and source DEMs", "https://registry.opendata.aws/terrain-tiles/", "~30 m here"],
  ];
  const missing: [string, string][] = [
    ["Deep segmentation (U-Net, SegFormer, foundation models) and annotation studio", "Segmentasi deep learning (U-Net, SegFormer, foundation model) dan studio anotasi"],
    ["Radar (Sentinel-1) processing and optical–radar fusion; flood mapping", "Pengolahan radar (Sentinel-1), fusi optik–radar, dan pemetaan banjir"],
    ["Landsat long-term history (before 2019) and land surface temperature", "Riwayat panjang Landsat (sebelum 2019) dan suhu permukaan"],
    ["Dedicated urban, agriculture, coast, heat modules; future simulation", "Modul khusus perkotaan, pertanian, pesisir, panas; simulasi masa depan"],
    ["Accounts, billing, multi-tenancy, scheduled monitoring and alerts", "Akun, penagihan, multi-tenant, pemantauan terjadwal dan notifikasi"],
  ];
  return (
    <>
      <Title>{t("Methods & Licenses", "Metode & Lisensi")}</Title>
      <div className="panel text-sm"><h2 className="mb-2 font-bold">{t("Processing chain", "Rangkaian pengolahan")}</h2><ol className="list-decimal space-y-1 pl-5">{steps.map(([en, id]) => <li key={en}>{t(en, id)}</li>)}</ol></div>
      <WithData>{(s) => <div className="sheet mt-4"><h2 className="mb-2 font-bold">{t("Scenes used in this run", "Adegan yang dipakai")}</h2>
        <div className="scroll max-h-96 overflow-y-auto"><table className="data"><thead><tr><th>ID</th><th>{t("Period", "Periode")}</th><th>{t("Date", "Tanggal")}</th><th>{t("AOI clear %", "Jernih di AOI %")}</th><th>Baseline</th></tr></thead>
          <tbody>{s.periods.flatMap((p) => p.scenes.map((x) => <tr key={x.id}><td>{x.item_url ? <a className="underline" href={x.item_url} target="_blank" rel="noreferrer">{x.id}</a> : x.id}</td><td>{p.label}</td><td className="mono">{x.datetime.slice(0, 10)}</td><td className="mono">{num(x.clear_fraction_aoi * 100, 1)}</td><td className="mono">{x.processing_baseline}</td></tr>))}</tbody></table></div></div>}</WithData>
      <div className="sheet mt-4"><h2 className="mb-2 font-bold">{t("Data sources and licences", "Sumber data dan lisensi")}</h2>
        <div className="scroll"><table className="data"><thead><tr><th>{t("Source", "Sumber")}</th><th>{t("Licence / terms", "Lisensi / ketentuan")}</th><th>{t("Resolution", "Resolusi")}</th></tr></thead>
          <tbody>{sources.map(([n, l, u, r]) => <tr key={n}><td><a className="underline" href={u} target="_blank" rel="noreferrer">{n}</a></td><td className="!whitespace-normal">{l}</td><td>{r}</td></tr>)}</tbody></table></div></div>
      <div className="panel mt-4 text-sm"><h2 className="mb-2 font-bold">{t("Not built yet", "Belum dibangun")}</h2><ul className="list-disc space-y-1 pl-5 text-white/70">{missing.map(([en, id]) => <li key={en}>{t(en, id)}</li>)}</ul></div>
    </>
  );
}
