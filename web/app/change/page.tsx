"use client";

import { useState } from "react";
import { AreaBars, Sankey } from "@/components/charts";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";

function Change({ s }: { s: Summary }) {
  const { t, lang, num } = useApp();
  const [confident, setConfident] = useState(false);
  const [changedOnly, setChangedOnly] = useState(true);
  const [mode, setMode] = useState<"ha" | "pct">("ha");
  const T = s.transitions;
  const matrix = confident ? T.confident_matrix_ha : T.matrix_ha;
  const ids = T.order.map((c, i) => ({ c, i })).filter(({ c }) => s.classes[String(c)].modelled);
  const name = (c: number) => s.classes[String(c)][lang];
  const c = s.change;
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-4">
        {[[t("Raw map difference", "Selisih peta mentah"), c.all_changed_ha], [t("Candidate (confident)", "Kandidat (yakin)"), c.candidate_changed_ha],
          [c.persistence_applied === false ? t("Built-up gain (no persistence test)", "Terbangun baru (tanpa uji persistensi)") : t("Persistent built-up gain", "Terbangun baru persisten"), c.persistent_builtup_gain_ha], [c.persistence_applied === false ? t("Tree-cover loss (no persistence test)", "Hilang pohon (tanpa uji persistensi)") : t("Persistent tree-cover loss", "Kehilangan pohon persisten"), c.persistent_tree_loss_ha]].map(([l, v]) => (
          <div key={l as string} className="panel"><div className="text-xs text-white/60">{l}</div><div className="mono text-2xl">{num(v as number)} ha</div></div>
        ))}
      </div>
      <p className="mt-3 rounded-lg border border-amber/40 bg-amber/10 p-3 text-sm">{t("Read class swings with care: median dry-season NDVI differs between years", "Hati-hati membaca naik-turun kelas: median NDVI kemarau berbeda antartahun")} ({s.periods.map((p) => `${p.label}: ${num(p.indices.ndvi.median, 2)}`).join(" · ")}). {t("Part of the movement between trees, cropland and other vegetation is likely greenness and model confusion, not land conversion.", "Sebagian pergeseran antara pepohonan, pertanian, dan vegetasi lain kemungkinan akibat tingkat kehijauan dan kekeliruan model, bukan alih fungsi lahan.")}</p>
      <div className="sheet mt-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-bold">{t("Transition matrix", "Matriks transisi")} {T.t1} → {T.t2}</h2>
          <div className="flex flex-wrap gap-3 text-sm">
            <label><input type="checkbox" checked={confident} onChange={(e) => setConfident(e.target.checked)} /> {t("confident changes only", "hanya perubahan yakin")}</label>
            <label><input type="radio" checked={mode === "ha"} onChange={() => setMode("ha")} /> ha</label>
            <label><input type="radio" checked={mode === "pct"} onChange={() => setMode("pct")} /> % {t("of initial class", "dari kelas awal")}</label>
          </div>
        </div>
        <div className="scroll"><table className="data">
          <thead><tr><th>{t("From ↓ / to →", "Dari ↓ / ke →")}</th>{ids.map(({ c }) => <th key={c}>{name(c)}</th>)}</tr></thead>
          <tbody>{ids.map(({ c: from, i }) => {
            const total = T.matrix_ha[i].reduce((a, b) => a + b, 0);
            return <tr key={from}><th>{name(from)}</th>{ids.map(({ c: to, i: j }) => {
              const v = matrix[i][j], share = total ? (v / total) * 100 : 0;
              const hide = confident && i === j;
              return <td key={to} className="mono" style={{ background: hide ? undefined : `rgba(42,120,214,${Math.min(share / 100, 1) * 0.35})`, fontWeight: i === j ? 600 : 400 }}>
                {hide ? "—" : mode === "ha" ? num(v) : num(share, 1) + "%"}</td>;
            })}</tr>;
          })}</tbody>
        </table></div>
        {confident && <p className="mt-2 text-xs text-slate-500">{t(`Both dates ≥ ${s.meta.confident_threshold} confidence, patches ≥ ${s.meta.min_mapping_unit_ha} ha.`, `Keyakinan kedua tanggal ≥ ${s.meta.confident_threshold}, petak ≥ ${s.meta.min_mapping_unit_ha} ha.`)}</p>}
      </div>
      <div className="sheet mt-4">
        <div className="mb-2 flex flex-wrap justify-between gap-2"><h2 className="font-bold">{t("Flows", "Aliran")} {T.t1} → {T.t2} (ha)</h2>
          <label className="text-sm"><input type="checkbox" checked={changedOnly} onChange={(e) => setChangedOnly(e.target.checked)} /> {t("changes only", "hanya perubahan")}</label></div>
        <Sankey summary={s} matrix={matrix} changedOnly={changedOnly || confident} />
      </div>
      <div className="sheet mt-4"><h2 className="mb-3 font-bold">{t("Class area through time (ha)", "Luas kelas dari waktu ke waktu (ha)")}</h2><AreaBars summary={s} /></div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <div className="sheet">
          <h2 className="mb-2 font-bold">{t("How much does change depend on confidence?", "Seberapa peka hasil terhadap ambang keyakinan?")}</h2>
          <table className="data"><thead><tr><th>{t("Threshold", "Ambang")}</th><th>{t("Changed (ha)", "Berubah (ha)")}</th><th>{t("To built-up (ha)", "Jadi terbangun (ha)")}</th></tr></thead>
            <tbody>{c.threshold_sensitivity.map((r) => <tr key={r.threshold}><td>{num(r.threshold, 1)}</td><td className="mono">{num(r.changed_ha)}</td><td className="mono">{num(r.to_built_ha)}</td></tr>)}</tbody></table>
        </div>
        <div className="sheet">
          <h2 className="mb-2 font-bold">{t("Fragmentation (8-neighbour, 10 m)", "Fragmentasi (8 tetangga, 10 m)")}</h2>
          <div className="scroll"><table className="data"><thead><tr><th>{t("Class · period", "Kelas · periode")}</th><th>{t("Patches", "Petak")}</th><th>{t("Mean ha", "Rerata ha")}</th><th>LPI %</th><th>{t("Edge m/ha", "Tepi m/ha")}</th></tr></thead>
            <tbody>{["built", "trees", "cropland"].flatMap((k) => [s.periods[0], s.periods[s.periods.length - 1]].map((p) => {
              const m = p.landscape[k]; const info = Object.values(s.classes).find((x) => x.key === k)!;
              return <tr key={k + p.label}><td>{info[lang]} · {p.label}</td><td className="mono">{num(m.patches)}</td><td className="mono">{num(m.mean_patch_ha, 2)}</td><td className="mono">{num(m.largest_patch_index_pct, 1)}</td><td className="mono">{num(m.edge_density_m_per_ha, 1)}</td></tr>;
            }))}</tbody></table></div>
          <p className="mt-2 text-xs text-slate-500">{t("Sensitive to resolution and boundary; do not compare across scales.", "Peka terhadap resolusi dan batas wilayah; jangan dibandingkan lintas skala.")}</p>
        </div>
      </div>
      {s.districts.length > 0 && <div className="sheet mt-4"><h2 className="mb-2 font-bold">{t("By district (kecamatan)", "Per kecamatan")}</h2>
        <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th>{s.meta.periods.map((p) => <th key={p}>{t("Built", "Terbangun")} {p}</th>)}<th>{t("Persistent gain", "Tambah persisten")}</th><th>{t("Tree loss", "Hilang pohon")}</th></tr></thead>
          <tbody>{s.districts.map((d) => <tr key={d.name}><td>{d.name}</td>{s.meta.periods.map((p) => <td key={p} className="mono">{num(d.areas_ha[p]["5"])}</td>)}<td className="mono">{num(d.builtup_gain_ha, 1)}</td><td className="mono">{num(d.tree_loss_ha, 1)}</td></tr>)}</tbody></table></div>
      </div>}
    </>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Post-classification change on pixels observed in every period. Clouds never count as change. Unvalidated changes are candidates, not confirmed transformations.",
    "Perubahan pasca-klasifikasi pada piksel yang teramati di semua periode. Awan tidak pernah dihitung sebagai perubahan. Perubahan yang belum divalidasi adalah kandidat, bukan perubahan yang pasti.")}>Change Pulse</Title>
    <WithData>{(s) => <Change s={s} />}</WithData></>);
}
