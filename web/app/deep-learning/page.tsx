"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Legend, Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { EXT, ExtGate, useExt } from "@/lib/ext";

function Deep({ s }: { s: Summary }) {
  const { t, lang, num, base } = useApp();
  const { data: d, missing } = useExt<any>("deep/deep.json");
  const [year, setYear] = useState("2026");
  return (
    <ExtGate data={d} missing={missing}>{() => {
      const u = d.validation.unet, r = d.validation.random_forest;
      const p = d.periods.find((x: any) => x.label === year);
      const metrics: [string, string][] = [["overall_accuracy", t("Overall agreement", "Kecocokan total")], ["balanced_accuracy", t("Balanced accuracy", "Akurasi seimbang")], ["mean_iou", "Mean IoU"], ["macro_f1", "Macro F1"]];
      return (
        <>
          <div className="sheet">
            <h2 className="mb-2 font-bold">{t("Same folds, same test pixels", "Lipatan sama, piksel uji sama")}</h2>
            <table className="data"><thead><tr><th>{t("Metric", "Metrik")}</th><th>Random forest</th><th>U-Net</th></tr></thead>
              <tbody>{metrics.map(([k, label]) => <tr key={k}><td>{label}</td><td className="mono">{num(r[k], 3)}</td><td className="mono">{num(u[k], 3)}</td></tr>)}
                {Object.keys(u.per_class).map((c) => <tr key={c}><td>IoU · {s.classes[c][lang]}</td><td className="mono">{num(r.per_class[c].iou, 3)}</td><td className="mono">{num(u.per_class[c].iou, 3)}</td></tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{d.validation.reference}. {d.validation.design}. {t("The scores measure agreement with another map, so neither model is shown to be more correct on the ground.", "Skor mengukur kecocokan dengan peta lain, jadi tidak membuktikan model mana yang lebih benar di lapangan.")}</p>
          </div>
          <div className="mt-4 mb-2 flex flex-wrap items-center gap-2 text-sm">
            {d.periods.map((x: any) => <button key={x.label} className={`btn ${year === x.label ? "btn-on" : ""}`} onClick={() => setYear(x.label)}>{x.label}</button>)}
            <span className="text-white/60">{t("Swipe: left random forest, right U-Net", "Geser: kiri random forest, kanan U-Net")}</span>
          </div>
          <MapView bounds={s.meta.bounds}
            image={{ url: `${base}web/${s.layers.periods[year].landcover}`, corners: s.layers.corners }}
            compare={{ url: `${EXT}deep/web/${d.layers[year].landcover}`, corners: d.corners }} />
          <div className="mt-2"><Legend summary={s} /></div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Area by model", "Luas menurut model")} {year} (ha)</h2>
            <table className="data"><thead><tr><th>{t("Class", "Kelas")}</th><th>Random forest</th><th>U-Net</th></tr></thead>
              <tbody>{Object.entries(s.classes).filter(([, c]) => c.modelled).map(([k, c]) => <tr key={k}><td>{c[lang]}</td><td className="mono">{num(p.rf_ha[k])}</td><td className="mono">{num(p.unet_ha[k])}</td></tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{t("Pixels where the two models agree", "Piksel tempat kedua model sepakat")}: {num(p.agreement_with_rf * 100, 1)}%.</p>
          </div>
          <div className="panel mt-4 text-sm">
            <b>{t("Model card", "Kartu model")}</b>: U-Net, {d.model.levels} {t("levels", "tingkat")}, {num(d.model.parameters)} {t("parameters", "parameter")}, {d.model.channels.length} {t("input channels", "kanal masukan")}, patch {d.model.patch_px}px, {d.model.steps_per_fit} {t("steps", "langkah")}, {d.model.framework}, CPU. <a className="text-sat underline" href={`${EXT}deep/unet_semarang.pt`}>{t("Download weights", "Unduh bobot")}</a>
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (
    <>
      <Title sub={t("A small U-Net that reads spatial context, compared with the per-pixel random forest.", "U-Net kecil yang membaca konteks ruang, dibandingkan dengan random forest per piksel.")}>Deep Learning</Title>
      <WithData>{(s) => <Deep s={s} />}</WithData>
    </>
  );
}
