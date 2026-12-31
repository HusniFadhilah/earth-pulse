"use client";

import type { Map as MLMap } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { assess } from "@/lib/accuracy";
import { useApp, type Summary } from "@/lib/core";
import { download, ExtGate, useExt } from "@/lib/ext";

type Ann = GeoJSON.Feature<GeoJSON.Polygon, { class: number; year: string; note: string; color: string }>;
const read = <T,>(key: string, fallback: T): T => { try { return JSON.parse(localStorage.getItem(key) ?? "") as T; } catch { return fallback; } };
const write = (key: string, value: unknown) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch {} };

function areaHa(ring: number[][]) {
  const k = 111320, lat0 = (ring.reduce((a, p) => a + p[1], 0) / ring.length) * (Math.PI / 180);
  let s = 0;
  for (let i = 0; i < ring.length - 1; i++) s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1];
  return Math.abs(s / 2) * k * k * Math.cos(lat0) / 1e4;
}

function validPolygon(f: any, classes: Summary["classes"]): boolean {
  const ring = f?.geometry?.coordinates?.[0];
  return f?.geometry?.type === "Polygon" && Array.isArray(ring) && ring.length >= 4 && ring.length <= 2000 &&
    ring.every((p: any) => Array.isArray(p) && Math.abs(p[0]) <= 180 && Math.abs(p[1]) <= 90) &&
    !!classes[String(f?.properties?.class)]?.modelled;
}

function Draw({ s }: { s: Summary }) {
  const { t, lang, num, base } = useApp();
  const [items, setItems] = useState<Ann[]>([]);
  const [draft, setDraft] = useState<number[][]>([]);
  const [drawing, setDrawing] = useState(false);
  const [cls, setCls] = useState(5);
  const [year, setYear] = useState(s.meta.periods[s.meta.periods.length - 1]);
  const [layer, setLayer] = useState("truecolor");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => setItems(read<Ann[]>("ep-annotations", [])), []);
  const save = (next: Ann[]) => { setItems(next); write("ep-annotations", next); };
  const color = (c: number) => s.classes[String(c)].color;

  const vectors = useMemo<GeoJSON.FeatureCollection>(() => ({
    type: "FeatureCollection",
    features: [...items, ...(draft.length ? [
      { type: "Feature" as const, properties: { color: "#f8fafc" }, geometry: { type: "LineString" as const, coordinates: draft.length > 1 ? draft : [draft[0], draft[0]] } },
      ...draft.map((p) => ({ type: "Feature" as const, properties: { color: "#f8fafc" }, geometry: { type: "Point" as const, coordinates: p } })),
    ] : [])],
  }), [items, draft]);

  const finish = () => {
    if (draft.length < 3) return;
    save([...items, { type: "Feature", properties: { class: cls, year, note: note.slice(0, 200), color: color(cls) }, geometry: { type: "Polygon", coordinates: [[...draft, draft[0]]] } }]);
    setDraft([]); setDrawing(false); setNote("");
  };
  const importFile = async (file?: File) => {
    if (!file) return;
    if (file.size > 5_000_000) return setMsg(t("File is larger than 5 MB.", "Berkas lebih besar dari 5 MB."));
    try {
      const fc = JSON.parse(await file.text());
      const ok = (fc.features ?? []).filter((f: any) => validPolygon(f, s.classes)).map((f: any) => ({
        type: "Feature", geometry: { type: "Polygon", coordinates: [f.geometry.coordinates[0]] },
        properties: { class: Number(f.properties.class), year: String(f.properties.year ?? year).slice(0, 4), note: String(f.properties.note ?? "").slice(0, 200), color: color(Number(f.properties.class)) },
      }));
      save([...items, ...ok]);
      setMsg(`${ok.length} ${t("polygons imported", "poligon diimpor")}, ${(fc.features ?? []).length - ok.length} ${t("rejected", "ditolak")}.`);
    } catch { setMsg(t("Not a valid GeoJSON file.", "Bukan berkas GeoJSON yang sah.")); }
  };
  const totals = Object.entries(s.classes).filter(([, c]) => c.modelled).map(([k, c]) => {
    const mine = items.filter((f) => f.properties.class === +k);
    return { k, c, n: mine.length, ha: mine.reduce((a, f) => a + areaHa(f.geometry.coordinates[0]), 0) };
  });

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
      <aside className="space-y-3">
        <div className="panel space-y-2 text-sm">
          <label className="block">{t("Class", "Kelas")}<select className="field" value={cls} onChange={(e) => setCls(+e.target.value)}>{totals.map(({ k, c }) => <option key={k} value={k}>{c[lang]}</option>)}</select></label>
          <label className="block">{t("Imagery year", "Tahun citra")}<select className="field" value={year} onChange={(e) => setYear(e.target.value)}>{s.meta.periods.map((p) => <option key={p}>{p}</option>)}</select></label>
          <label className="block">{t("Layer", "Lapisan")}<select className="field" value={layer} onChange={(e) => setLayer(e.target.value)}><option value="truecolor">{t("True colour", "Warna asli")}</option><option value="falsecolor">{t("False colour", "Warna semu")}</option><option value="landcover">{t("Model map", "Peta model")}</option></select></label>
          <input className="field" placeholder={t("Note (optional)", "Catatan (opsional)")} value={note} onChange={(e) => setNote(e.target.value)} />
          <div className="flex flex-wrap gap-2">
            {!drawing ? <button className="btn btn-on" onClick={() => { setDrawing(true); setDraft([]); }}>{t("Draw polygon", "Gambar poligon")}</button> : (
              <>
                <button className="btn btn-on" disabled={draft.length < 3} onClick={finish}>{t("Finish", "Selesai")} ({draft.length})</button>
                <button className="btn" disabled={!draft.length} onClick={() => setDraft(draft.slice(0, -1))}>{t("Undo point", "Hapus titik")}</button>
                <button className="btn" onClick={() => { setDrawing(false); setDraft([]); }}>{t("Cancel", "Batal")}</button>
              </>
            )}
          </div>
          {drawing && <p className="text-xs text-amber">{t("Tap the map to add corners.", "Ketuk peta untuk menambah titik sudut.")}</p>}
        </div>
        <div className="panel space-y-2 text-sm">
          <div className="flex flex-wrap gap-2">
            <button className="btn" disabled={!items.length} onClick={() => download("annotations.geojson", JSON.stringify({ type: "FeatureCollection", features: items }), "application/geo+json")}>{t("Export GeoJSON", "Ekspor GeoJSON")}</button>
            <label className="btn">{t("Import", "Impor")}<input type="file" accept=".geojson,.json" className="hidden" onChange={(e) => { importFile(e.target.files?.[0]); e.target.value = ""; }} /></label>
            <button className="btn" disabled={!items.length} onClick={() => { if (confirm(t("Delete all polygons stored in this browser?", "Hapus semua poligon yang tersimpan di browser ini?"))) save([]); }}>{t("Delete all", "Hapus semua")}</button>
          </div>
          {msg && <p className="text-xs text-white/70">{msg}</p>}
          <p className="text-xs text-white/50">{t("Saved in this browser only; export to keep or share. To retrain with them: ", "Tersimpan di browser ini saja; ekspor untuk menyimpan atau berbagi. Untuk melatih ulang model: ")}<code className="mono">python scripts/train_with_annotations.py annotations.geojson</code></p>
        </div>
      </aside>
      <div>
        <MapView bounds={s.meta.bounds} image={{ url: `${base}web/${s.layers.periods[year][layer]}`, corners: s.layers.corners }} vectors={vectors}
          onClick={(lon, lat) => { if (drawing) setDraft((d) => [...d, [+lon.toFixed(6), +lat.toFixed(6)]]); }} />
        <div className="sheet mt-4">
          <table className="data"><thead><tr><th>{t("Class", "Kelas")}</th><th>{t("Polygons", "Poligon")}</th><th>ha</th></tr></thead>
            <tbody>{totals.map((r) => <tr key={r.k}><td><i className="mr-1.5 inline-block h-3 w-3 rounded-sm align-middle" style={{ background: r.c.color }} />{r.c[lang]}</td><td className="mono">{r.n}</td><td className="mono">{num(r.ha, 1)}</td></tr>)}</tbody></table>
          {items.length > 0 && <table className="data mt-3"><tbody>{items.map((f, i) => <tr key={i}><td>#{i + 1} {s.classes[String(f.properties.class)][lang]} · {f.properties.year} {f.properties.note}</td><td><button className="underline" onClick={() => save(items.filter((_, j) => j !== i))}>{t("delete", "hapus")}</button></td></tr>)}</tbody></table>}
        </div>
      </div>
    </div>
  );
}

function Accuracy({ s }: { s: Summary }) {
  const { t, lang, num, base } = useApp();
  const { data, missing } = useExt<any>("sample.json");
  const [year, setYear] = useState("2026");
  const [idx, setIdx] = useState(0);
  const [refs, setRefs] = useState<Record<string, number>>({});
  const [layer, setLayer] = useState("truecolor");
  const map = useRef<MLMap | null>(null);
  useEffect(() => { setRefs(read(`ep-ref-${year}`, {})); setIdx(0); }, [year]);
  const points = data?.years[year].points ?? [];
  const point = points[idx];
  const goto = () => { if (point) map.current?.jumpTo({ center: [point.lon, point.lat], zoom: 16 }); };
  useEffect(goto, [point?.id]); // eslint-disable-line
  const vectors = useMemo<GeoJSON.FeatureCollection | null>(() => {
    if (!point) return null;
    const dy = 5 / 110574, dx = 5 / (111320 * Math.cos((point.lat * Math.PI) / 180)); // the 10 m pixel being judged
    const ring = [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]].map(([a, b]) => [point.lon + a * dx, point.lat + b * dy]);
    return { type: "FeatureCollection", features: [{ type: "Feature", properties: { color: "#f8fafc" }, geometry: { type: "LineString", coordinates: ring } }] };
  }, [point]);

  return (
    <ExtGate data={data} missing={missing}>{() => {
      const classes = Object.entries(s.classes).filter(([, c]) => c.modelled).map(([k]) => +k);
      const area = data.years[year].mapped_area_ha as Record<string, number>;
      const present = classes.filter((c) => area[String(c)]);
      const counts = present.map((i) => present.map((j) => points.filter((p: any) => p.stratum === i && refs[p.id] === j).length));
      const result = assess(counts, present.map((c) => area[String(c)]));
      const done = points.filter((p: any) => p.id in refs).length;
      const label = (value: number) => {
        const next = { ...refs, [point.id]: value };
        setRefs(next); write(`ep-ref-${year}`, next);
        if (idx < points.length - 1) setIdx(idx + 1);
      };
      const csv = () => ["id,lon,lat,mapped_class,reference_class", ...points.filter((p: any) => p.id in refs).map((p: any) => `${p.id},${p.lon},${p.lat},${p.stratum},${refs[p.id]}`)].join("\n");
      const importCsv = async (file?: File) => {
        if (!file || file.size > 1_000_000) return;
        const ids = new Set(points.map((p: any) => p.id));
        const next = { ...refs };
        for (const line of (await file.text()).split(/\r?\n/).slice(1)) {
          const cells = line.split(","), ref = Number(cells[4]);
          if (ids.has(cells[0]) && (ref === 0 || classes.includes(ref))) next[cells[0]] = ref;
        }
        setRefs(next); write(`ep-ref-${year}`, next);
      };
      const pct = (e: { value: number; ci: number }) => `${num(e.value * 100, 1)} ± ${num(e.ci * 100, 1)}%`;
      return (
        <>
          <p className="mb-3 text-sm text-white/70">{t("Label each square from the imagery, without looking at the model map. The points are a stratified random sample, so your labels give accuracy and area estimates with 95% confidence intervals.", "Beri label tiap kotak dari citra, tanpa melihat peta model. Titik-titiknya sampel acak berstrata, jadi label Anda menghasilkan akurasi dan estimasi luas dengan selang kepercayaan 95%.")}</p>
          <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
            {["2021", "2026"].map((y) => <button key={y} className={`btn ${year === y ? "btn-on" : ""}`} onClick={() => setYear(y)}>{y}</button>)}
            <select className="field !w-auto" value={layer} onChange={(e) => setLayer(e.target.value)}><option value="truecolor">{t("True colour", "Warna asli")}</option><option value="falsecolor">{t("False colour", "Warna semu")}</option></select>
            <span className="mono">{done}/{points.length}</span>
          </div>
          <MapView bounds={s.meta.bounds} height="55vh" vectors={vectors} onMap={(m) => { map.current = m; m.once("load", goto); }}
            image={{ url: `${base}web/${s.layers.periods[year][layer]}`, corners: s.layers.corners }} />
          <div className="panel mt-3">
            <div className="mb-2 flex items-center justify-between text-sm">
              <button className="btn" disabled={idx === 0} onClick={() => setIdx(idx - 1)}>←</button>
              <button className="underline" onClick={goto}>{point.id}{point.id in refs ? ` · ${refs[point.id] ? s.classes[String(refs[point.id])][lang] : t("unsure", "tidak yakin")}` : ""}</button>
              <button className="btn" disabled={idx >= points.length - 1} onClick={() => setIdx(idx + 1)}>→</button>
            </div>
            <div className="flex flex-wrap gap-2">
              {classes.map((c) => <button key={c} className={`btn ${refs[point.id] === c ? "btn-on" : ""}`} onClick={() => label(c)}><i className="mr-1.5 inline-block h-3 w-3 rounded-sm align-middle" style={{ background: s.classes[String(c)].color }} />{s.classes[String(c)][lang]}</button>)}
              <button className="btn" onClick={() => label(0)}>{t("Unsure", "Tidak yakin")}</button>
            </div>
            <div className="mt-3 flex flex-wrap gap-2 text-sm">
              <button className="btn" disabled={!done} onClick={() => download(`reference_${year}.csv`, csv(), "text/csv")}>{t("Export CSV", "Ekspor CSV")}</button>
              <label className="btn">{t("Import CSV", "Impor CSV")}<input type="file" accept=".csv" className="hidden" onChange={(e) => { importCsv(e.target.files?.[0]); e.target.value = ""; }} /></label>
            </div>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Results", "Hasil")}</h2>
            {!result ? <p className="text-sm">{t("Label at least two points in every mapped class to see estimates. The order is random, so keep going.", "Beri label minimal dua titik di setiap kelas peta untuk melihat estimasi. Urutannya acak, jadi lanjutkan saja.")}</p> : (
              <>
                <p className="text-sm">{t("Overall accuracy", "Akurasi total")}: <b className="mono">{pct(result.overall)}</b></p>
                <table className="data"><thead><tr><th>{t("Class", "Kelas")}</th><th>User&apos;s</th><th>Producer&apos;s</th><th>{t("Mapped ha", "Luas peta (ha)")}</th><th>{t("Adjusted ha", "Luas terkoreksi (ha)")}</th></tr></thead>
                  <tbody>{present.map((c, i) => <tr key={c}><td>{s.classes[String(c)][lang]}</td><td className="mono">{pct(result.users[i])}</td><td className="mono">{pct(result.producers[i])}</td><td className="mono">{num(result.area[i].mapped)}</td><td className="mono">{num(result.area[i].value)} ± {num(result.area[i].ci)}</td></tr>)}</tbody></table>
                <p className="mt-2 text-xs text-slate-500">{t("Based on your visual interpretation of 10 m imagery, not a field survey. Skipped or unsure points can bias the estimates; intervals are wide with few labels.", "Berdasarkan interpretasi visual Anda atas citra 10 m, bukan survei lapangan. Titik yang dilewati atau tidak yakin bisa membiaskan estimasi; selang lebar bila label masih sedikit.")}</p>
              </>
            )}
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  const [tab, setTab] = useState<"draw" | "accuracy">("draw");
  return (
    <>
      <Title sub={t("Create your own labels and test the maps against them.", "Buat label sendiri dan uji peta dengannya.")}>{t("Annotate & Accuracy", "Anotasi & Akurasi")}</Title>
      <div className="mb-3 flex gap-2">
        <button className={`btn ${tab === "draw" ? "btn-on" : ""}`} onClick={() => setTab("draw")}>{t("Annotate", "Anotasi")}</button>
        <button className={`btn ${tab === "accuracy" ? "btn-on" : ""}`} onClick={() => setTab("accuracy")}>{t("Accuracy assessment", "Uji akurasi")}</button>
      </div>
      <WithData>{(s) => (tab === "draw" ? <Draw s={s} /> : <Accuracy s={s} />)}</WithData>
    </>
  );
}
