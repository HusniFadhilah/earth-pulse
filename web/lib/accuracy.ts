/** Stratified accuracy assessment and area estimation (Olofsson et al., 2014).
 *  Mirrors engine/earthpulse/accuracy.py. counts[i][j]: mapped class i, reference class j. */
export function assess(counts: number[][], area: number[]) {
  const k = area.length;
  const rows = counts.map((r) => r.reduce((a, b) => a + b, 0));
  if (rows.some((n, i) => n < 2 && area[i] > 0)) return null;
  const total = area.reduce((a, b) => a + b, 0);
  const w = area.map((a) => a / total);
  const share = counts.map((r, i) => r.map((v) => (rows[i] > 1 ? v / rows[i] : 0)));
  const p = share.map((r, i) => r.map((v) => w[i] * v));
  const col = Array.from({ length: k }, (_, j) => p.reduce((a, r) => a + r[j], 0));
  const varH = share.map((r, i) => r.map((v) => (rows[i] > 1 ? (v * (1 - v)) / (rows[i] - 1) : 0)));
  const z = 1.96;
  const sum = (f: (i: number) => number) => Array.from({ length: k }, (_, i) => f(i)).reduce((a, b) => a + b, 0);
  return {
    overall: { value: sum((i) => p[i][i]), ci: z * Math.sqrt(sum((i) => w[i] ** 2 * varH[i][i])) },
    users: share.map((r, i) => ({ value: r[i], ci: z * Math.sqrt(varH[i][i]) })),
    producers: col.map((c, j) => {
      if (c <= 0 || rows[j] < 2) return { value: 0, ci: 0 };
      const value = p[j][j] / c;
      const nj = sum((i) => area[i] * share[i][j]);
      const t1 = area[j] ** 2 * (1 - value) ** 2 * varH[j][j];
      const t2 = value ** 2 * sum((i) => (i === j ? 0 : area[i] ** 2 * varH[i][j]));
      return { value, ci: z * Math.sqrt((t1 + t2) / nj ** 2) };
    }),
    area: col.map((c, j) => ({ value: c * total, ci: z * total * Math.sqrt(sum((i) => w[i] ** 2 * varH[i][j])), mapped: area[j] })),
  };
}
