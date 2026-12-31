"use client";

import type { Map as MLMap } from "maplibre-gl";
import { useRef, useState } from "react";
import MapView from "@/components/MapView";
import { Legend, Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";

function Globe({ s }: { s: Summary }) {
  const { t, base } = useApp();
  const [year, setYear] = useState(s.meta.periods.length - 1);
  const [layer, setLayer] = useState("truecolor");
  const [exag, setExag] = useState(2);
  const map = useRef<MLMap | null>(null);
  const [w, so, e, n] = s.meta.bounds;
  const file = layer === "builtup_gain" ? s.layers.change.builtup_gain : s.layers.periods[s.meta.periods[year]][layer];
  const fly = () => {
    const m = map.current;
    if (!m) return;
    const stops: [number, number, number][] = [[(w + e) / 2, so + (n - so) * 0.25, -10], [w + (e - w) * 0.35, (so + n) / 2, 60], [(w + e) / 2, n - (n - so) * 0.3, 160], [(w + e) / 2, (so + n) / 2, 0]];
    let i = 0;
    const next = () => {
      if (i >= stops.length || map.current !== m) return;
      const [lon, lat, bearing] = stops[i++];
      m.once("moveend", next);
      m.easeTo({ center: [lon, lat], bearing, pitch: 65, zoom: 12.3, duration: 4500 });
    };
    next();
  };
  return (
    <>
      <div className="panel flex flex-wrap items-center gap-2 text-sm">
        {s.meta.periods.map((p, i) => <button key={p} className={`btn ${i === year ? "btn-on" : ""}`} onClick={() => setYear(i)}>{p}</button>)}
        <select className="field !w-56" value={layer} onChange={(ev) => setLayer(ev.target.value)}>
          <option value="truecolor">{t("True colour", "Warna asli")}</option><option value="landcover">{t("Land cover", "Tutupan lahan")}</option>
          <option value="ndvi">NDVI</option><option value="entropy">{t("Uncertainty (entropy)", "Ketidakpastian (entropi)")}</option>
          <option value="builtup_gain">{t("Persistent built-up gain", "Terbangun baru persisten")}</option>
        </select>
        <label className="flex items-center gap-2 text-xs">{t("Vertical exaggeration", "Eksagerasi vertikal")} {exag}×<input type="range" min={1} max={4} step={0.5} value={exag} onChange={(ev) => setExag(+ev.target.value)} className="accent-sat" /></label>
        <button className="btn btn-on" onClick={fly}>{t("Fly through", "Terbang menyusuri")}</button>
      </div>
      <div className="mt-3"><MapView height="70vh" bounds={s.meta.bounds} terrain={exag} onMap={(m) => (map.current = m)}
        image={{ url: base + "web/" + file, corners: s.layers.corners, opacity: 0.92 }} /></div>
      {layer === "landcover" && <div className="mt-2"><Legend summary={s} /></div>}
      <p className="mt-2 text-xs text-white/50">{t("Terrain: open Terrain Tiles (mostly SRTM here), ground surface only, roughly 30 m source. No buildings are modelled or invented.",
        "Medan: Terrain Tiles terbuka (umumnya SRTM di sini), hanya permukaan tanah, sumber sekitar 30 m. Tidak ada bangunan yang dimodelkan atau dikarang.")}</p>
    </>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title>{t("3D Earth Explorer", "Penjelajah Bumi 3D")}</Title><WithData>{(s) => <Globe s={s} />}</WithData></>);
}
