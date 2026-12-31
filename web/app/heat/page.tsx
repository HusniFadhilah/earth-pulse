"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, Legend, useExt } from "@/lib/ext";

function Heat({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const { data: h, missing } = useExt<any>("modules/heat.json");
  const [view, setView] = useState("anomaly");
  const [period, setPeriod] = useState<string | null>(null);
  return (
    <ExtGate data={h} missing={missing}>{() => {
      const year = period ?? h.last;
      const layer = view === "anomaly" ? h.layers[`anomaly_${year}`] : h.layers.persistent;
      const signed = (v: number) => `${v > 0 ? "+" : ""}${num(v, 1)}`;
      return (
        <>
          <div className="mb-3 flex flex-wrap gap-2">
            <button className={`btn ${view === "anomaly" ? "btn-on" : ""}`} onClick={() => setView("anomaly")}>{t("Hotter or cooler", "Lebih panas/sejuk")}</button>
            <button className={`btn ${view === "persistent" ? "btn-on" : ""}`} onClick={() => setView("persistent")}>{t("Persistent hotspots", "Titik panas menetap")}</button>
          </div>
          {view === "anomaly" && <div className="mb-3 flex flex-wrap gap-2">{h.periods.map((p: string) => <button key={p} className={`btn ${year === p ? "btn-on" : ""}`} onClick={() => setPeriod(p)}>{p}</button>)}</div>}
          <MapView bounds={s.meta.bounds} image={{ url: `${EXT}modules/web/${layer}`, corners: h.corners, opacity: 0.9 }} />
          {view === "anomaly" ? (
            <div className="mt-2 text-xs">
              <div className="h-3 rounded" style={{ background: "linear-gradient(90deg,#053061,#4393c3,#f7f7f7,#d6604d,#67001f)" }} />
              <div className="mt-1 flex justify-between"><span>−6 °C</span><span>{t("city median", "median kota")}</span><span>+6 °C</span></div>
            </div>
          ) : <Legend items={[["#e66767", t(`Hottest 10% in at least ${h.persistent_min_periods} of ${h.periods.length} periods`, `10% terpanas di sedikitnya ${h.persistent_min_periods} dari ${h.periods.length} periode`)]]} />}
          <div className="panel mt-4"><div className="text-xs text-slate-400">{t("Persistent hotspot area", "Luas titik panas menetap")}</div><div className="mono text-2xl">{num(h.persistent_ha)} ha</div></div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Tree cover and surface temperature", "Tutupan pohon dan suhu permukaan")} · {h.last}</h2>
            {h.tree_bins.map((b: any) => {
              const temps = h.tree_bins.map((x: any) => x.lst_median_c), lo = Math.min(...temps) - 2, hi = Math.max(...temps);
              return (
                <div key={b.tree_from_pct} className="mb-1 flex items-center gap-2 text-xs">
                  <span className="mono w-20">{b.tree_from_pct}–{b.tree_to_pct}%</span>
                  <span className="h-3 rounded-r" style={{ width: `${((b.lst_median_c - lo) / (hi - lo)) * 55}%`, background: "#d95926" }} />
                  <span className="mono">{num(b.lst_median_c, 1)} °C</span>
                </div>
              );
            })}
            <p className="mt-2 text-xs text-slate-400">{t(`Share of each 30 m pixel under trees, land below ${h.lowland_max_m} m only. Bars start 2 °C below the coolest group. This is an association, not proof that planting trees lowers temperature by this much.`,
              `Porsi tiap piksel 30 m yang tertutup pohon, hanya lahan di bawah ${h.lowland_max_m} m. Batang dimulai 2 °C di bawah kelompok tersejuk. Ini hubungan statistik, bukan bukti bahwa menanam pohon menurunkan suhu sebesar itu.`)}</p>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("By district, hottest first", "Per kecamatan, terpanas dulu")}</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th><th>{t("vs city", "vs kota")} {h.last} (°C)</th><th>{t("vs city", "vs kota")} {h.periods[0]}</th><th>{t("Hotspot ha", "Titik panas ha")}</th><th>{t("Trees %", "Pohon %")}</th><th>{t("Built %", "Terbangun %")}</th><th>{t("Elevation m", "Ketinggian m")}</th></tr></thead>
              <tbody>{h.districts.map((d: any) => <tr key={d.name}><td>{d.name}</td><td className="mono">{signed(d.anomaly_last_c)}</td><td className="mono">{signed(d.anomaly_first_c)}</td><td className="mono">{num(d.persistent_ha)}</td><td className="mono">{num(d.tree_pct)}</td><td className="mono">{num(d.built_pct)}</td><td className="mono">{num(d.elevation_m)}</td></tr>)}</tbody></table></div>
            <CsvButton name="heat_districts.csv" rows={h.districts} />
          </div>
          <p className="mt-3 text-xs text-slate-500">{t("Landsat land-surface temperature at the morning overpass, not air temperature. Compare places within a period; scene dates differ between periods.",
            "Suhu permukaan Landsat saat satelit lewat pagi hari, bukan suhu udara. Bandingkan antar tempat dalam satu periode; tanggal citra berbeda antar periode.")}</p>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Which places stay hotter than the rest of the city?", "Tempat mana yang terus lebih panas daripada bagian kota lain?")}>{t("Heat", "Panas")}</Title>
    <WithData>{(s) => <Heat s={s} />}</WithData></>);
}
