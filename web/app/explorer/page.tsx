"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import MapView from "@/components/MapView";
import { Legend, Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";

const LAYERS: Record<string, [string, string, [number, number, string]?]> = {
  truecolor: ["True colour (B4-B3-B2)", "Warna asli (B4-B3-B2)"],
  falsecolor: ["False colour (B8-B4-B3)", "Warna semu (B8-B4-B3)"],
  landcover: ["Land cover (model)", "Tutupan lahan (model)"],
  ndvi: ["NDVI", "NDVI", [-0.2, 0.9, "linear-gradient(90deg,#a50026,#fdae61,#ffffbf,#a6d96a,#006837)"]],
  ndwi: ["NDWI", "NDWI", [-0.6, 0.6, "linear-gradient(90deg,#67001f,#f4a582,#f7f7f7,#92c5de,#053061)"]],
  mndwi: ["MNDWI", "MNDWI", [-0.6, 0.6, "linear-gradient(90deg,#67001f,#f4a582,#f7f7f7,#92c5de,#053061)"]],
  ndbi: ["NDBI", "NDBI", [-0.5, 0.4, "linear-gradient(90deg,#2d004b,#b2abd2,#f7f7f7,#fdb863,#7f3b08)"]],
  confidence: ["Model confidence", "Keyakinan model", [0.3, 1, "linear-gradient(90deg,#440154,#31688e,#35b779,#fde725)"]],
  entropy: ["Prediction entropy", "Entropi prediksi", [0, 1, "linear-gradient(90deg,#fcfbfd,#9e9ac8,#3f007d)"]],
  observations: ["Clear observations", "Jumlah pengamatan jernih", [0, 14, "linear-gradient(90deg,#00224e,#575d6d,#a59c74,#fee838)"]],
};

function useInspector(s: Summary, base: string) {
  const cache = useRef<Record<string, Promise<CanvasRenderingContext2D>>>({});
  const load = (name: string) => (cache.current[base + name] ??= new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = img.width; c.height = img.height;
      const ctx = c.getContext("2d", { willReadFrequently: true })!;
      ctx.drawImage(img, 0, 0);
      resolve(ctx);
    };
    img.onerror = reject;
    img.src = base + "web/" + name;
  }));
  return async (lon: number, lat: number) => {
    const R = 6378137;
    const x = R * (lon * Math.PI) / 180, y = R * Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
    const [x0, y0, x1, y1] = s.layers.mercator_bounds, [w, h] = s.layers.size;
    const col = Math.floor(((x - x0) / (x1 - x0)) * w), row = Math.floor(((y1 - y) / (y1 - y0)) * h);
    if (col < 0 || row < 0 || col >= w || row >= h) return null;
    const rows = await Promise.all(s.meta.periods.map(async (p) => {
      const d = (await load(s.layers.periods[p].data)).getImageData(col, row, 1, 1).data;
      return { period: p, inside: d[3] > 0, cls: d[0], conf: d[1] ? (d[1] - 1) / 254 : null, count: d[2] };
    }));
    return rows[0].inside ? { lon, lat, rows } : null;
  };
}

function Explorer({ s }: { s: Summary }) {
  const { t, lang, num, base } = useApp();
  const last = s.meta.periods.length - 1;
  const [year, setYear] = useState(last);
  const [other, setOther] = useState(0);
  const [compare, setCompare] = useState(false);
  const [layer, setLayer] = useState("landcover");
  const [change, setChange] = useState("");
  const [opacity, setOpacity] = useState(0.9);
  const [basemap, setBasemap] = useState(true);
  const [districts, setDistricts] = useState<GeoJSON.FeatureCollection | null>(null);
  const [showDistricts, setShowDistricts] = useState(true);
  const [point, setPoint] = useState<Awaited<ReturnType<ReturnType<typeof useInspector>>>>(null);
  const [playing, setPlaying] = useState(false);
  const inspect = useInspector(s, base);

  useEffect(() => {
    if (base.startsWith("/data/")) fetch(base + "kecamatan.geojson").then((r) => (r.ok ? r.json() : null)).then(setDistricts).catch(() => {});
  }, [base]);
  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setYear((y) => (y + 1) % s.meta.periods.length), 1400);
    return () => clearInterval(id);
  }, [playing, s.meta.periods.length]);

  const img = (i: number) => ({ url: `${base}web/${s.layers.periods[s.meta.periods[i]][layer]}`, corners: s.layers.corners, opacity });
  const image = useMemo(() => change
    ? { url: `${base}web/${s.layers.change[change]}`, corners: s.layers.corners, opacity }
    : img(compare ? other : year), [base, s, change, layer, year, other, compare, opacity]); // eslint-disable-line
  const period = s.periods[year];
  const meta = LAYERS[layer];
  const cls = (c: number) => s.classes[String(c)]?.[lang] ?? t("no observation", "tidak teramati");

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
      <aside className="space-y-3">
        <div className="panel space-y-2">
          <label className="block text-xs text-white/60">{t("Time", "Waktu")}: <b className="mono text-base text-cloud">{period.label}</b></label>
          <input type="range" min={0} max={last} value={year} onChange={(e) => { setYear(+e.target.value); setPlaying(false); }} className="w-full accent-sat" />
          <div className="mono flex justify-between text-xs text-white/50">{s.meta.periods.map((p) => <span key={p}>{p}</span>)}</div>
          <button className={`btn ${playing ? "btn-on" : ""}`} onClick={() => setPlaying(!playing)}>{playing ? t("Stop", "Berhenti") : t("Play years", "Putar tahun")}</button>
          <p className="text-xs text-white/40">{t("Only observed composites are shown; nothing is interpolated.", "Hanya komposit hasil pengamatan; tidak ada interpolasi.")}</p>
        </div>
        <div className="panel space-y-2 text-sm">
          <label className="block text-xs text-white/60">{t("Layer", "Lapisan")}</label>
          <select className="field" value={layer} onChange={(e) => { setLayer(e.target.value); setChange(""); }}>
            {Object.entries(LAYERS).map(([k, v]) => <option key={k} value={k}>{t(v[0], v[1])}</option>)}
          </select>
          <label className="block text-xs text-white/60">{t("Change layer", "Lapisan perubahan")} ({s.transitions.t1}→{s.transitions.t2})</label>
          <select className="field" value={change} onChange={(e) => { setChange(e.target.value); setCompare(false); }}>
            <option value="">{t("off", "mati")}</option>
            <option value="builtup_gain">{t("Persistent built-up gain", "Terbangun baru persisten")}</option>
            <option value="candidate">{t("Candidate change (new class)", "Kandidat perubahan (kelas akhir)")}</option>
            <option value="all_change">{t("Raw map difference", "Selisih peta mentah")}</option>
            <option value="dndvi">{t("NDVI difference", "Selisih NDVI")}</option>
          </select>
          <label className="flex items-center gap-2"><input type="checkbox" checked={compare} disabled={!!change} onChange={(e) => setCompare(e.target.checked)} /> {t("Swipe compare with", "Geser bandingkan dengan")}
            <select className="field !w-24" value={other} onChange={(e) => setOther(+e.target.value)}>
              {s.meta.periods.map((p, i) => <option key={p} value={i}>{p}</option>)}
            </select></label>
          {compare && <p className="mono text-xs text-white/60">← {s.meta.periods[other]} | {period.label} →</p>}
          <label className="block text-xs text-white/60">{t("Opacity", "Transparansi")}<input type="range" min={0.2} max={1} step={0.05} value={opacity} onChange={(e) => setOpacity(+e.target.value)} className="w-full accent-sat" /></label>
          <label className="flex gap-2"><input type="checkbox" checked={basemap} onChange={(e) => setBasemap(e.target.checked)} /> {t("Basemap", "Peta dasar")}</label>
          <label className="flex gap-2"><input type="checkbox" checked={showDistricts} onChange={(e) => setShowDistricts(e.target.checked)} /> {t("District boundaries", "Batas kecamatan")}</label>
        </div>
        <div className="panel space-y-1 text-xs">
          <h3 className="text-sm font-bold">{t("Layer provenance", "Asal lapisan")}</h3>
          <div>{t("Source", "Sumber")}: Copernicus Sentinel-2 L2A{layer === "landcover" || change ? " · " + t("model trained on ESA WorldCover 2021", "model dilatih pada ESA WorldCover 2021") : ""}</div>
          <div>{t("Observation window", "Rentang pengamatan")}: <span className="mono">{change ? `${s.periods[0].start} – ${s.periods[last].end}` : `${period.start} – ${period.end}`}</span></div>
          <div>{t("Resolution", "Resolusi")}: {s.meta.resolution_m} m {t("grid (SWIR/red-edge native 20 m)", "grid (SWIR/red-edge asli 20 m)")}</div>
          <div>{t("Processing", "Pengolahan")}: {t("median composite, cloud-masked; preliminary", "komposit median, awan dimasker; awal")}</div>
          {change === "builtup_gain" && <div><i className="mr-1 inline-block h-3 w-3" style={{ background: "#ff2d55" }} />{t("non-built in first two periods, built in last two", "bukan terbangun pada dua periode awal, terbangun pada dua periode akhir")}</div>}
          {change === "dndvi" && <div>{t("brown = NDVI fell, green = rose (−0.5…0.5)", "cokelat = NDVI turun, hijau = naik (−0,5…0,5)")}</div>}
          {!change && meta[2] && <div><div className="my-1 h-2 rounded" style={{ background: meta[2][2] }} /><div className="mono flex justify-between"><span>{meta[2][0]}</span><span>{meta[2][1]}</span></div></div>}
          {(layer === "landcover" || change === "candidate" || change === "all_change") && <Legend summary={s} />}
        </div>
      </aside>
      <section>
        <MapView height="74vh" bounds={s.meta.bounds} image={image} compare={compare && !change ? img(year) : null}
          basemap={basemap} outline={showDistricts ? districts : null} onClick={(x, y) => inspect(x, y).then(setPoint)} />
        <div className="panel mt-3 text-sm">
          {!point ? <span className="text-white/60">{t("Click inside the city to inspect a 10 m pixel.", "Klik di dalam kota untuk memeriksa satu piksel 10 m.")}</span> : (
            <>
              <div className="mono mb-2 text-xs">{num(point.lat, 5)}, {num(point.lon, 5)}</div>
              <div className="scroll"><table className="w-full text-xs"><thead><tr className="text-left text-white/50">
                <th>{t("Period", "Periode")}</th><th>{t("Class", "Kelas")}</th><th>{t("Confidence", "Keyakinan")}</th><th>{t("Clear obs.", "Pengamatan jernih")}</th></tr></thead>
                <tbody>{point.rows.map((r) => <tr key={r.period} className="border-t border-white/10"><td className="mono py-1">{r.period}</td><td>{cls(r.cls)}</td>
                  <td className="mono">{r.conf === null ? "—" : `${num(r.conf * 100)}%${r.conf < s.meta.confident_threshold ? " · " + t("low", "rendah") : ""}`}</td>
                  <td className="mono">{r.count}</td></tr>)}</tbody></table></div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title>{t("Earth Explorer", "Penjelajah Bumi")}</Title><WithData>{(s) => <Explorer s={s} />}</WithData></>);
}
