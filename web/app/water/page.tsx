"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, Legend, useExt } from "@/lib/ext";

function Water({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const { data: w, missing } = useExt<any>("modules/water.json");
  const [view, setView] = useState("persistence");
  return (
    <ExtGate data={w} missing={missing}>{() => {
      const first = w.years[0], last = w.years[w.years.length - 1];
      const image = view === "wet"
        ? { url: `${EXT}radar/web/${w.wet_only_layer}`, corners: w.wet_only_corners }
        : { url: `${EXT}modules/web/${w.layers[view]}`, corners: w.corners };
      return (
        <>
          <div className="mb-3 flex flex-wrap gap-2">
            {[["persistence", t("Permanence", "Ketetapan")], ["change", `${t("Change", "Perubahan")} ${first}–${last}`], ["wet", t("Wet season only", "Hanya musim hujan")]].map(([k, l]) => <button key={k} className={`btn ${view === k ? "btn-on" : ""}`} onClick={() => setView(k)}>{l}</button>)}
          </div>
          <MapView bounds={s.meta.bounds} image={image} />
          <Legend items={view === "persistence" ? [["#2a78d6", t("Water in every year", "Air di semua tahun")], ["#199e9e", t("Water in some years", "Air di sebagian tahun")]]
            : view === "change" ? [["#3987e5", t("New water", "Air baru")], ["#d95926", t("No longer water", "Bukan air lagi")]]
              : [["#00e5ff", `${t("Water in", "Air pada")} Jan–Mar ${last}, ${t("not in the dry season", "tidak pada kemarau")}`]]} />
          <div className="mt-4 grid grid-cols-2 gap-2">
            {[[t("Every year", "Semua tahun"), w.permanent_ha], [t("Some years", "Sebagian tahun"), w.intermittent_ha], [t("New", "Baru"), w.new_ha], [t("Lost", "Hilang"), w.lost_ha]].map(([l, v]) => <div key={l as string} className="panel"><div className="text-xs text-slate-400">{l}</div><div className="mono text-xl">{num(v as number)} ha</div></div>)}
          </div>
          {view === "wet" && <p className="mt-2 text-sm">{num(w.wet_season.wet_only_water_ha)} ha {t("appear as water only in the wet season (includes flooded rice fields; not a verified flood map).", "tampak sebagai air hanya di musim hujan (termasuk sawah tergenang; bukan peta banjir terverifikasi).")}</p>}
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Two sensors, year by year (ha)", "Dua sensor, per tahun (ha)")}</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("Year", "Tahun")}</th><th>{t("Optical", "Optik")}</th><th>Radar</th><th>{t("Both agree", "Keduanya")}</th></tr></thead>
              <tbody>{w.yearly.map((y: any) => <tr key={y.label}><td>{y.label}</td><td className="mono">{num(y.optical_ha)}</td><td className="mono">{num(y.radar_ha)}</td><td className="mono">{num(y.both_ha)}</td></tr>)}</tbody></table></div>
            <p className="mt-2 text-xs text-slate-400">{t("All figures above count water only where optical and radar agree, so they are conservative. Fishponds count as water.",
              "Angka di atas hanya menghitung air bila optik dan radar sepakat, jadi cenderung lebih kecil. Tambak dihitung sebagai air.")}</p>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("By district (ha)", "Per kecamatan (ha)")}</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th><th>{t("Every year", "Semua tahun")}</th><th>{t("Some years", "Sebagian")}</th><th>{t("New", "Baru")}</th><th>{t("Lost", "Hilang")}</th></tr></thead>
              <tbody>{w.districts.map((d: any) => <tr key={d.name}><td>{d.name}</td><td className="mono">{num(d.permanent_ha)}</td><td className="mono">{num(d.intermittent_ha)}</td><td className="mono">{num(d.new_ha)}</td><td className="mono">{num(d.lost_ha)}</td></tr>)}</tbody></table></div>
            <CsvButton name="water_districts.csv" rows={w.districts} />
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Where is water permanent, and where does it come and go?", "Di mana air menetap, dan di mana datang dan pergi?")}>{t("Water", "Air")}</Title>
    <WithData>{(s) => <Water s={s} />}</WithData></>);
}
