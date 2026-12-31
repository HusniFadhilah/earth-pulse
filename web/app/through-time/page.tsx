"use client";

import { useEffect, useState } from "react";
import MapView from "@/components/MapView";
import { Legend, Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, useExt } from "@/lib/ext";

// at 30 m only these classes are reliable enough to read as a long series
const SERIES = ["5", "2", "1"];

function Journey({ s }: { s: Summary }) {
  const { t, lang, num } = useApp();
  const { data: l, missing } = useExt<any>("landsat/landsat.json");
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [layer, setLayer] = useState("truecolor");
  const [compare, setCompare] = useState(false);
  const n = l?.periods.length ?? 0;
  useEffect(() => {
    if (!l) return;
    // fetch every frame up front so playback does not flash
    l.periods.forEach((p: any) => { new Image().src = `${EXT}landsat/web/${l.layers[p.label][layer]}`; });
  }, [l, layer]);
  useEffect(() => {
    if (!playing || !n) return;
    const id = setInterval(() => setI((v) => (v + 1) % n), 1800);
    return () => clearInterval(id);
  }, [playing, n]);

  return (
    <ExtGate data={l} missing={missing}>{() => {
      const p = l.periods[i], first = l.periods[0];
      const url = (label: string) => ({ url: `${EXT}landsat/web/${l.layers[label][layer]}`, corners: l.corners, opacity: 0.95 });
      const years = (x: any) => (x.years.length > 1 ? `${x.years[0]}–${x.years[x.years.length - 1]}` : `${x.years[0]}`);
      return (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <button className={`btn ${playing ? "btn-on" : ""}`} onClick={() => { setPlaying(!playing); setCompare(false); }}>{playing ? t("Stop", "Berhenti") : t("Play", "Putar")}</button>
            {l.periods.map((x: any, k: number) => <button key={x.label} className={`btn ${i === k ? "btn-on" : ""}`} onClick={() => { setI(k); setPlaying(false); }}>{x.label}</button>)}
            <select className="field !w-auto" value={layer} onChange={(e) => setLayer(e.target.value)} aria-label={t("Layer", "Lapisan")}>
              <option value="truecolor">{t("True colour", "Warna asli")}</option>
              <option value="landcover">{t("Land cover (model)", "Tutupan lahan (model)")}</option>
              <option value="lst">{t("Surface temperature", "Suhu permukaan")}</option>
            </select>
            <label><input type="checkbox" checked={compare} onChange={(e) => { setCompare(e.target.checked); setPlaying(false); }} /> {t("swipe against", "geser banding")} {first.label}</label>
          </div>
          <MapView bounds={s.meta.bounds} image={url(compare ? first.label : p.label)} compare={compare ? url(p.label) : null} />
          {layer === "landcover" && <div className="mt-2"><Legend summary={s} /></div>}
          <p className="mono mt-2 text-xs text-white/60">{p.label}: {t("scenes from", "citra dari")} {years(p)} · {p.scenes} {t("scenes", "citra")} · {p.platforms.join(", ")} · {l.resolution_m} m</p>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Mapped area per period (ha)", "Luas terpetakan per periode (ha)")}</h2>
            <div className="grid gap-4 md:grid-cols-3">
              {SERIES.map((c) => {
                const max = Math.max(...l.periods.map((x: any) => x.areas_ha[c]));
                return (
                  <div key={c}>
                    <div className="mb-1 text-sm font-semibold">{s.classes[c][lang]}</div>
                    {l.periods.map((x: any, k: number) => (
                      <button key={x.label} onClick={() => { setI(k); setPlaying(false); }} className={`flex w-full items-center gap-2 rounded px-1 py-0.5 text-xs ${k === i ? "bg-slate-200" : ""}`}>
                        <span className="mono w-9 text-left">{x.label}</span>
                        <span className="h-3 rounded-r" style={{ width: `${(x.areas_ha[c] / max) * 62}%`, background: s.classes[c].color }} />
                        <span className="mono">{num(x.areas_ha[c])}</span>
                      </button>
                    ))}
                  </div>
                );
              })}
            </div>
            <p className="mt-2 text-xs text-slate-500">{t("Model estimates on 30 m Landsat, trained on 2021 labels, without ground reference. Early sensors and uneven scene counts move these numbers; read the direction over decades, not single steps. Each period pools scenes from the years shown.", "Estimasi model pada Landsat 30 m, dilatih dengan label 2021, tanpa referensi lapangan. Sensor lama dan jumlah citra yang tidak sama ikut menggeser angka; baca arahnya lintas dekade, bukan tiap langkah. Tiap periode menggabungkan citra dari tahun yang tertera.")}</p>
            <CsvButton name="landsat_through_time.csv" rows={l.periods.map((x: any) => ({ period: x.label, years: years(x), scenes: x.scenes, water_ha: x.areas_ha["1"], trees_ha: x.areas_ha["2"], built_ha: x.areas_ha["5"], lst_median_c: x.lst_median_c }))} />
          </div>
          <p className="mt-3 text-sm"><a className="text-sat underline" href="/explorer/">{t("Sentinel-2 at 10 m, 2019–2026, is in the Earth Explorer.", "Sentinel-2 10 m, 2019–2026, ada di Penjelajah.")}</a></p>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (
    <>
      <Title sub={t("Five observed periods from the 1990s to 2026. Nothing between them is interpolated.", "Lima periode pengamatan dari 1990-an sampai 2026. Tidak ada interpolasi di antaranya.")}>{t("Earth Through Time", "Bumi Lintas Waktu")}</Title>
      <WithData>{(s) => <Journey s={s} />}</WithData>
    </>
  );
}
