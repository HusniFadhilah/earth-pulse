"use client";

import { useEffect, useMemo, useState } from "react";
import MapView from "@/components/MapView";
import { Title } from "@/components/ui";
import { API, useApp } from "@/lib/core";

type Geo = GeoJSON.Polygon | GeoJSON.MultiPolygon;
type Saved = { name: string; aoi: Geo };

function polygonsOf(g: any): number[][][][] {
  if (!g) return [];
  if (g.type === "FeatureCollection") return g.features.flatMap((f: any) => polygonsOf(f.geometry));
  if (g.type === "Feature") return polygonsOf(g.geometry);
  if (g.type === "Polygon") return [g.coordinates];
  if (g.type === "MultiPolygon") return g.coordinates;
  return [];
}
function toGeo(input: any): Geo {
  const p = polygonsOf(input);
  if (!p.length) throw new Error("no polygon found");
  const flat = p.flat(2);
  if (flat.some(([x, y]) => !(Math.abs(x) <= 180 && Math.abs(y) <= 90))) throw new Error("coordinates must be WGS84 lon/lat");
  return p.length === 1 ? { type: "Polygon", coordinates: p[0] } : { type: "MultiPolygon", coordinates: p };
}
function kmlToGeo(text: string): Geo {
  const doc = new DOMParser().parseFromString(text, "application/xml");
  if (doc.querySelector("parsererror")) throw new Error("invalid KML");
  const rings = [...doc.getElementsByTagName("Polygon")].map((p) => [...p.getElementsByTagName("coordinates")].map((c) =>
    c.textContent!.trim().split(/\s+/).map((s) => s.split(",").slice(0, 2).map(Number))));
  return toGeo({ type: "MultiPolygon", coordinates: rings });
}
function boundsOf(g: Geo): [number, number, number, number] {
  const pts = polygonsOf(g).flat(2);
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}
const rect = (w: number, s: number, e: number, n: number): Geo => ({ type: "Polygon", coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]] });

export default function Analyze() {
  const { t, num } = useApp();
  const [aoi, setAoi] = useState<Geo | null>(null);
  const [name, setName] = useState("AOI");
  const [view, setView] = useState<[number, number, number, number]>([110.27, -7.12, 110.51, -6.92]);
  const [mode, setMode] = useState<"" | "polygon" | "rect">("");
  const [points, setPoints] = useState<number[][]>([]);
  const [query, setQuery] = useState("");
  const [bbox, setBbox] = useState("110.42,-7.08,110.47,-7.03");
  const [districts, setDistricts] = useState<any>(null);
  const [saved, setSaved] = useState<Saved[]>([]);
  const [years, setYears] = useState([2019, 2026]);
  const [msg, setMsg] = useState("");
  const [api, setApi] = useState<boolean | null>(null);
  const [key, setKey] = useState("");
  const [estimate, setEstimate] = useState<any>(null);
  const [job, setJob] = useState<any>(null);

  useEffect(() => {
    fetch("/data/semarang/kecamatan.geojson").then((r) => r.json()).then(setDistricts).catch(() => {});
    fetch(`${API}/api/health`).then((r) => r.ok && r.headers.get("content-type")?.includes("json") ? setApi(true) : setApi(false)).catch(() => setApi(false));
    try { setSaved(JSON.parse(localStorage.getItem("ep-aois") ?? "[]")); } catch {}
  }, []);
  useEffect(() => {
    if (!job?.id || ["done", "failed", "cancelled"].includes(job.status)) return;
    const id = setTimeout(async () => {
      try { setJob(await (await fetch(`${API}/api/jobs/${job.id}`)).json()); } catch {}
    }, 3000);
    return () => clearTimeout(id);
  }, [job]);

  const use = (g: Geo, label: string, fit = true) => { setAoi(g); setName(label); setEstimate(null); setMode(""); setPoints([]); if (fit) setView(boundsOf(g)); };
  const fail = (e: any) => setMsg(String(e.message ?? e));
  const persist = (list: Saved[]) => { setSaved(list); try { localStorage.setItem("ep-aois", JSON.stringify(list)); } catch { setMsg(t("Browser storage unavailable", "Penyimpanan peramban tidak tersedia")); } };
  const headers: Record<string, string> = { "content-type": "application/json", ...(key ? { "x-api-key": key } : {}) };

  const onClick = (lon: number, lat: number) => {
    if (mode === "polygon") setPoints((p) => [...p, [lon, lat]]);
    if (mode === "rect") {
      if (!points.length) setPoints([[lon, lat]]);
      else use(rect(Math.min(lon, points[0][0]), Math.min(lat, points[0][1]), Math.max(lon, points[0][0]), Math.max(lat, points[0][1])), t("Rectangle", "Persegi"), false);
    }
  };
  async function search() {
    setMsg("");
    try {
      const r = await fetch(`https://nominatim.openstreetmap.org/search?format=json&polygon_geojson=1&polygon_threshold=0.0005&limit=1&q=${encodeURIComponent(query)}`);
      const [hit] = await r.json();
      if (!hit) return setMsg(t("Place not found", "Tempat tidak ditemukan"));
      const [s, n, w, e] = hit.boundingbox.map(Number);
      if (["Polygon", "MultiPolygon"].includes(hit.geojson?.type)) use(toGeo(hit.geojson), hit.display_name.split(",")[0]);
      else { setView([w, s, e, n]); setMsg(t("Found a point only: draw the area.", "Hanya berupa titik: gambar areanya.")); }
    } catch (e) { fail(e); }
  }
  async function upload(file: File) {
    setMsg("");
    try {
      if (file.size > 5 * 1024 * 1024) throw new Error("file > 5 MB");
      const ext = file.name.split(".").pop()!.toLowerCase();
      if (ext === "kml") use(kmlToGeo(await file.text()), file.name);
      else if (ext === "json" || ext === "geojson") use(toGeo(JSON.parse(await file.text())), file.name);
      else {
        if (!api) throw new Error(t("GeoPackage and shapefile need the API running", "GeoPackage dan shapefile memerlukan API yang berjalan"));
        const form = new FormData(); form.append("file", file);
        const r = await fetch(`${API}/api/aoi/convert`, { method: "POST", body: form, headers: key ? { "x-api-key": key } : {} });
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail);
        use(toGeo(d), file.name);
      }
    } catch (e) { fail(e); }
  }
  async function call(path: string, start: boolean) {
    setMsg("");
    try {
      const r = await fetch(`${API}/api/${path}`, { method: "POST", headers, body: JSON.stringify({ name, aoi, years }) });
      const d = await r.json();
      if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail));
      if (start) setJob({ id: d.id, status: "queued", log: [] }); else setEstimate(d);
    } catch (e) { fail(e); }
  }

  const draft = useMemo<GeoJSON.FeatureCollection>(() => ({ type: "FeatureCollection", features: [
    ...(aoi ? [{ type: "Feature" as const, properties: {}, geometry: aoi }] : []),
    ...(points.length > 1 ? [{ type: "Feature" as const, properties: {}, geometry: { type: "LineString" as const, coordinates: points } }] : []),
  ] }), [aoi, points]);
  const [initial] = useState<[number, number, number, number]>([110.27, -7.12, 110.51, -6.92]);

  return (
    <>
      <Title sub={t("Define an area of interest, then run the same pipeline on it.", "Tentukan area kajian, lalu jalankan alur analisis yang sama.")}>{t("Area & Analysis", "Area & Analisis")}</Title>
      <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
        <aside className="space-y-3 text-sm">
          <div className="panel space-y-2">
            <h3 className="font-bold">1. {t("Area of interest", "Area kajian")}</h3>
            <div className="flex gap-1"><input className="field" placeholder={t("Place name", "Nama tempat")} value={query} onChange={(e) => setQuery(e.target.value)} onKeyDown={(e) => e.key === "Enter" && search()} /><button className="btn" onClick={search}>{t("Find", "Cari")}</button></div>
            <select className="field" value="" onChange={(e) => { const f = districts?.features[+e.target.value]; if (f) use(toGeo(f.geometry), f.properties.name); }}>
              <option value="">{t("District of Semarang…", "Kecamatan di Semarang…")}</option>
              {districts?.features.map((f: any, i: number) => <option key={f.properties.name} value={i}>{f.properties.name}</option>)}
            </select>
            <div className="flex gap-1">
              <button className={`btn ${mode === "polygon" ? "btn-on" : ""}`} onClick={() => { setMode("polygon"); setPoints([]); setAoi(null); }}>{t("Draw polygon", "Gambar poligon")}</button>
              <button className={`btn ${mode === "rect" ? "btn-on" : ""}`} onClick={() => { setMode("rect"); setPoints([]); setAoi(null); }}>{t("Rectangle", "Persegi")}</button>
              {mode === "polygon" && points.length >= 3 && <button className="btn" onClick={() => use({ type: "Polygon", coordinates: [[...points, points[0]]] }, t("Polygon", "Poligon"), false)}>{t("Finish", "Selesai")}</button>}
            </div>
            {mode && <p className="text-xs text-amber">{mode === "rect" ? t("Click two opposite corners.", "Klik dua sudut berseberangan.") : t(`Click the vertices (${points.length}).`, `Klik titik-titik sudut (${points.length}).`)}</p>}
            <div className="flex gap-1"><input className="field mono" value={bbox} onChange={(e) => setBbox(e.target.value)} aria-label="bbox" /><button className="btn" onClick={() => { const v = bbox.split(",").map(Number); if (v.length === 4 && v.every(Number.isFinite) && v[0] < v[2] && v[1] < v[3]) use(rect(v[0], v[1], v[2], v[3]), "BBox"); else setMsg("W,S,E,N"); }}>{t("Coords", "Koordinat")}</button></div>
            <label className="block text-xs text-white/60">GeoJSON · KML · GeoPackage · Shapefile (.zip)<input type="file" accept=".geojson,.json,.kml,.gpkg,.zip" className="field mt-1" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} /></label>
            {aoi && <div className="flex flex-wrap gap-1">
              <button className="btn" onClick={() => persist([...saved.filter((x) => x.name !== name), { name, aoi }])}>{t("Save", "Simpan")}</button>
              <a className="btn" download="aoi.geojson" href={`data:application/geo+json,${encodeURIComponent(JSON.stringify({ type: "Feature", properties: { name }, geometry: aoi }))}`}>GeoJSON ↓</a>
            </div>}
            {saved.map((x) => <div key={x.name} className="flex justify-between"><button className="text-sat underline" onClick={() => use(x.aoi, x.name)}>{x.name}</button><button className="text-white/50" onClick={() => persist(saved.filter((y) => y !== x))}>{t("delete", "hapus")}</button></div>)}
          </div>
          <div className="panel space-y-2">
            <h3 className="font-bold">2. {t("Periods (dry season, Jun–Oct)", "Periode (kemarau, Jun–Okt)")}</h3>
            <div className="flex flex-wrap gap-2">{[2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026].map((y) => <label key={y}><input type="checkbox" checked={years.includes(y)} onChange={() => { setEstimate(null); setYears(years.includes(y) ? years.filter((v) => v !== y) : years.length < 4 ? [...years, y].sort() : years); }} /> {y}</label>)}</div>
          </div>
          <div className="panel space-y-2">
            <h3 className="font-bold">3. {t("Run", "Jalankan")}</h3>
            {api === false && <p className="text-xs text-amber">{t("No analysis API reachable. This static view shows the finished pilot only. To run new areas, start the backend:", "API analisis tidak terjangkau. Tampilan statis ini hanya menyajikan pilot yang sudah jadi. Untuk menganalisis area baru, jalankan backend:")}<code className="mono mt-1 block">uvicorn api.main:app</code></p>}
            {api && <>
              <input className="field" type="password" placeholder={t("API key (if set)", "Kunci API (jika diatur)")} value={key} onChange={(e) => setKey(e.target.value)} />
              <div className="flex gap-1"><button className="btn" disabled={!aoi || years.length < 2} onClick={() => call("estimate", false)}>{t("Estimate", "Perkirakan")}</button>
                <button className="btn btn-on" disabled={!estimate || ["queued", "running"].includes(job?.status)} onClick={() => call("jobs", true)}>{t("Run analysis", "Jalankan analisis")}</button></div>
            </>}
            {estimate && <p className="mono text-xs">{num(estimate.area_km2, 1)} km² · {num(estimate.pixels)} px · ~{num(estimate.download_mb)} MB {t("download", "unduhan")} · ~{num(estimate.disk_mb)} MB disk · ~{num(estimate.peak_ram_gb, 1)} GB RAM · ~{num(estimate.runtime_minutes, 1)} {t("min", "mnt")} · CPU</p>}
            {job && <div className="text-xs">
              <b>{job.status}</b>{job.error && <span className="text-coral"> · {job.error}</span>}
              <pre className="mono max-h-40 overflow-auto whitespace-pre-wrap">{job.log?.join("\n")}</pre>
              {["queued", "running"].includes(job.status) && <button className="btn" onClick={() => fetch(`${API}/api/jobs/${job.id}/cancel`, { method: "POST", headers }).catch(fail)}>{t("Cancel", "Batalkan")}</button>}
              {job.status === "done" && <div className="flex gap-1"><button className="btn btn-on" onClick={() => { location.href = `/?run=${job.id}`; }}>{t("Open results", "Buka hasil")}</button>
                <button className="btn" onClick={async () => { const r = await fetch(`${API}/api/runs/${job.id}`, { method: "DELETE", headers }); if (r.ok) { try { sessionStorage.removeItem("ep-run"); } catch {} setJob(null); } else setMsg(`HTTP ${r.status}`); }}>{t("Delete my data", "Hapus data saya")}</button></div>}
            </div>}
            {msg && <p className="text-xs text-coral">{msg}</p>}
          </div>
        </aside>
        <Fitted view={view} initial={initial} draft={draft} onClick={onClick} />
      </div>
    </>
  );
}

function Fitted({ view, initial, draft, onClick }: { view: [number, number, number, number]; initial: [number, number, number, number]; draft: GeoJSON.FeatureCollection; onClick: (x: number, y: number) => void }) {
  const [map, setMap] = useState<any>(null);
  useEffect(() => { map?.fitBounds(view, { padding: 30 }); }, [map, view]);
  return <MapView height="80vh" bounds={initial} vectors={draft} onClick={onClick} onMap={setMap} />;
}
