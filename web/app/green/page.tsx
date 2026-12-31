"use client";

import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, Legend, useExt } from "@/lib/ext";

function Green({ s }: { s: Summary }) {
  const { t, lang, num } = useApp();
  const { data: g, missing } = useExt<any>("modules/green.json");
  return (
    <ExtGate data={g} missing={missing}>{() => (
      <>
        <MapView bounds={s.meta.bounds} image={{ url: `${EXT}modules/web/${g.layer}`, corners: g.corners }} />
        <Legend items={[["#008300", t(`Green patch of ${num(g.min_patch_ha, 1)} ha or more`, `Petak hijau ${num(g.min_patch_ha, 1)} ha atau lebih`)], ["#3b4a5c", t(`Built-up within ${g.distance_m} m`, `Terbangun, hijau dalam ${g.distance_m} m`)], ["#d55181", t(`Built-up farther than ${g.distance_m} m`, `Terbangun, hijau lebih dari ${g.distance_m} m`)]]} />
        <div className="mt-4 grid grid-cols-2 gap-3">
          <div className="panel"><div className="text-xs text-slate-400">{t(`Built-up near green`, `Lahan terbangun dekat hijau`)}</div><div className="mono text-2xl">{num(g.near_pct, 1)}%</div></div>
          <div className="panel"><div className="text-xs text-slate-400">{t("Built-up far from green", "Lahan terbangun jauh dari hijau")}</div><div className="mono text-2xl">{num(g.far_ha)} ha</div></div>
        </div>
        <p className="mt-2 text-xs text-slate-400">{t("Straight-line distance, not walking distance. Green means any trees, shrub or grass seen from above, including private land; it is not a list of public parks.", "Jarak garis lurus, bukan jarak jalan kaki. Hijau berarti pepohonan, semak, atau rumput apa pun yang terlihat dari atas, termasuk lahan pribadi; ini bukan daftar taman umum.")}</p>
        <div className="sheet mt-4">
          <h2 className="mb-2 font-bold">{t("By district", "Per kecamatan")} · {g.last}</h2>
          <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th><th>{t("Far ha", "Jauh ha")}</th><th>{t("Near %", "Dekat %")}</th><th>{t("Green %", "Hijau %")}</th><th>{t("Trees %", "Pohon %")}</th><th>{t("Tree loss ha", "Pohon hilang ha")}</th></tr></thead>
            <tbody>{g.districts.map((d: any) => <tr key={d.name}><td>{d.name}</td><td className="mono">{num(d.far_ha)}</td><td className="mono">{num(d.near_pct)}</td><td className="mono">{num(d.green_pct)}</td><td className="mono">{num(d.tree_pct)}</td><td className="mono">{num(d.tree_loss_ha, 1)}</td></tr>)}</tbody></table></div>
          <CsvButton name="green_districts.csv" rows={g.districts} />
        </div>
        <div className="sheet mt-4">
          <h2 className="mb-2 font-bold">{t("Persistent tree loss", "Pohon yang hilang menetap")} · {num(g.tree_loss_ha)} ha</h2>
          <table className="data"><thead><tr><th>{t("Now", "Sekarang")}</th><th>%</th></tr></thead>
            <tbody>{Object.entries<number>(g.loss_to_pct).sort((a, b) => b[1] - a[1]).map(([c, v]) => <tr key={c}><td>{s.classes[c][lang]}</td><td className="mono">{num(v)}</td></tr>)}</tbody></table>
          <p className="mt-2 text-xs text-slate-400">{t("The total matches the Change page. The breakdown of what replaced the trees is approximate.", "Totalnya sama dengan halaman Perubahan. Rincian apa yang menggantikan pohon bersifat perkiraan.")}</p>
        </div>
      </>
    )}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Which built-up areas have no green space nearby?", "Bagian terbangun mana yang tidak punya ruang hijau di dekatnya?")}>{t("Green Space", "Ruang Hijau")}</Title>
    <WithData>{(s) => <Green s={s} />}</WithData></>);
}
