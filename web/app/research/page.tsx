"use client";

import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, useExt } from "@/lib/ext";

function Lab({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const { data: deep, missing } = useExt<any>("deep/deep.json");
  const { data: tf } = useExt<any>("deep/segformer.json");
  const { data: dl } = useExt<any>("deep/deeplab.json");
  const { data: pr } = useExt<any>("deep/prithvi.json");
  const { data: sc } = useExt<any>("deep/prithvi_scratch.json");
  const { data: shift } = useExt<any>("research/shift.json");
  const { data: files } = useExt<any>("../files.json");
  return (
    <ExtGate data={deep} missing={missing}>{() => {
      const c = s.validation.comparison;
      const runs: [string, any, number | null, string | null][] = [
        [t("Logistic regression", "Regresi logistik"), c.logistic_regression, null, null],
        ["Random forest", c.random_forest, null, null],
        ["Gradient boosting", c.gradient_boosting, null, null],
        ["U-Net", deep.validation.unet, deep.model.parameters, "unet_semarang.pt"],
        ...(tf ? [["Transformer", tf.validation.transformer, tf.model.parameters, "segformer_semarang.pt"] as [string, any, number, string]] : []),
        ...(dl ? [["DeepLab", dl.validation.deeplab, dl.model.parameters, "deeplab_semarang.pt"] as [string, any, number, string]] : []),
        ...(pr ? [[t("Prithvi, pretrained", "Prithvi, pralatih"), pr.validation.prithvi, pr.model.parameters, "prithvi_semarang.pt"] as [string, any, number, string]] : []),
        ...(sc ? [[t("Prithvi, random start", "Prithvi, dari acak"), sc.validation.prithvi_scratch, sc.model.parameters, null] as [string, any, number, null]] : []),
      ];
      const best = Math.max(...runs.map((r) => r[1].mean_iou));
      const notebooks = (files?.files ?? []).filter((f: any) => f.path.startsWith("notebooks/"));
      return (
        <div className="space-y-4">
          <div className="sheet">
            <h2 className="mb-2 font-bold">{t("Experiments on the same test pixels", "Eksperimen pada piksel uji yang sama")}</h2>
            <table className="data [&_td]:!px-1 [&_th]:!px-1 [&_td:first-child]:!whitespace-normal"><thead><tr><th>Model</th><th title="Overall agreement">OA</th><th>mIoU</th><th>{t("Weights", "Bobot")}</th></tr></thead>
              <tbody>{runs.map(([name, r, params, weights]) => <tr key={name}><td className={r.mean_iou === best ? "font-bold" : ""}>{name}{params ? <span className="block text-[10px] text-slate-500">{num(params)} {t("parameters", "parameter")}</span> : null}</td><td className="mono">{num(r.overall_accuracy, 3)}</td><td className="mono">{num(r.mean_iou, 3)}</td><td>{weights ? <a className="underline" href={`${EXT}deep/${weights}`}>.pt</a> : "—"}</td></tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-500">{s.validation.reference}. {s.validation.design}. {t("One training run per model, no hyperparameter search: small differences are not meaningful.", "Satu kali latih per model, tanpa pencarian hiperparameter: selisih kecil tidak bermakna.")}</p>
            <CsvButton name="experiments.csv" rows={runs.map(([name, r, params]) => ({ model: name, overall_accuracy: r.overall_accuracy, balanced_accuracy: r.balanced_accuracy, mean_iou: r.mean_iou, macro_f1: r.macro_f1, parameters: params ?? "" }))} />
          </div>
          {shift && (
            <div className="sheet">
              <h2 className="mb-2 font-bold">{t("Distribution shift from the training year", "Pergeseran sebaran dari tahun latih")} {shift.reference} (PSI)</h2>
              <table className="data"><thead><tr><th>{t("Band", "Kanal")}</th>{shift.periods.map((p: string) => <th key={p}>{p}</th>)}</tr></thead>
                <tbody>{Object.entries<any>(shift.psi).map(([band, row]) => <tr key={band}><td>{band}</td>{shift.periods.map((p: string) => <td key={p} className={`mono ${row[p] >= 0.1 ? "font-bold" : ""}`}>{num(row[p], 3)}{row[p] >= 0.25 ? " !!" : row[p] >= 0.1 ? " !" : ""}</td>)}</tr>)}</tbody></table>
              <p className="mt-2 text-xs text-slate-500">{t("! = 0.1 or more, !! = 0.25 or more. A common rule of thumb, not a physical limit. Higher values mean the model sees inputs less like its training data.", "! = 0,1 atau lebih, !! = 0,25 atau lebih. Patokan umum, bukan batas fisik. Makin tinggi, makin berbeda masukan model dari data latihnya.")}</p>
            </div>
          )}
          {notebooks.length > 0 && (
            <div className="panel">
              <h2 className="mb-2 font-bold">{t("Notebooks, with their outputs", "Notebook beserta keluarannya")} ({notebooks.length})</h2>
              <div className="flex flex-wrap gap-2">{notebooks.map((f: any) => <a key={f.path} className="btn mono !text-xs" href={`/data/semarang/${f.path}`} download>{f.path.replace("notebooks/", "").replace(".ipynb", "")}</a>)}</div>
            </div>
          )}
        </div>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (
    <>
      <Title sub={t("Model runs, data shift and the notebooks behind them. These are recorded results; nothing is trained in the browser.", "Hasil latih model, pergeseran data, dan notebook-nya. Ini hasil yang tercatat; tidak ada pelatihan di peramban.")}>{t("Research Laboratory", "Laboratorium Riset")}</Title>
      <WithData>{(s) => <Lab s={s} />}</WithData>
    </>
  );
}
