"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Legend, Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { EXT, ExtGate, useExt } from "@/lib/ext";

function Radar({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const { data: r, missing } = useExt<any>("radar/radar.json");
  const [year, setYear] = useState("2026");
  const [other, setOther] = useState("2019");
  const [layer, setLayer] = useState("composite");
  const [compare, setCompare] = useState(false);
  return (
    <ExtGate data={r} missing={missing}>{() => {
      const change = layer === "log_ratio" || layer === "wet_only_water";
      const url = (y: string) => ({ url: `${EXT}radar/web/${change ? r.layers.change[layer] : r.layers[y][layer]}`, corners: r.corners, opacity: 0.95 });
      return (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <select className="field !w-auto" value={layer} onChange={(e) => setLayer(e.target.value)}>
              <option value="composite">{t("Radar composite (VV, VH, VV−VH)", "Komposit radar (VV, VH, VV−VH)")}</option>
              <option value="vh">VH (dB)</option>
              <option value="water">{t("Open water (radar)", "Air terbuka (radar)")}</option>
              <option value="log_ratio">{t("VH change", "Perubahan VH")} {r.change.t1} → {r.change.t2}</option>
              <option value="wet_only_water">{t("Water only in wet season", "Air hanya di musim hujan")} {r.change.t2}</option>
            </select>
            {!change && r.periods.map((p: any) => <button key={p.label} className={`btn ${year === p.label ? "btn-on" : ""}`} onClick={() => setYear(p.label)}>{p.label}</button>)}
            {!change && <label><input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} /> {t("swipe against", "geser banding")}</label>}
            {!change && compare && <select className="field !w-auto" value={other} onChange={(e) => setOther(e.target.value)}>{r.periods.map((p: any) => <option key={p.label}>{p.label}</option>)}</select>}
          </div>
          <MapView bounds={s.meta.bounds} image={url(compare && !change ? other : year)} compare={compare && !change ? url(year) : null} />
          {layer === "log_ratio" && <p className="mt-2 text-xs text-white/60">{t("Red: stronger return (more built structure or roughness). Blue: weaker. Scale −6 to +6 dB.", "Merah: pantulan menguat (bangunan atau kekasaran bertambah). Biru: melemah. Skala −6 sampai +6 dB.")}</p>}
          <div className="sheet mt-4">
            <table className="data"><thead><tr><th>{t("Year", "Tahun")}</th><th>{t("Scenes", "Citra")}</th><th>{t("Water, radar (ha)", "Air, radar (ha)")}</th><th>{t("Water, optical (ha)", "Air, optik (ha)")}</th><th>IoU</th><th>VH median (dB)</th></tr></thead>
              <tbody>{r.periods.map((p: any) => <tr key={p.label}><td>{p.label}</td><td className="mono">{p.scenes}</td><td className="mono">{num(p.water_ha)}</td><td className="mono">{num(p.optical_water_ha)}</td><td className="mono">{num(p.radar_optical_water_iou, 2)}</td><td className="mono">{num(p.median_vh_db, 1)}</td></tr>)}</tbody></table>
          </div>
          <p className="mt-2 text-xs text-white/60">{r.source}. Orbit {r.orbit.join(" ")}. {t("Water threshold", "Ambang air")} VH &lt; {num(r.threshold_vh_db, 1)} dB ({t("tuned once against WorldCover water; not an independent check", "disetel sekali terhadap air WorldCover; bukan uji independen")}). {t("Jan–Mar wet-season water", "Air musim hujan Jan–Mar")}: {num(r.wet_season.water_ha)} ha, {t("of which wet-only", "di antaranya hanya musim hujan")} {num(r.wet_season.wet_only_water_ha)} ha ({t("candidate, not a verified flood map", "kandidat, bukan peta banjir terverifikasi")}).</p>
        </>
      );
    }}</ExtGate>
  );
}

function Landsat({ s }: { s: Summary }) {
  const { t, lang, num } = useApp();
  const { data: l, missing } = useExt<any>("landsat/landsat.json");
  const [period, setPeriod] = useState("2026");
  const [other, setOther] = useState("1997");
  const [layer, setLayer] = useState("landcover");
  const [compare, setCompare] = useState(false);
  return (
    <ExtGate data={l} missing={missing}>{() => {
      const url = (p: string) => ({ url: `${EXT}landsat/web/${l.layers[p][layer]}`, corners: l.corners, opacity: 0.95 });
      const max = Math.max(...l.periods.map((p: any) => p.areas_ha["5"]));
      return (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <select className="field !w-auto" value={layer} onChange={(e) => setLayer(e.target.value)}>
              <option value="landcover">{t("Land cover (30 m)", "Tutupan lahan (30 m)")}</option>
              <option value="truecolor">{t("True colour", "Warna asli")}</option>
              <option value="lst">{t("Surface temperature (24–44 °C)", "Suhu permukaan (24–44 °C)")}</option>
            </select>
            {l.periods.map((p: any) => <button key={p.label} className={`btn ${period === p.label ? "btn-on" : ""}`} onClick={() => setPeriod(p.label)}>{p.label}</button>)}
            <label><input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} /> {t("swipe against", "geser banding")}</label>
            {compare && <select className="field !w-auto" value={other} onChange={(e) => setOther(e.target.value)}>{l.periods.map((p: any) => <option key={p.label}>{p.label}</option>)}</select>}
          </div>
          <MapView bounds={s.meta.bounds} image={url(compare ? other : period)} compare={compare ? url(period) : null} />
          {layer === "landcover" && <div className="mt-2"><Legend summary={s} /></div>}
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Built-up area since the 1990s (model estimate)", "Luas terbangun sejak 1990-an (estimasi model)")}</h2>
            {l.periods.map((p: any) => (
              <div key={p.label} className="mb-1 flex items-center gap-2 text-xs">
                <span className="mono w-10">{p.label}</span>
                <span className="h-3 rounded-r" style={{ width: `${(p.areas_ha["5"] / max) * 70}%`, background: s.classes["5"].color }} />
                <span className="mono">{num(p.areas_ha["5"])} ha</span>
              </div>
            ))}
          </div>
          <div className="sheet mt-4"><table className="data">
            <thead><tr><th>{t("Period", "Periode")}</th><th>{t("Years used", "Tahun dipakai")}</th><th>{t("Scenes", "Citra")}</th><th>{t("Water", "Air")}</th><th>{t("Trees", "Pohon")}</th><th>{t("Built", "Terbangun")}</th><th>LST {t("median", "median")} °C</th><th>{t("Built − trees", "Terbangun − pohon")} °C</th></tr></thead>
            <tbody>{l.periods.map((p: any) => <tr key={p.label}><td>{p.label}</td><td>{p.years[0]}{p.years.length > 1 ? `–${p.years[p.years.length - 1]}` : ""}</td><td className="mono">{p.scenes}</td><td className="mono">{num(p.areas_ha["1"])}</td><td className="mono">{num(p.areas_ha["2"])}</td><td className="mono">{num(p.areas_ha["5"])}</td><td className="mono">{num(p.lst_median_c, 1)}</td><td className="mono">{num(p.built_minus_trees_c, 1)}</td></tr>)}</tbody>
          </table></div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Agreement with WorldCover (spatial cross-validation)", "Kecocokan dengan WorldCover (validasi silang spasial)")}</h2>
            <table className="data"><thead><tr><th>{t("Class", "Kelas")}</th><th>User&apos;s</th><th>Producer&apos;s</th><th>IoU</th></tr></thead>
              <tbody>{Object.entries<any>(l.validation.report.per_class).map(([c, v]) => <tr key={c}><td>{s.classes[c][lang]}</td><td className="mono">{num(v.precision_users, 2)}</td><td className="mono">{num(v.recall_producers, 2)}</td><td className="mono">{num(v.iou, 2)}</td></tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{t("Cropland, other vegetation and bare ground are unreliable at 30 m: read only water, trees and built-up. Temperatures come from different dates, so compare classes within a period rather than periods with each other.", "Pertanian, vegetasi lain, dan lahan terbuka tidak andal pada 30 m: baca hanya air, pepohonan, dan terbangun. Suhu berasal dari tanggal berbeda, jadi bandingkan antarkelas dalam satu periode, bukan antarperiode.")}</p>
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  const [tab, setTab] = useState<"radar" | "landsat">("radar");
  return (
    <>
      <Title sub={t("Sentinel-1 radar sees through cloud; Landsat reaches back to the 1990s.", "Radar Sentinel-1 menembus awan; Landsat menjangkau sampai 1990-an.")}>Radar & Landsat</Title>
      <div className="mb-3 flex gap-2">
        <button className={`btn ${tab === "radar" ? "btn-on" : ""}`} onClick={() => setTab("radar")}>Sentinel-1 (radar)</button>
        <button className={`btn ${tab === "landsat" ? "btn-on" : ""}`} onClick={() => setTab("landsat")}>Landsat 1997–2026</button>
      </div>
      <WithData>{(s) => (tab === "radar" ? <Radar s={s} /> : <Landsat s={s} />)}</WithData>
    </>
  );
}
