"use client";

import type { Map as MLMap } from "maplibre-gl";
import { useMemo, useRef, useState } from "react";
import MapView from "@/components/MapView";
import { Title } from "@/components/ui";
import { useApp } from "@/lib/core";

const STAC = "https://earth-search.aws.element84.com/v1";
const COLLECTIONS: [string, string, string, string][] = [
  ["sentinel-2-l2a", "Sentinel-2 L2A", "10 / 20 / 60 m", "Copernicus Sentinel terms"],
  ["landsat-c2-l2", "Landsat C2 L2", "30 m (thermal 100 m)", "USGS public domain; assets are requester-pays"],
  ["sentinel-1-grd", "Sentinel-1 GRD (radar)", "10 m pixel, ~20 m resolution", "Copernicus Sentinel terms; requester-pays"],
];

export default function Catalog() {
  const { t, num } = useApp();
  const [collection, setCollection] = useState("sentinel-2-l2a");
  const [from, setFrom] = useState("2026-06-01");
  const [to, setTo] = useState("2026-10-31");
  const [cloud, setCloud] = useState(30);
  const [items, setItems] = useState<any[]>([]);
  const [next, setNext] = useState<any>(null);
  const [status, setStatus] = useState("");
  const [sel, setSel] = useState<string | null>(null);
  const map = useRef<MLMap | null>(null);
  const info = COLLECTIONS.find((c) => c[0] === collection)!;

  async function run(more = false) {
    const b = map.current?.getBounds();
    if (!more && !b) return;
    const body = more ? next : {
      collections: [collection], bbox: [b!.getWest(), b!.getSouth(), b!.getEast(), b!.getNorth()],
      datetime: `${from}T00:00:00Z/${to}T23:59:59Z`, limit: 24,
      ...(collection === "sentinel-1-grd" ? {} : { query: { "eo:cloud_cover": { lt: cloud } } }),
    };
    setStatus(t("Searching…", "Mencari…"));
    try {
      const r = await fetch(STAC + "/search", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      if (r.status === 429) throw new Error(t("rate limited, try again shortly", "dibatasi laju, coba lagi sebentar"));
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = await r.json();
      const n = d.links?.find((l: any) => l.rel === "next");
      setNext(n?.body ?? null);
      const all = more ? [...items, ...d.features] : d.features;
      setItems(all);
      setStatus(all.length ? `${all.length} ${t("scenes", "adegan")}` : t("No scenes match. Widen the dates or cloud limit.", "Tidak ada adegan. Perlebar tanggal atau batas awan."));
    } catch (e: any) {
      setStatus(`${t("Search failed", "Pencarian gagal")}: ${e.message}`);
    }
  }

  const footprints = useMemo<GeoJSON.FeatureCollection>(() => ({ type: "FeatureCollection",
    features: items.filter((i) => !sel || i.id === sel).map((i) => ({ type: "Feature", properties: {}, geometry: i.geometry })) }), [items, sel]);

  return (
    <>
      <Title sub={t("Live search of a public STAC catalog from your browser. The search area is the current map view.", "Pencarian langsung ke katalog STAC publik dari peramban Anda. Area pencarian adalah tampilan peta saat ini.")}>{t("Satellite Catalog", "Katalog Satelit")}</Title>
      <div className="panel flex flex-wrap items-end gap-3 text-sm">
        <label>{t("Collection", "Koleksi")}<select className="field" value={collection} onChange={(e) => { setCollection(e.target.value); setItems([]); setNext(null); }}>{COLLECTIONS.map((c) => <option key={c[0]} value={c[0]}>{c[1]}</option>)}</select></label>
        <label>{t("From", "Dari")}<input type="date" className="field" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
        <label>{t("To", "Sampai")}<input type="date" className="field" value={to} onChange={(e) => setTo(e.target.value)} /></label>
        {collection !== "sentinel-1-grd" && <label>{t("Max cloud %", "Awan maks %")} {cloud}<input type="range" min={5} max={100} step={5} value={cloud} onChange={(e) => setCloud(+e.target.value)} className="w-32 accent-sat" /></label>}
        <button className="btn btn-on" onClick={() => run()}>{t("Search this view", "Cari di tampilan ini")}</button>
        <span className="text-white/60">{status}</span>
      </div>
      <div className="mt-3 grid gap-4 lg:grid-cols-2">
        <MapView height="65vh" bounds={[110.27, -7.12, 110.51, -6.92]} vectors={footprints} onMap={(m) => (map.current = m)} />
        <div className="max-h-[65vh] space-y-2 overflow-y-auto">
          <p className="text-xs text-white/50">{info[1]}: {info[2]} · {info[3]}. {t("Cloud % is for the whole tile, not your area.", "Persen awan untuk seluruh tile, bukan area Anda.")}</p>
          {items.map((i) => {
            const p = i.properties, thumb = i.assets?.thumbnail?.href, self = i.links?.find((l: any) => l.rel === "self")?.href;
            return (
              <div key={i.id} onClick={() => setSel(sel === i.id ? null : i.id)} className={`panel flex cursor-pointer gap-3 text-xs ${sel === i.id ? "!border-sat" : ""}`}>
                {thumb?.startsWith("https://") && <img src={thumb} alt="" className="h-20 w-20 rounded object-cover" loading="lazy" />}
                <div className="min-w-0 space-y-0.5">
                  <div className="mono break-all">{i.id}</div>
                  <div>{p.datetime?.slice(0, 10)} · {p.platform} · {p["eo:cloud_cover"] !== undefined ? `${num(p["eo:cloud_cover"], 1)}% ${t("cloud", "awan")}` : "SAR"} · {p["proj:code"] ?? (p["proj:epsg"] ? `EPSG:${p["proj:epsg"]}` : "")}</div>
                  <div className="text-white/50">{p["s2:processing_baseline"] ? `baseline ${p["s2:processing_baseline"]} · ` : ""}{Object.keys(i.assets).filter((k) => !k.endsWith("-jp2")).length} {t("assets", "aset")}</div>
                  {self && <a className="text-sat underline" href={self} target="_blank" rel="noreferrer">{t("Full metadata", "Metadata lengkap")}</a>}
                </div>
              </div>
            );
          })}
          {next && <button className="btn w-full" onClick={() => run(true)}>{t("Load more", "Muat lagi")}</button>}
        </div>
      </div>
    </>
  );
}
