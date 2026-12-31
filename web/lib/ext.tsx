"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useApp } from "@/lib/core";

/** Extension results exist only for the published pilot, not for ad-hoc jobs. */
export function useExt<T>(file: string) {
  const [data, setData] = useState<T | null>(null);
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    fetch(`/data/semarang/ext/${file}`)
      .then((r) => { if (!r.ok) throw new Error(); return r.json(); })
      .then(setData)
      .catch(() => setMissing(true));
  }, [file]);
  return { data, missing };
}

export const EXT = "/data/semarang/ext/";

export function ExtGate({ missing, data, children }: { missing: boolean; data: unknown; children: () => ReactNode }) {
  const { t, runId } = useApp();
  if (runId !== "semarang") return <div className="panel">{t("Available for the Semarang pilot only.", "Hanya tersedia untuk pilot Semarang.")}</div>;
  if (missing) return <div className="panel">{t("These results are not published.", "Hasil ini belum diterbitkan.")}</div>;
  if (!data) return <div className="panel">{t("Loading…", "Memuat…")}</div>;
  return <>{children()}</>;
}

export const download = (name: string, text: string, type: string) => {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = name; a.click();
  URL.revokeObjectURL(url);
};

export function Legend({ items }: { items: [string, string][] }) {
  return (
    <div className="mt-2 flex flex-wrap gap-3 text-xs">
      {items.map(([color, label]) => <span key={label} className="flex items-center gap-1.5"><i className="inline-block h-3 w-3 rounded-sm" style={{ background: color }} />{label}</span>)}
    </div>
  );
}

export function CsvButton({ name, rows }: { name: string; rows: Record<string, unknown>[] }) {
  const { t } = useApp();
  return (
    <button className="btn mt-3 !border-slate-400" onClick={() => download(name, [Object.keys(rows[0]).join(","), ...rows.map((r) => Object.values(r).join(","))].join("\n"), "text/csv")}>
      {t("Download CSV", "Unduh CSV")}
    </button>
  );
}
