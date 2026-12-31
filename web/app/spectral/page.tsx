"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Histogram, SceneSeries } from "@/components/charts";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";

const FORMULAS: Record<string, string> = {
  ndvi: "(B08 − B04) / (B08 + B04)", evi: "2.5 (B08 − B04) / (B08 + 6·B04 − 7.5·B02 + 1)", savi: "1.5 (B08 − B04) / (B08 + B04 + 0.5)",
  ndwi: "(B03 − B08) / (B03 + B08)", mndwi: "(B03 − B11) / (B03 + B11)", ndbi: "(B11 − B08) / (B11 + B08)", ndmi: "(B08 − B11) / (B08 + B11)",
  nbr: "(B08 − B12) / (B08 + B12)", bsi: "((B11+B04) − (B08+B02)) / ((B11+B04) + (B08+B02))", ndre: "(B08 − B05) / (B08 + B05)",
};

function Lab({ s }: { s: Summary }) {
  const { t, num, base } = useApp();
  const [index, setIndex] = useState("ndvi");
  const [year, setYear] = useState(s.meta.periods.length - 1);
  const label = s.meta.periods[year];
  const png = s.layers.periods[label][index];
  return (
    <>
      <div className="panel flex flex-wrap items-center gap-3">
        <select className="field !w-40" value={index} onChange={(e) => setIndex(e.target.value)}>{Object.keys(FORMULAS).map((k) => <option key={k} value={k}>{k.toUpperCase()}</option>)}</select>
        {s.meta.periods.map((p, i) => <button key={p} className={`btn ${i === year ? "btn-on" : ""}`} onClick={() => setYear(i)}>{p}</button>)}
        <code className="mono text-xs text-white/70">{index.toUpperCase()} = {FORMULAS[index]}</code>
      </div>
      <div className="mt-4">
        {png ? <MapView height="52vh" bounds={s.meta.bounds} image={{ url: base + "web/" + png, corners: s.layers.corners }} />
          : <div className="panel text-sm">{t("Map tiles are rendered for NDVI, EVI, NDWI, MNDWI and NDBI; statistics below cover every index.", "Peta dirender untuk NDVI, EVI, NDWI, MNDWI, dan NDBI; statistik di bawah mencakup semua indeks.")}</div>}
      </div>
      <div className="sheet mt-4">
        <h2 className="mb-2 font-bold">{index.toUpperCase()}: {t("distribution and statistics", "sebaran dan statistik")}</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{s.periods.map((p) => <Histogram key={p.label} counts={p.indices[index].histogram} edges={p.indices[index].bin_edges} label={p.label} />)}</div>
        <div className="scroll mt-3"><table className="data"><thead><tr><th>{t("Period", "Periode")}</th><th>{t("Mean", "Rerata")}</th><th>P10</th><th>Median</th><th>P90</th></tr></thead>
          <tbody>{s.periods.map((p) => { const x = p.indices[index]; return <tr key={p.label}><td>{p.label}</td>{[x.mean, x.p10, x.median, x.p90].map((v, i) => <td key={i} className="mono">{num(v, 3)}</td>)}</tr>; })}</tbody></table></div>
      </div>
      <div className="sheet mt-4">
        <h2 className="font-bold">{t("NDVI per acquisition (city median)", "NDVI per akuisisi (median kota)")}</h2>
        <p className="mb-2 text-xs text-slate-500">{t("Partly cloudy scenes sample different places, so dots are not strictly comparable. No trend test: four dry seasons are too few.", "Adegan berawan sebagian mencuplik lokasi berbeda, jadi titik tidak sepenuhnya sebanding. Tanpa uji tren: empat musim kemarau terlalu sedikit.")}</p>
        <SceneSeries summary={s} />
      </div>
      <p className="mt-3 text-xs text-white/50">{t("A spectral index alone is not evidence of a land-cover type.", "Indeks spektral saja bukan bukti jenis tutupan lahan.")}</p>
    </>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title>{t("Spectral Lab", "Lab Spektral")}</Title><WithData>{(s) => <Lab s={s} />}</WithData></>);
}
