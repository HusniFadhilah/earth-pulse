"use client";

import { useApp, type Summary } from "@/lib/core";

const INK = "#0f172a", MUTED = "#64748b", GRID = "#e2e8f0";
// ordered periods: one hue, light to dark
export const PERIOD_SHADES = ["#93c5fd", "#60a5fa", "#2a78d6", "#1e4f91"];

/** Horizontal bars per class, one bar per period. Small multiples avoid a shared misleading scale. */
export function AreaBars({ summary }: { summary: Summary }) {
  const { lang, num } = useApp();
  const classes = Object.entries(summary.classes).filter(([, c]) => c.modelled);
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {classes.map(([k, c]) => {
        const values = summary.periods.map((p) => p.areas_common_ha[k]);
        const max = Math.max(...values, 1);
        return (
          <div key={k}>
            <div className="mb-1 flex items-center gap-1.5 text-sm font-semibold">
              <i className="inline-block h-3 w-3 rounded-sm" style={{ background: c.color }} />{c[lang]}
            </div>
            <svg viewBox={`0 0 300 ${values.length * 18}`} className="w-full">
              {values.map((v, i) => (
                <g key={i} transform={`translate(0 ${i * 18})`}>
                  <title>{`${summary.periods[i].label}: ${num(v)} ha`}</title>
                  <text x={0} y={12} fontSize={11} fill={MUTED}>{summary.periods[i].label}</text>
                  <rect x={34} y={2} width={Math.max((v / max) * 200, 1)} height={13} rx={3} fill={PERIOD_SHADES[i % 4]} />
                  <text x={40 + (v / max) * 200} y={12} fontSize={11} fill={INK}>{num(v)}</text>
                </g>
              ))}
            </svg>
          </div>
        );
      })}
    </div>
  );
}

export function Sankey({ summary, matrix, changedOnly }: { summary: Summary; matrix: number[][]; changedOnly: boolean }) {
  const { lang, num } = useApp();
  const ids = summary.transitions.order;
  const flows: { i: number; j: number; v: number }[] = [];
  matrix.forEach((row, i) => row.forEach((v, j) => { if (v > 0 && !(changedOnly && i === j)) flows.push({ i, j, v }); }));
  const total = flows.reduce((s, f) => s + f.v, 0);
  if (!total) return <p className="text-sm">—</p>;
  const W = 760, H = 420, gap = 10;
  const sums = (key: "i" | "j") => ids.map((_, k) => flows.filter((f) => f[key] === k).reduce((s, f) => s + f.v, 0));
  const left = sums("i"), right = sums("j");
  const scale = (H - gap * (ids.length - 1)) / total;
  const starts = (a: number[]) => a.map((_, k) => a.slice(0, k).reduce((s, v) => s + (v ? v * scale + gap : 0), 0));
  const ly = starts(left), ry = starts(right), lo = [...ly], ro = [...ry];
  const info = (k: number) => summary.classes[String(ids[k])];
  return (
    <svg viewBox={`0 -10 ${W} ${H + 20}`} className="w-full">
      {[...flows].sort((a, b) => a.i - b.i || a.j - b.j).map((f) => {
        const h = f.v * scale, y0 = lo[f.i], y1 = ro[f.j];
        lo[f.i] += h; ro[f.j] += h;
        const d = `M170 ${y0} C 380 ${y0}, 380 ${y1}, 590 ${y1} L 590 ${y1 + h} C 380 ${y1 + h}, 380 ${y0 + h}, 170 ${y0 + h} Z`;
        return <path key={`${f.i}-${f.j}`} d={d} fill={info(f.i).color} opacity={0.45}>
          <title>{`${info(f.i)[lang]} → ${info(f.j)[lang]}: ${num(f.v)} ha`}</title></path>;
      })}
      {ids.map((_, k) => (
        <g key={k} fontSize={11} fill={INK}>
          {left[k] > 0 && <><rect x={158} y={ly[k]} width={12} height={Math.max(left[k] * scale, 1)} fill={info(k).color} />
            <text x={152} y={ly[k] + Math.max(left[k] * scale, 8) / 2 + 3} textAnchor="end">{info(k)[lang].split(" (")[0]} {num(left[k])}</text></>}
          {right[k] > 0 && <><rect x={590} y={ry[k]} width={12} height={Math.max(right[k] * scale, 1)} fill={info(k).color} />
            <text x={608} y={ry[k] + Math.max(right[k] * scale, 8) / 2 + 3}>{info(k)[lang].split(" (")[0]} {num(right[k])}</text></>}
        </g>
      ))}
    </svg>
  );
}

/** Scene-level AOI median NDVI, one dot per acquisition; larger dot = clearer scene. */
export function SceneSeries({ summary }: { summary: Summary }) {
  const { num, t } = useApp();
  const pts = summary.periods.flatMap((p, i) => p.series.filter((s) => s.ndvi_median !== null).map((s) => ({ ...s, i })));
  const ys = pts.map((p) => p.ndvi_median!), lo = Math.floor(Math.min(...ys) * 10) / 10, hi = Math.ceil(Math.max(...ys) * 10) / 10;
  const w = 760 / summary.periods.length;
  const y = (v: number) => 190 - ((v - lo) / (hi - lo || 1)) * 170;
  const doy = (d: string) => (Date.parse(d) - Date.parse(d.slice(0, 4) + "-06-01")) / 86400000 / 153;
  return (
    <svg viewBox="0 0 800 220" className="w-full">
      {[0, 0.25, 0.5, 0.75, 1].map((f) => { const v = lo + f * (hi - lo); return (
        <g key={f}><line x1={40} x2={800} y1={y(v)} y2={y(v)} stroke={GRID} />
          <text x={34} y={y(v) + 3} fontSize={10} fill={MUTED} textAnchor="end">{num(v, 2)}</text></g>); })}
      {summary.periods.map((p, i) => <text key={p.label} x={40 + i * w + w / 2} y={212} fontSize={11} fill={MUTED} textAnchor="middle">{p.label} {t("(Jun–Oct)", "(Jun–Okt)")}</text>)}
      {pts.map((p, n) => (
        <circle key={n} cx={40 + p.i * w + 12 + doy(p.date) * (w - 24)} cy={y(p.ndvi_median!)} r={2.5 + p.clear_fraction * 3}
          fill="#2a78d6" stroke="#f8fafc" strokeWidth={1.5}>
          <title>{`${p.date} · NDVI ${num(p.ndvi_median!, 3)} · ${num(p.clear_fraction * 100)}% ${t("clear", "jernih")}`}</title>
        </circle>
      ))}
    </svg>
  );
}

export function Histogram({ counts, edges, label }: { counts: number[]; edges: number[]; label: string }) {
  const { num } = useApp();
  const max = Math.max(...counts, 1);
  return (
    <figure>
      <svg viewBox="0 0 200 80" className="w-full">
        {counts.map((c, i) => (
          <rect key={i} x={i * 5} y={66 - (c / max) * 62} width={4} height={(c / max) * 62} fill="#2a78d6">
            <title>{`${num(edges[i], 2)} … ${num(edges[i + 1], 2)}: ${num(c)} px`}</title>
          </rect>
        ))}
        <line x1={100} x2={100} y1={0} y2={66} stroke={MUTED} strokeDasharray="2 2" />
        {[-1, 0, 1].map((v) => <text key={v} x={(v + 1) * 100} y={77} fontSize={8} fill={MUTED} textAnchor={v < 0 ? "start" : v > 0 ? "end" : "middle"}>{v}</text>)}
      </svg>
      <figcaption className="text-center text-xs text-slate-600">{label}</figcaption>
    </figure>
  );
}

export function Reliability({ points }: { points: { confidence: number; agreement: number; n: number }[] }) {
  const { t, num } = useApp();
  const P = (v: number) => 30 + v * 220;
  return (
    <svg viewBox="0 0 270 270" className="w-full max-w-sm">
      {[0, 0.5, 1].map((v) => <g key={v} fontSize={9} fill={MUTED}>
        <line x1={30} x2={250} y1={250 - v * 220} y2={250 - v * 220} stroke={GRID} />
        <text x={24} y={253 - v * 220} textAnchor="end">{num(v, 1)}</text><text x={P(v)} y={262} textAnchor="middle">{num(v, 1)}</text></g>)}
      <line x1={30} y1={250} x2={250} y2={30} stroke={MUTED} strokeDasharray="4 3" />
      <polyline fill="none" stroke="#2a78d6" strokeWidth={2} points={points.map((p) => `${P(p.confidence)},${250 - p.agreement * 220}`).join(" ")} />
      {points.map((p, i) => <circle key={i} cx={P(p.confidence)} cy={250 - p.agreement * 220} r={4} fill="#2a78d6" stroke="#f8fafc" strokeWidth={2}>
        <title>{`${t("confidence", "keyakinan")} ${num(p.confidence, 2)} → ${t("agreement", "kesesuaian")} ${num(p.agreement, 2)} (n=${num(p.n)})`}</title></circle>)}
      <text x={140} y={14} fontSize={10} fill={INK} textAnchor="middle">{t("agreement vs. calibrated confidence", "kesesuaian vs. keyakinan terkalibrasi")}</text>
    </svg>
  );
}
