"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Reliability } from "@/components/charts";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";

function Atlas({ s }: { s: Summary }) {
  const { t, lang, num, base } = useApp();
  const [year, setYear] = useState(s.meta.periods.length - 1);
  const [layer, setLayer] = useState<"confidence" | "entropy">("confidence");
  const v = s.validation, rf = v.comparison.random_forest, label = s.meta.periods[year];
  const name = (c: number | string) => s.classes[String(c)][lang];
  const p3 = (x: number) => num(x, 3);
  return (
    <>
      <div className="panel flex flex-wrap items-center gap-2">
        {s.meta.periods.map((p, i) => <button key={p} className={`btn ${i === year ? "btn-on" : ""}`} onClick={() => setYear(i)}>{p}</button>)}
        <button className={`btn ${layer === "confidence" ? "btn-on" : ""}`} onClick={() => setLayer("confidence")}>{t("Confidence", "Keyakinan")}</button>
        <button className={`btn ${layer === "entropy" ? "btn-on" : ""}`} onClick={() => setLayer("entropy")}>{t("Entropy", "Entropi")}</button>
        <span className="text-xs text-white/60">{layer === "confidence" ? t("purple 0.3 → yellow 1.0", "ungu 0,3 → kuning 1,0") : t("white 0 → purple 1", "putih 0 → ungu 1")} · {t("low confidence", "keyakinan rendah")} {label}: {num(s.periods[year].low_confidence_pct, 1)}%</span>
      </div>
      <div className="mt-3"><MapView height="52vh" bounds={s.meta.bounds} image={{ url: base + "web/" + s.layers.periods[label][layer], corners: s.layers.corners }} /></div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <div className="sheet">
          <h2 className="mb-1 font-bold">{t("Calibration (held-out blocks)", "Kalibrasi (blok yang ditahan)")}</h2>
          <p className="mb-2 text-xs text-slate-500">{v.calibration.applied === false ? <>ECE {num(v.calibration.ece_before, 3)} · {t("temperature scaling made it worse, so it was not applied", "temperature scaling memperburuk, jadi tidak diterapkan")} · </> : <>ECE {num(v.calibration.ece_before, 3)} → {num(v.calibration.ece_after, 3)} · T = {num(v.calibration.temperature, 2)} · </>}{t("against pseudo-labels, not ground truth", "terhadap label semu, bukan data lapangan")}</p>
          <Reliability points={v.calibration.reliability} />
        </div>
        <div className="sheet">
          <h2 className="mb-1 font-bold">{t("Model ensemble range (ha)", "Rentang ensemble model (ha)")}</h2>
          <p className="mb-2 text-xs text-slate-500">{t("p5–p95 across block-bootstrap forests. Model variability only, not a confidence interval of true area.", "p5–p95 antar-forest bootstrap blok. Hanya variasi model, bukan selang kepercayaan luas sebenarnya.")}</p>
          <div className="scroll"><table className="data"><thead><tr><th>{t("Class", "Kelas")}</th>{s.meta.periods.map((p) => <th key={p}>{p}</th>)}</tr></thead>
            <tbody>{rf.classes.map((c) => <tr key={c}><td>{name(c)}</td>{s.periods.map((p) => <td key={p.label} className="mono">{num(p.area_interval_ha[c][0])}–{num(p.area_interval_ha[c][1])}</td>)}</tr>)}</tbody></table></div>
        </div>
      </div>
      <div className="sheet mt-4">
        <h2 className="font-bold">{t("Spatial cross-validation", "Validasi silang spasial")}</h2>
        <p className="mb-2 text-xs text-slate-500">{v.design}. {t("Scores are agreement with ESA WorldCover 2021, not accuracy.", "Skor adalah kesesuaian dengan ESA WorldCover 2021, bukan akurasi.")}</p>
        <div className="scroll"><table className="data"><thead><tr><th>Model</th><th>OA</th><th>{t("Balanced", "Seimbang")}</th><th>mIoU</th><th>Macro F1</th></tr></thead>
          <tbody>{Object.entries(v.comparison).map(([k, r]) => <tr key={k}><td>{k}</td><td className="mono">{p3(r.overall_accuracy)}</td><td className="mono">{p3(r.balanced_accuracy)}</td><td className="mono">{p3(r.mean_iou)}</td><td className="mono">{p3(r.macro_f1)}</td></tr>)}
            {Object.entries(v.geographic_transfer).map(([k, r]) => <tr key={k}><td>{k === "train_north_test_south" ? t("RF: train north → test south", "RF: latih utara → uji selatan") : t("RF: train south → test north", "RF: latih selatan → uji utara")}</td><td className="mono">{p3(r.overall_accuracy)}</td><td className="mono">{p3(r.balanced_accuracy)}</td><td className="mono">{p3(r.mean_iou)}</td><td className="mono">{p3(r.macro_f1)}</td></tr>)}</tbody></table></div>
        <h3 className="mt-4 font-bold">{t("Per class (random forest)", "Per kelas (random forest)")}</h3>
        <div className="scroll"><table className="data"><thead><tr><th>{t("Class", "Kelas")}</th><th>{t("User's", "Pengguna")}</th><th>{t("Producer's", "Produsen")}</th><th>F1 / Dice</th><th>IoU</th><th>n</th></tr></thead>
          <tbody>{rf.classes.map((c) => { const x = rf.per_class[c]; return <tr key={c}><td>{name(c)}</td><td className="mono">{p3(x.precision_users)}</td><td className="mono">{p3(x.recall_producers)}</td><td className="mono">{p3(x.f1_dice)}</td><td className="mono">{p3(x.iou)}</td><td className="mono">{num(x.support)}</td></tr>; })}</tbody></table></div>
        <h3 className="mt-4 font-bold">{t("Confusion matrix (rows = reference)", "Matriks kebingungan (baris = acuan)")}</h3>
        <div className="scroll"><table className="data"><thead><tr><th></th>{rf.classes.map((c) => <th key={c}>{name(c)}</th>)}</tr></thead>
          <tbody>{rf.confusion_matrix.map((row, i) => { const sum = row.reduce((a, b) => a + b, 0); return <tr key={i}><th>{name(rf.classes[i])}</th>{row.map((n, j) => <td key={j} className="mono" style={{ background: `rgba(42,120,214,${sum ? (n / sum) * 0.45 : 0})` }}>{num(n)}</td>)}</tr>; })}</tbody></table></div>
      </div>
    </>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title>Uncertainty Atlas · {t("uncertainty", "ketidakpastian")}</Title><WithData>{(s) => <Atlas s={s} />}</WithData></>);
}
