"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Lang = "id" | "en";
export const API = process.env.NEXT_PUBLIC_API_URL ?? "";

export type ClassInfo = { key: string; en: string; id: string; color: string; modelled: boolean };
export type Scene = {
  id: string; datetime: string; platform: string; cloud_cover_tile: number; clear_fraction_aoi: number;
  processing_baseline: string; item_url: string | null;
};
export type Report = {
  overall_accuracy: number; balanced_accuracy: number; mean_iou: number; macro_f1: number; classes: number[];
  confusion_matrix: number[][];
  per_class: Record<string, { precision_users: number; recall_producers: number; f1_dice: number; iou: number; support: number }>;
};
export type PeriodOut = {
  label: string; start: string; end: string; n_candidates: number; scenes: Scene[]; observed_pct: number;
  areas_ha: Record<string, number>; areas_common_ha: Record<string, number>;
  area_interval_ha: Record<string, [number, number]>; mean_confidence: number; low_confidence_pct: number;
  indices: Record<string, { mean: number; median: number; p10: number; p90: number; histogram: number[]; bin_edges: number[] }>;
  series: { date: string; clear_fraction: number; ndvi_median: number | null }[];
  landscape: Record<string, { patches: number; patch_density_per_100ha: number; mean_patch_ha: number; largest_patch_index_pct: number; edge_density_m_per_ha: number }>;
  shannon_diversity: number;
};
export type Summary = {
  meta: { name: string; created: string; software: string; bounds: [number, number, number, number]; crs: string;
    resolution_m: number; aoi_area_ha: number; periods: string[]; training_period: string;
    confident_threshold: number; min_mapping_unit_ha: number };
  classes: Record<string, ClassInfo>;
  periods: PeriodOut[];
  common: { ha: number; pct_of_aoi: number };
  transitions: { t1: string; t2: string; order: number[]; matrix_ha: number[][]; confident_matrix_ha: number[][] };
  change: { persistence_applied?: boolean; all_changed_ha: number; candidate_changed_ha: number; persistent_builtup_gain_ha: number;
    persistent_tree_loss_ha: number; builtup_gain_patches: number;
    threshold_sensitivity: { threshold: number; changed_ha: number; to_built_ha: number }[] };
  districts: { name: string; area_ha: number; comparable_pct: number; builtup_gain_ha: number; tree_loss_ha: number;
    areas_ha: Record<string, Record<string, number>> }[];
  validation: {
    reference: string; design: string; comparison: Record<string, Report>;
    calibration: { temperature: number; applied?: boolean; ece_before: number; ece_after: number;
      reliability: { confidence: number; agreement: number; n: number }[] };
    geographic_transfer: Record<string, Report>; training_samples: Record<string, number>;
    feature_importance: [string, number][];
  };
  layers: { periods: Record<string, Record<string, string>>; change: Record<string, string>;
    corners: [number, number][]; mercator_bounds: [number, number, number, number]; size: [number, number] };
};

type Ctx = {
  lang: Lang; setLang: (l: Lang) => void; t: (en: string, id: string) => string;
  num: (v: number, digits?: number) => string;
  summary: Summary | null; base: string; runId: string; error: string | null;
};
const C = createContext<Ctx | null>(null);
export const useApp = () => useContext(C)!;

export function AppProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("id");
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [runId, setRunId] = useState("semarang");

  useEffect(() => {
    try {
      const saved = localStorage.getItem("ep-lang");
      if (saved === "en" || saved === "id") setLangState(saved);
    } catch {}
    const q = new URLSearchParams(location.search).get("run");
    let stored: string | null = null;
    try { stored = sessionStorage.getItem("ep-run"); } catch {}
    const id = q ?? stored ?? "semarang";
    if (/^(semarang|job-[a-f0-9]{10})$/.test(id)) {
      setRunId(id);
      try { sessionStorage.setItem("ep-run", id); } catch {}
    }
  }, []);

  const base = runId === "semarang" ? "/data/semarang/" : `${API}/api/runs/${runId}/`;
  useEffect(() => {
    setSummary(null); setError(null);
    fetch(base + "summary.json")
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then(setSummary)
      .catch((e) => setError(String(e.message ?? e)));
  }, [base]);

  const setLang = (l: Lang) => {
    setLangState(l);
    document.documentElement.lang = l;
    try { localStorage.setItem("ep-lang", l); } catch {}
  };
  const t = (en: string, id: string) => (lang === "id" ? id : en);
  const num = (v: number, digits = 0) =>
    v.toLocaleString(lang === "id" ? "id-ID" : "en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });

  return <C.Provider value={{ lang, setLang, t, num, summary, base, runId, error }}>{children}</C.Provider>;
}
