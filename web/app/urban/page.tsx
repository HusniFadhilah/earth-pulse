"use client";

import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, Legend, useExt } from "@/lib/ext";

function Urban({ s }: { s: Summary }) {
  const { t, lang, num } = useApp();
  const { data: u, missing } = useExt<any>("modules/urban.json");
  return (
    <ExtGate data={u} missing={missing}>{() => {
      const kinds: [string, string][] = [["infill", t("Infill (mostly surrounded by built-up)", "Pengisian (dikelilingi lahan terbangun)")], ["edge", t("Edge (extends the built-up fringe)", "Tepi (meluas dari pinggiran)")], ["outlying", t("Outlying (detached)", "Loncatan (terpisah)")]];
      const max = Math.max(...kinds.map(([k]) => u.by_type[k]));
      return (
        <>
          <MapView bounds={s.meta.bounds} image={{ url: `${EXT}modules/web/${u.layer}`, corners: u.corners }} />
          <Legend items={[...kinds.map(([k, l]): [string, string] => [u.colors[k], l]), ["#3b4a5c", t("Already built", "Sudah terbangun")]]} />
          <p className="mt-2 text-xs text-slate-400">{t("New patches are small: zoom in to see them.", "Petak barunya kecil: perbesar peta untuk melihatnya.")}</p>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("How the city grew", "Cara kota bertambah")} · {num(u.gain_ha)} ha</h2>
            {kinds.map(([k, l]) => (
              <div key={k} className="mb-2 text-xs">
                <div>{l}</div>
                <div className="flex items-center gap-2"><span className="h-3 rounded-r" style={{ width: `${(u.by_type[k] / max) * 70}%`, background: u.colors[k] }} /><span className="mono">{num(u.by_type[k])} ha</span></div>
              </div>
            ))}
            <p className="mt-2 text-xs text-slate-400">{t(`Only persistent gain: not built in ${u.years[0]} and ${u.years[1]}, built in ${u.years[2]} and ${u.years[3]}. The plain difference between two maps is much larger and includes classification noise.`,
              `Hanya penambahan persisten: belum terbangun pada ${u.years[0]} dan ${u.years[1]}, terbangun pada ${u.years[2]} dan ${u.years[3]}. Selisih langsung dua peta jauh lebih besar dan mengandung derau klasifikasi.`)}</p>
            <table className="data mt-3"><thead><tr><th>{t("Was in", "Semula pada")} {u.source_year}</th><th>ha</th></tr></thead>
              <tbody>{Object.entries<number>(u.sources_ha).sort((a, b) => b[1] - a[1]).map(([c, v]) => <tr key={c}><td>{s.classes[c][lang]}</td><td className="mono">{num(v, 1)}</td></tr>)}</tbody></table>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("By district", "Per kecamatan")} · {u.years[u.years.length - 1]}</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th><th>{t("Gain ha", "Tambah ha")}</th><th>{t("Infill", "Pengisian")}</th><th>{t("Edge", "Tepi")}</th><th>{t("Outlying", "Loncatan")}</th><th>{t("Built %", "Terbangun %")}</th><th>{t("Green %", "Hijau %")}</th></tr></thead>
              <tbody>{u.districts.map((d: any) => <tr key={d.name}><td>{d.name}</td><td className="mono">{num(d.gain_ha, 1)}</td><td className="mono">{num(d.infill_ha, 1)}</td><td className="mono">{num(d.edge_ha, 1)}</td><td className="mono">{num(d.outlying_ha, 1)}</td><td className="mono">{num(d.built_pct)}</td><td className="mono">{num(d.green_pct)}</td></tr>)}</tbody></table></div>
            <p className="mt-2 text-xs text-slate-400">{t("Green is trees plus shrub, grass and wetland; cropland is not counted. No population data is used.", "Hijau adalah pepohonan ditambah semak, rumput, dan lahan basah; pertanian tidak dihitung. Data penduduk tidak dipakai.")}</p>
            <CsvButton name="urban_districts.csv" rows={u.districts} />
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Did the city fill in, spread at its edge, or jump outward?", "Apakah kota mengisi ruang kosong, meluas di tepi, atau meloncat keluar?")}>{t("Urban Growth", "Perkotaan")}</Title>
    <WithData>{(s) => <Urban s={s} />}</WithData></>);
}
