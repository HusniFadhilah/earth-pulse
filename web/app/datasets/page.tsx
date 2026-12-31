"use client";

import { useState } from "react";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { ExtGate, useExt } from "@/lib/ext";

type File = { path: string; bytes: number; sha256: string };

function Catalogue({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const { data, missing } = useExt<{ files: File[] }>("../files.json");
  const { data: radar } = useExt<any>("radar/radar.json");
  const { data: landsat } = useExt<any>("landsat/landsat.json");
  const [folder, setFolder] = useState("rasters");
  const [q, setQ] = useState("");
  return (
    <ExtGate data={data} missing={missing}>{() => {
      const group = (f: File) => (f.path.includes("/") ? f.path.slice(0, f.path.lastIndexOf("/")) : "(root)");
      const folders = [...new Set(data!.files.map(group))].sort();
      const shown = data!.files.filter((f) => (q ? f.path.toLowerCase().includes(q.toLowerCase()) : group(f) === folder));
      const size = (b: number) => (b > 1e6 ? `${num(b / 1e6, 1)} MB` : `${num(Math.max(b / 1e3, 1))} kB`);
      const sources: [string, number | null, string][] = [
        ["Sentinel-2 L2A", s.periods.reduce((a, p) => a + p.scenes.length, 0), s.meta.periods.join(", ")],
        ["Sentinel-1 RTC", radar ? radar.periods.reduce((a: number, p: any) => a + p.scenes, 0) : null, radar ? radar.periods.map((p: any) => p.label).join(", ") : ""],
        ["Landsat C2 L2", landsat ? landsat.periods.reduce((a: number, p: any) => a + p.scenes, 0) : null, landsat ? landsat.periods.map((p: any) => p.label).join(", ") : ""],
      ];
      return (
        <div className="space-y-4">
          <div className="sheet">
            <h2 className="mb-2 font-bold">{t("Source scenes used", "Citra sumber yang dipakai")}</h2>
            <table className="data"><thead><tr><th>{t("Source", "Sumber")}</th><th>{t("Scenes", "Citra")}</th><th>{t("Periods", "Periode")}</th></tr></thead>
              <tbody>{sources.map(([name, count, periods]) => <tr key={name}><td>{name}</td><td className="mono">{count === null ? "…" : num(count)}</td><td className="mono !whitespace-normal">{periods}</td></tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{t("Reference labels: ESA WorldCover 2021 (CC BY 4.0). Licences are listed under Methods & Licenses.", "Label acuan: ESA WorldCover 2021 (CC BY 4.0). Lisensi tercantum di Metode & Lisensi.")}</p>
          </div>
          <div className="panel">
            <h2 className="mb-2 font-bold">{t("Published files", "Berkas yang diterbitkan")}: {num(data!.files.length)} · {size(data!.files.reduce((a, f) => a + f.bytes, 0))}</h2>
            <div className="mb-3 flex flex-wrap gap-2 text-sm">
              <select className="field !w-auto max-w-full" value={folder} onChange={(e) => { setFolder(e.target.value); setQ(""); }}>{folders.map((f) => <option key={f}>{f}</option>)}</select>
              <input className="field !w-48" placeholder={t("Search all files", "Cari semua berkas")} value={q} onChange={(e) => setQ(e.target.value)} />
            </div>
            <ul className="divide-y divide-white/10 text-xs">
              {shown.map((f) => (
                <li key={f.path} className="py-1.5">
                  <a className="mono break-all text-sat underline" href={`/data/semarang/${f.path}`} download>{f.path}</a>
                  <div className="mono break-all text-white/40">{size(f.bytes)} · SHA-256 {f.sha256}</div>
                </li>
              ))}
              {!shown.length && <li className="py-2 text-white/60">{t("No file matches.", "Tidak ada berkas yang cocok.")}</li>}
            </ul>
          </div>
        </div>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (
    <>
      <Title sub={t("Every published file with its size and checksum, so a download can be verified.", "Semua berkas yang diterbitkan beserta ukuran dan checksum, agar unduhan bisa diverifikasi.")}>Dataset</Title>
      <WithData>{(s) => <Catalogue s={s} />}</WithData>
    </>
  );
}
