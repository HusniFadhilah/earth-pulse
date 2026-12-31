"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { EXT, ExtGate, useExt } from "@/lib/ext";

function Futures({ s }: { s: Summary }) {
  const { t, lang, num } = useApp();
  const { data: f, missing } = useExt<any>("futures/futures.json");
  const [key, setKey] = useState("trend");
  return (
    <ExtGate data={f} missing={missing}>{() => {
      const sc = f.scenarios[key], v = f.validation;
      const bars = [...f.observed.map((o: any) => ({ ...o, sim: false })), ...sc.results.map((r: any) => ({ year: r.year, built_ha: r.built_ha, sim: true }))];
      const max = Math.max(...Object.values<any>(f.scenarios).flatMap((x) => x.results.map((r: any) => r.built_ha)));
      return (
        <>
          <div className="mb-3 flex flex-wrap gap-2">
            {Object.entries<any>(f.scenarios).map(([k, x]) => <button key={k} className={`btn ${key === k ? "btn-on" : ""}`} onClick={() => setKey(k)}>{lang === "id" ? x.label_id : x.label_en}</button>)}
          </div>
          <div className="relative">
            <MapView bounds={s.meta.bounds} image={{ url: `${EXT}futures/web/${f.layers[key]}`, corners: f.corners, opacity: 0.95 }} />
            <div className="pointer-events-none absolute left-2 top-2 rounded bg-violet px-2 py-1 text-xs font-bold">{t("SIMULATION", "SIMULASI")}</div>
          </div>
          <div className="mt-2 flex flex-wrap gap-3 text-xs">
            {[["#9ca3af", `${t("Built in", "Terbangun")} ${f.base_year}`], ["#f97316", `${t("Added by", "Tambahan s.d.")} ${f.horizon[0]}`], ["#8b5cf6", `${t("Added by", "Tambahan s.d.")} ${f.horizon[1]}`]].map(([c, l]) => <span key={c} className="flex items-center gap-1.5"><i className="inline-block h-3 w-3 rounded-sm" style={{ background: c }} />{l}</span>)}
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Built-up area (ha)", "Luas terbangun (ha)")}</h2>
            {bars.map((b: any) => (
              <div key={b.year} className="mb-1 flex items-center gap-2 text-xs">
                <span className="mono w-10">{b.year}</span>
                <span className="h-3 rounded-r" style={{ width: `${(b.built_ha / max) * 65}%`, background: b.sim ? "#8b5cf6" : s.classes["5"].color }} />
                <span className="mono">{num(b.built_ha)}{b.sim ? ` (${t("simulated", "simulasi")})` : ""}</span>
              </div>
            ))}
            <table className="data mt-3"><thead><tr><th>{t("Converted from (ha)", "Berasal dari (ha)")}</th>{sc.results.map((r: any) => <th key={r.year}>{t("by", "s.d.")} {r.year}</th>)}</tr></thead>
              <tbody>{Object.keys(sc.results[0].converted_from_ha).map((c) => <tr key={c}><td>{s.classes[c][lang]}</td>{sc.results.map((r: any) => <td key={r.year} className="mono">{num(r.converted_from_ha[c])}</td>)}</tr>)}</tbody></table>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("How good is the placement?", "Seberapa tepat penempatannya?")}</h2>
            <p className="text-sm">{t("Calibrated on", "Dikalibrasi pada")} {v.calibration}, {t("tested on", "diuji pada")} {v.test}. Figure of Merit <b className="mono">{num(v.model.figure_of_merit, 3)}</b> {t("against", "dibanding")} <b className="mono">{num(v.random_baseline.figure_of_merit, 3)}</b> {t("for random placement", "untuk penempatan acak")} (AUC {num(v.auc, 2)}).</p>
            <p className="mt-2 text-sm">{t("A Figure of Merit this low means individual simulated pixels are mostly wrong. Read the maps as where pressure is likely, never as a parcel-level forecast.", "Figure of Merit sekecil ini berarti sebagian besar piksel simulasi secara individual keliru. Baca peta sebagai arah tekanan pembangunan, bukan ramalan per bidang lahan.")}</p>
            <ul className="mt-2 list-disc pl-5 text-xs text-slate-500">
              <li>{t("What-if scenarios, not forecasts. Trend", "Skenario andai-andai, bukan ramalan. Tren")}: {num(f.rate_ha_per_year)} ha/{t("year, from four dates", "tahun, dari empat titik waktu")}.</li>
              <li>{t("Roads, zoning, land prices, flooding and policy are not included.", "Jalan, tata ruang, harga lahan, banjir, dan kebijakan tidak diperhitungkan.")}</li>
            </ul>
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (
    <>
      <Title sub={t("Where could built-up land spread next?", "Ke mana lahan terbangun bisa meluas?")}>Earth Futures</Title>
      <WithData>{(s) => <Futures s={s} />}</WithData>
    </>
  );
}
