"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Title } from "@/components/ui";
import { useApp } from "@/lib/core";
import { download } from "@/lib/ext";

const KEYS = { "ep-aois": "name", "ep-annotations": "properties" } as const;
type Key = keyof typeof KEYS;

function read(key: Key): any[] {
  try { const v = JSON.parse(localStorage.getItem(key) ?? "[]"); return Array.isArray(v) ? v : []; } catch { return []; }
}
const valid: Record<Key, (x: any) => boolean> = {
  "ep-aois": (x) => typeof x?.name === "string" && ["Polygon", "MultiPolygon"].includes(x?.aoi?.type) && Array.isArray(x.aoi.coordinates),
  "ep-annotations": (x) => x?.geometry?.type === "Polygon" && Array.isArray(x.geometry.coordinates) && Number.isFinite(x?.properties?.class),
};

export default function Page() {
  const { t, num } = useApp();
  const [aois, setAois] = useState<any[]>([]);
  const [notes, setNotes] = useState<any[]>([]);
  const [msg, setMsg] = useState("");
  const refresh = () => { setAois(read("ep-aois")); setNotes(read("ep-annotations")); };
  useEffect(refresh, []);

  const store = (key: Key, value: any[]) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch { setMsg(t("Browser storage unavailable or full.", "Penyimpanan peramban tidak tersedia atau penuh.")); } };
  const backup = () => download("earthpulse_project.json", JSON.stringify({ format: "earthpulse-project/1", saved: new Date().toISOString(), aois: read("ep-aois"), annotations: read("ep-annotations") }, null, 1), "application/json");
  async function restore(file?: File) {
    if (!file) return;
    if (file.size > 5_000_000) return setMsg(t("File is larger than 5 MB.", "Berkas lebih besar dari 5 MB."));
    try {
      const p = JSON.parse(await file.text());
      if (p.format !== "earthpulse-project/1") throw new Error();
      // merge: an imported item replaces one with the same name (AOI) or identical content (polygon)
      const newAois = (Array.isArray(p.aois) ? p.aois : []).filter(valid["ep-aois"]);
      const newNotes = (Array.isArray(p.annotations) ? p.annotations : []).filter(valid["ep-annotations"]);
      store("ep-aois", [...read("ep-aois").filter((a) => !newAois.some((b: any) => b.name === a.name)), ...newAois]);
      const seen = new Set(read("ep-annotations").map((a) => JSON.stringify(a)));
      store("ep-annotations", [...read("ep-annotations"), ...newNotes.filter((a: any) => !seen.has(JSON.stringify(a)))]);
      refresh();
      setMsg(`${t("Imported", "Diimpor")}: ${newAois.length} AOI, ${newNotes.length} ${t("polygons", "poligon")}.`);
    } catch { setMsg(t("Not an EARTH PULSE project file.", "Bukan berkas proyek EARTH PULSE.")); }
  }
  const clear = (key: Key, label: string) => {
    if (!confirm(`${t("Delete all", "Hapus semua")} ${label}? ${t("This cannot be undone.", "Tidak bisa dibatalkan.")}`)) return;
    try { localStorage.removeItem(key); } catch {}
    refresh();
  };
  const byYear = notes.reduce<Record<string, number>>((a, f) => ({ ...a, [f.properties.year]: (a[f.properties.year] ?? 0) + 1 }), {});

  return (
    <>
      <Title sub={t("Your areas and reference polygons. They are kept only in this browser: there are no accounts and nothing is uploaded.", "Area dan poligon referensi Anda. Hanya disimpan di peramban ini: tidak ada akun dan tidak ada yang diunggah.")}>{t("My Projects", "Proyek Saya")}</Title>
      <div className="grid gap-4 md:grid-cols-2">
        <div className="panel text-sm">
          <h2 className="mb-2 font-bold">{t("Saved areas", "Area tersimpan")} ({num(aois.length)})</h2>
          {aois.map((a) => <div key={a.name} className="flex justify-between border-t border-white/10 py-1"><span>{a.name}</span><span className="mono text-white/50">{a.aoi?.type}</span></div>)}
          {!aois.length && <p className="text-white/60">{t("None yet.", "Belum ada.")}</p>}
          <div className="mt-3 flex gap-2"><Link className="btn" href="/analyze/">{t("Define an area", "Tentukan area")}</Link>{aois.length > 0 && <button className="btn" onClick={() => clear("ep-aois", "AOI")}>{t("Delete all", "Hapus semua")}</button>}</div>
        </div>
        <div className="panel text-sm">
          <h2 className="mb-2 font-bold">{t("Reference polygons", "Poligon referensi")} ({num(notes.length)})</h2>
          {Object.entries(byYear).map(([y, n]) => <div key={y} className="flex justify-between border-t border-white/10 py-1"><span className="mono">{y}</span><span>{num(n)} {t("polygons", "poligon")}</span></div>)}
          {!notes.length && <p className="text-white/60">{t("None yet.", "Belum ada.")}</p>}
          <div className="mt-3 flex gap-2"><Link className="btn" href="/annotate/">{t("Annotate", "Anotasi")}</Link>{notes.length > 0 && <button className="btn" onClick={() => clear("ep-annotations", t("polygons", "poligon"))}>{t("Delete all", "Hapus semua")}</button>}</div>
        </div>
        <div className="panel text-sm md:col-span-2">
          <h2 className="mb-2 font-bold">{t("Backup and move", "Cadangkan dan pindahkan")}</h2>
          <p className="mb-2 text-xs text-white/60">{t("Clearing browser data removes your work. Download a project file to keep it or open it on another device.", "Menghapus data peramban akan menghilangkan pekerjaan Anda. Unduh berkas proyek untuk menyimpannya atau membukanya di perangkat lain.")}</p>
          <div className="flex flex-wrap items-center gap-2"><button className="btn btn-on" disabled={!aois.length && !notes.length} onClick={backup}>{t("Download project", "Unduh proyek")}</button>
            <label className="text-xs">{t("Import", "Impor")} <input type="file" accept=".json" className="field" onChange={(e) => { restore(e.target.files?.[0]); e.target.value = ""; }} /></label></div>
          {msg && <p className="mt-2 text-xs text-amber">{msg}</p>}
        </div>
      </div>
    </>
  );
}
