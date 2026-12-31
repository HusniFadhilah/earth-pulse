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
