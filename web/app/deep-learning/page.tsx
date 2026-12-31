"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Legend, Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { EXT, ExtGate, useExt } from "@/lib/ext";

function Deep({ s }: { s: Summary }) {
  const { t, lang, num, base } = useApp();
  const { data: d, missing } = useExt<any>("deep/deep.json");
  const { data: tf } = useExt<any>("deep/segformer.json");
  const [year, setYear] = useState("2026");
  return (
    <ExtGate data={d} missing={missing}>{() => {
      const u = d.validation.unet, r = d.validation.random_forest;
      const p = d.periods.find((x: any) => x.label === year);
      const v = tf?.validation.transformer;
      const pt = tf?.periods.find((x: any) => x.label === year);
      const metrics: [string, string][] = [["overall_accuracy", t("Overall agreement", "Kecocokan total")], ["balanced_accuracy", t("Balanced accuracy", "Akurasi seimbang")], ["mean_iou", "Mean IoU"], ["macro_f1", "Macro F1"]];
      return (
        <>
          <div className="sheet">
            <h2 className="mb-2 font-bold">{t("Same folds, same test pixels · RF = random forest", "Lipatan sama, piksel uji sama · RF = random forest")}</h2>
            <table className="data [&_td]:!px-1 [&_th]:!px-1 [&_td:first-child]:!whitespace-normal"><thead><tr><th>{t("Metric", "Metrik")}</th><th title="Random forest">RF</th><th>U-Net</th>{v && <th title="Transformer">Transf.</th>}</tr></thead>
              <tbody>{metrics.map(([k, label]) => <tr key={k}><td>{label}</td><td className="mono">{num(r[k], 3)}</td><td className="mono">{num(u[k], 3)}</td>{v && <td className="mono">{num(v[k], 3)}</td>}</tr>)}
                {Object.keys(u.per_class).map((c) => <tr key={c}><td>IoU · {s.classes[c][lang]}</td><td className="mono">{num(r.per_class[c].iou, 3)}</td><td className="mono">{num(u.per_class[c].iou, 3)}</td>{v && <td className="mono">{num(v.per_class[c].iou, 3)}</td>}</tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{d.validation.reference}. {d.validation.design}. {t("The scores measure agreement with another map, so no model is shown to be more correct on the ground.", "Skor mengukur kecocokan dengan peta lain, jadi tidak membuktikan model mana yang lebih benar di lapangan.")}</p>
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
            <table className="data [&_td]:!px-1 [&_th]:!px-1 [&_td:first-child]:!whitespace-normal"><thead><tr><th>{t("Class", "Kelas")}</th><th title="Random forest">RF</th><th>U-Net</th>{pt && <th title="Transformer">Transf.</th>}</tr></thead>
              <tbody>{Object.entries(s.classes).filter(([, c]) => c.modelled).map(([k, c]) => <tr key={k}><td>{c[lang]}</td><td className="mono">{num(p.rf_ha[k])}</td><td className="mono">{num(p.unet_ha[k])}</td>{pt && <td className="mono">{num(pt.transformer_ha[k])}</td>}</tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{t("Pixels where U-Net agrees with random forest", "Piksel tempat U-Net sepakat dengan random forest")}: {num(p.agreement_with_rf * 100, 1)}%.{pt && <> {t("Transformer with random forest", "Transformer dengan random forest")}: {num(pt.agreement_with_rf * 100, 1)}%.</>}</p>
          </div>
          <div className="panel mt-4 text-sm">
            <b>{t("Model card", "Kartu model")}</b>: U-Net, {d.model.levels} {t("levels", "tingkat")}, {num(d.model.parameters)} {t("parameters", "parameter")}, {d.model.channels.length} {t("input channels", "kanal masukan")}, patch {d.model.patch_px}px, {d.model.steps_per_fit} {t("steps", "langkah")}, {d.model.framework}, CPU. <a className="text-sat underline" href={`${EXT}deep/unet_semarang.pt`}>{t("Download weights", "Unduh bobot")}</a>
            {tf && <div className="mt-2"><b>Transformer</b>: {t("compact SegFormer-style network, trained from scratch (no pretrained weights)", "jaringan ringkas bergaya SegFormer, dilatih dari nol (tanpa bobot pralatih)")}, {num(tf.model.parameters)} {t("parameters", "parameter")}, {tf.model.steps_per_fit} {t("steps", "langkah")}, CPU. <a className="text-sat underline" href={`${EXT}deep/segformer_semarang.pt`}>{t("Download weights", "Unduh bobot")}</a></div>}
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
      <Title sub={t("A small U-Net and a small transformer that read spatial context, compared with the per-pixel random forest.", "U-Net dan transformer kecil yang membaca konteks ruang, dibandingkan dengan random forest per piksel.")}>Deep Learning</Title>
      <WithData>{(s) => <Deep s={s} />}</WithData>
    </>
  );
}
