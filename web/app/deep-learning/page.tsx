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
  const { data: dl } = useExt<any>("deep/deeplab.json");
  const { data: pr } = useExt<any>("deep/prithvi.json");
  const { data: sc } = useExt<any>("deep/prithvi_scratch.json");
  const [shown, setShown] = useState("unet");
  const [year, setYear] = useState("2026");
  return (
    <ExtGate data={d} missing={missing}>{() => {
      const u = d.validation.unet, r = d.validation.random_forest;
      const p = d.periods.find((x: any) => x.label === year);
      const v = tf?.validation.transformer;
      const pt = tf?.periods.find((x: any) => x.label === year);
      const dv = dl?.validation.deeplab;
      const dt = dl?.periods.find((x: any) => x.label === year);
      const maps: [string, string, any][] = [["unet", "U-Net", d], ...(tf?.layers ? [["tf", "Transformer", tf] as [string, string, any]] : []), ...(dl ? [["dl", "DeepLab", dl] as [string, string, any]] : []), ...(pr ? [["pr", "Prithvi", pr] as [string, string, any]] : [])];
      const [, mapName, mapData] = maps.find((m) => m[0] === shown) ?? maps[0];
      const metrics: [string, string][] = [["overall_accuracy", t("Overall agreement", "Kecocokan total")], ["balanced_accuracy", t("Balanced accuracy", "Akurasi seimbang")], ["mean_iou", "Mean IoU"], ["macro_f1", "Macro F1"]];
      return (
        <>
          <div className="sheet">
            <h2 className="mb-2 font-bold">{t("Same folds, same test pixels · RF = random forest", "Lipatan sama, piksel uji sama · RF = random forest")}</h2>
            <table className="data [&_td]:!px-1 [&_th]:!px-1 [&_td:first-child]:!whitespace-normal"><thead><tr><th>{t("Metric", "Metrik")}</th><th title="Random forest">RF</th><th>U-Net</th>{v && <th title="Transformer">Transf.</th>}{dv && <th title="DeepLab">DeepL.</th>}</tr></thead>
              <tbody>{metrics.map(([k, label]) => <tr key={k}><td>{label}</td><td className="mono">{num(r[k], 3)}</td><td className="mono">{num(u[k], 3)}</td>{v && <td className="mono">{num(v[k], 3)}</td>}{dv && <td className="mono">{num(dv[k], 3)}</td>}</tr>)}
                {Object.keys(u.per_class).map((c) => <tr key={c}><td>IoU · {s.classes[c][lang]}</td><td className="mono">{num(r.per_class[c].iou, 3)}</td><td className="mono">{num(u.per_class[c].iou, 3)}</td>{v && <td className="mono">{num(v.per_class[c].iou, 3)}</td>}{dv && <td className="mono">{num(dv.per_class[c].iou, 3)}</td>}</tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{d.validation.reference}. {d.validation.design}. {t("The scores measure agreement with another map, so no model is shown to be more correct on the ground.", "Skor mengukur kecocokan dengan peta lain, jadi tidak membuktikan model mana yang lebih benar di lapangan.")}</p>
          </div>
          <div className="mt-4 mb-2 flex flex-wrap items-center gap-2 text-sm">
            {d.periods.map((x: any) => <button key={x.label} className={`btn ${year === x.label ? "btn-on" : ""}`} onClick={() => setYear(x.label)}>{x.label}</button>)}
            {maps.length > 1 && <select className="field !w-auto" value={shown} onChange={(e) => setShown(e.target.value)} aria-label="model">{maps.map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select>}
            <span className="text-white/60">{t("Swipe: left random forest, right", "Geser: kiri random forest, kanan")} {mapName}</span>
          </div>
          <MapView bounds={s.meta.bounds}
            image={{ url: `${base}web/${s.layers.periods[year].landcover}`, corners: s.layers.corners }}
            compare={{ url: `${EXT}deep/web/${mapData.layers[year].landcover}`, corners: mapData.corners }} />
          <div className="mt-2"><Legend summary={s} /></div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Area by model", "Luas menurut model")} {year} (ha)</h2>
            <table className="data [&_td]:!px-1 [&_th]:!px-1 [&_td:first-child]:!whitespace-normal"><thead><tr><th>{t("Class", "Kelas")}</th><th title="Random forest">RF</th><th>U-Net</th>{pt && <th title="Transformer">Transf.</th>}{dt && <th title="DeepLab">DeepL.</th>}</tr></thead>
              <tbody>{Object.entries(s.classes).filter(([, c]) => c.modelled).map(([k, c]) => <tr key={k}><td>{c[lang]}</td><td className="mono">{num(p.rf_ha[k])}</td><td className="mono">{num(p.unet_ha[k])}</td>{pt && <td className="mono">{num(pt.transformer_ha[k])}</td>}{dt && <td className="mono">{num(dt.deeplab_ha[k])}</td>}</tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{t("Pixels where U-Net agrees with random forest", "Piksel tempat U-Net sepakat dengan random forest")}: {num(p.agreement_with_rf * 100, 1)}%.{pt && <> {t("Transformer with random forest", "Transformer dengan random forest")}: {num(pt.agreement_with_rf * 100, 1)}%.</>}{dt && <> {t("DeepLab with random forest", "DeepLab dengan random forest")}: {num(dt.agreement_with_rf * 100, 1)}%.</>}</p>
          </div>
          {pr && sc && (() => {
            const a = pr.validation.prithvi, b = sc.validation.prithvi_scratch;
            const gain = a.mean_iou - b.mean_iou;
            const pp = pr.periods.find((x: any) => x.label === year);
            return (
              <div className="sheet mt-4">
                <h2 className="mb-2 font-bold">{t("Foundation model: Prithvi-EO 2.0 tiny", "Model foundation: Prithvi-EO 2.0 tiny")}</h2>
                <div className="scroll"><table className="data [&_td]:!px-1 [&_th]:!px-1 [&_td:first-child]:!whitespace-normal"><thead><tr><th>{t("Metric", "Metrik")}</th><th>{t("Pretrained", "Pralatih")}</th><th>{t("Random start", "Dari acak")}</th><th>RF</th></tr></thead>
                  <tbody>{metrics.map(([k, label]) => <tr key={k}><td>{label}</td><td className="mono">{num(a[k], 3)}</td><td className="mono">{num(b[k], 3)}</td><td className="mono">{num(r[k], 3)}</td></tr>)}
                    {Object.keys(a.per_class).map((c) => <tr key={c}><td>IoU · {s.classes[c][lang]}</td><td className="mono">{num(a.per_class[c].iou, 3)}</td><td className="mono">{num(b.per_class[c].iou, 3)}</td><td className="mono">{num(r.per_class[c].iou, 3)}</td></tr>)}</tbody></table></div>
                <p className="mt-2 text-sm">{Math.abs(gain) < 0.01
                  ? t("Starting from the pretrained weights made no clear difference here.", "Memulai dari bobot pralatih tidak memberi beda yang jelas di sini.")
                  : gain > 0 ? t(`Pretrained weights raised mean IoU by ${num(gain, 3)} over the same network started at random.`, `Bobot pralatih menaikkan mean IoU sebesar ${num(gain, 3)} dibanding jaringan sama yang mulai dari acak.`)
                    : t(`The same network started at random scored ${num(-gain, 3)} mean IoU higher than with pretrained weights.`, `Jaringan yang sama dan mulai dari acak justru unggul ${num(-gain, 3)} mean IoU atas yang memakai bobot pralatih.`)}{" "}
                  {t("One training run each, so small gaps are not meaningful.", "Masing-masing satu kali latih, jadi selisih kecil tidak bermakna.")}</p>
                <p className="mt-2 text-xs text-slate-500">{t("Prithvi-EO 2.0 by IBM, NASA and Jülich Supercomputing Centre (Apache-2.0), fine-tuned here on six Sentinel-2 bands.", "Prithvi-EO 2.0 buatan IBM, NASA, dan Jülich Supercomputing Centre (Apache-2.0), disetel ulang di sini pada enam kanal Sentinel-2.")} {num(pr.model.parameters)} {t("parameters", "parameter")}. <a className="underline" href={`${EXT}deep/prithvi_semarang.pt`}>{t("Download weights", "Unduh bobot")}</a></p>
                {pp && <p className="mt-1 text-xs text-slate-500">{t("Built-up area", "Luas terbangun")} {year}: {num(pp.prithvi_ha["5"])} ha · RF {num(p.rf_ha["5"])} ha.</p>}
              </div>
            );
          })()}
          <div className="panel mt-4 text-sm">
            <b>{t("Model card", "Kartu model")}</b>: U-Net, {d.model.levels} {t("levels", "tingkat")}, {num(d.model.parameters)} {t("parameters", "parameter")}, {d.model.channels.length} {t("input channels", "kanal masukan")}, patch {d.model.patch_px}px, {d.model.steps_per_fit} {t("steps", "langkah")}, {d.model.framework}, CPU. <a className="text-sat underline" href={`${EXT}deep/unet_semarang.pt`}>{t("Download weights", "Unduh bobot")}</a>
            {tf && <div className="mt-2"><b>Transformer</b>: {t("compact SegFormer-style network, trained from scratch (no pretrained weights)", "jaringan ringkas bergaya SegFormer, dilatih dari nol (tanpa bobot pralatih)")}, {num(tf.model.parameters)} {t("parameters", "parameter")}, {tf.model.steps_per_fit} {t("steps", "langkah")}, CPU. <a className="text-sat underline" href={`${EXT}deep/segformer_semarang.pt`}>{t("Download weights", "Unduh bobot")}</a></div>}
            {dl && <div className="mt-2"><b>DeepLab</b>: {t("compact DeepLabV3+-style network (dilated convolutions, pyramid pooling), trained from scratch; not the published DeepLabV3+", "jaringan ringkas bergaya DeepLabV3+ (konvolusi dilasi, pyramid pooling), dilatih dari nol; bukan DeepLabV3+ versi publikasi")}, {num(dl.model.parameters)} {t("parameters", "parameter")}, {dl.model.steps_per_fit} {t("steps", "langkah")}, CPU. <a className="text-sat underline" href={`${EXT}deep/deeplab_semarang.pt`}>{t("Download weights", "Unduh bobot")}</a></div>}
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
      <Title sub={t("Semantic segmentation: small networks that read spatial context, compared with the per-pixel random forest.", "Segmentasi semantik: jaringan kecil yang membaca konteks ruang, dibandingkan dengan random forest per piksel.")}>{t("Earth Segment", "Segmentasi")}</Title>
      <WithData>{(s) => <Deep s={s} />}</WithData>
    </>
  );
}
