"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useApp, type Summary } from "@/lib/core";

const NAV: [string, string, string][] = [
  ["/", "Overview", "Ringkasan"],
  ["/explorer/", "Earth Explorer", "Penjelajah"],
  ["/through-time/", "Through Time", "Lintas Waktu"],
  ["/change/", "Change Pulse", "Perubahan"],
  ["/spectral/", "Spectral Lab", "Lab Spektral"],
  ["/sensors/", "Radar & Landsat", "Radar & Landsat"],
  ["/urban/", "Urban Growth", "Perkotaan"],
  ["/heat/", "Heat", "Panas"],
  ["/water/", "Water", "Air"],
  ["/flood/", "Flood", "Banjir"],
  ["/green/", "Green Space", "Ruang Hijau"],
  ["/agriculture/", "Agriculture", "Pertanian"],
  ["/coast/", "Coast", "Pesisir"],
  ["/deep-learning/", "Earth Segment", "Segmentasi"],
  ["/research/", "Research Lab", "Lab Riset"],
  ["/annotate/", "Annotate & Accuracy", "Anotasi & Akurasi"],
  ["/futures/", "Earth Futures", "Simulasi Masa Depan"],
  ["/watch/", "Pulse Watch", "Pemantauan"],
  ["/uncertainty/", "Uncertainty Atlas", "Ketidakpastian"],
  ["/earth-3d/", "3D Earth", "Bumi 3D"],
  ["/catalog/", "Satellite Catalog", "Katalog Satelit"],
  ["/analyze/", "Area & Analysis", "Area & Analisis"],
  ["/downloads/", "Reports & Data", "Laporan & Data"],
  ["/datasets/", "Datasets", "Dataset"],
  ["/projects/", "My Projects", "Proyek Saya"],
  ["/methodology/", "Methods & Licenses", "Metode & Lisensi"],
];

export function Shell({ children }: { children: ReactNode }) {
  const { t, lang, setLang, runId, summary } = useApp();
  const path = usePathname();
  return (
    <div className="min-h-screen">
      <header className="border-b border-white/10 px-4 pt-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link href="/" className="font-head text-lg font-bold tracking-wide">
            EARTH <span className="text-sat">PULSE</span>
            <span className="ml-3 hidden text-xs font-normal text-white/50 sm:inline">A Living Planet. Measured Through Time.</span>
          </Link>
          <div className="flex items-center gap-2">
            {runId !== "semarang" && (
              <button className="btn" onClick={() => { try { sessionStorage.removeItem("ep-run"); } catch {} location.href = "/"; }}>
                {t("Back to Semarang pilot", "Kembali ke pilot Semarang")}
              </button>
            )}
            <span className="mono text-xs text-white/60">{summary?.meta.name}</span>
            {(["id", "en"] as const).map((l) => (
              <button key={l} className={`btn ${lang === l ? "btn-on" : ""}`} onClick={() => setLang(l)}>{l.toUpperCase()}</button>
            ))}
          </div>
        </div>
        <nav className="scroll mt-2 flex gap-1 whitespace-nowrap pb-2 text-sm">
          {NAV.map(([href, en, id]) => (
            <Link key={href} href={href} className={`rounded-md px-3 py-1.5 ${path === href ? "bg-sat font-semibold text-deep" : "text-white/70 hover:bg-white/10"}`}>
              {t(en, id)}
            </Link>
          ))}
        </nav>
      </header>
      <div className="border-b border-amber/30 bg-amber/10 px-4 py-1.5 text-xs text-amber">
        {t("Preliminary mapped estimates: no independent ground reference. Not a validated measure of actual land-cover area.",
           "Estimasi peta awal: belum ada referensi lapangan independen. Bukan ukuran tervalidasi luas tutupan lahan sebenarnya.")}
      </div>
      <main className="mx-auto max-w-[1500px] p-4">{children}</main>
    </div>
  );
}

export function WithData({ children }: { children: (s: Summary) => ReactNode }) {
  const { summary, error, t } = useApp();
  if (error) return <div className="panel">{t("Could not load results", "Hasil tidak bisa dimuat")}: {error}</div>;
  if (!summary) return <div className="panel">{t("Loading results…", "Memuat hasil…")}</div>;
  return <>{children(summary)}</>;
}

export function Title({ children, sub }: { children: ReactNode; sub?: ReactNode }) {
  return (
    <div className="mb-4">
      <h1 className="text-2xl font-bold">{children}</h1>
      {sub && <p className="mt-1 max-w-3xl text-sm text-white/60">{sub}</p>}
    </div>
  );
}

export function Legend({ summary }: { summary: Summary }) {
  const { lang } = useApp();
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
      {Object.entries(summary.classes).filter(([, c]) => c.modelled).map(([k, c]) => (
        <span key={k} className="flex items-center gap-1.5">
          <i className="inline-block h-3 w-3 rounded-sm" style={{ background: c.color }} />{c[lang]}
        </span>
      ))}
    </div>
  );
}
