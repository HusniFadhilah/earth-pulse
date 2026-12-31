"use client";

import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, Legend, useExt } from "@/lib/ext";

function Coast({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const { data: c, missing } = useExt<any>("modules/coast.json");
  return (
    <ExtGate data={c} missing={missing}>{() => {
      const [first, last] = [c.periods[0], c.periods[c.periods.length - 1]];
      return (
        <>
          <MapView bounds={s.meta.bounds} image={{ url: `${EXT}modules/web/${c.layer}`, corners: c.corners }} />
          <Legend items={[["#d55181", t("Land became water", "Darat menjadi air")], ["#c98500", t("Water became land", "Air menjadi darat")], ["#2a78d6", `${t("Water", "Air")} ${last}`]]} />
          <div className="mt-4 grid grid-cols-2 gap-3">
            <div className="panel"><div className="text-xs text-slate-400">{t("Land to water", "Darat ke air")}</div><div className="mono text-2xl">{num(c.to_water_ha)} ha</div></div>
            <div className="panel"><div className="text-xs text-slate-400">{t("Water to land", "Air ke darat")}</div><div className="mono text-2xl">{num(c.to_land_ha)} ha</div></div>
          </div>
          <p className="mt-2 text-xs text-slate-400">{t(`A change counts only if it holds in ${c.early.join(" and ")} and again in ${c.late.join(" and ")}. Water includes fishponds, so filling or draining a pond counts too. This is not a measure of erosion or land subsidence.`,
            `Perubahan dihitung hanya bila konsisten pada ${c.early.join(" dan ")} lalu pada ${c.late.join(" dan ")}. Air mencakup tambak, jadi tambak yang diisi atau dikeringkan ikut terhitung. Ini bukan ukuran abrasi atau penurunan tanah.`)}</p>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Coastal districts", "Kecamatan pesisir")} (ha)</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th><th>{t("Water", "Air")} {first}</th><th>{t("Water", "Air")} {last}</th><th>{t("To water", "Jadi air")}</th><th>{t("To land", "Jadi darat")}</th></tr></thead>
              <tbody>{c.districts.map((d: any) => <tr key={d.name}><td>{d.name}</td><td className="mono">{num(d[`water_${first}_ha`])}</td><td className="mono">{num(d[`water_${last}_ha`])}</td><td className="mono">{num(d.to_water_ha)}</td><td className="mono">{num(d.to_land_ha)}</td></tr>)}</tbody></table></div>
            <CsvButton name="coast_districts.csv" rows={c.districts} />
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Water area in the coastal districts", "Luas air di kecamatan pesisir")}</h2>
            <table className="data"><thead><tr><th>{t("Period", "Periode")}</th><th>ha</th></tr></thead>
              <tbody>{c.yearly.map((y: any) => <tr key={y.label}><td>{y.label}</td><td className="mono">{num(y.water_ha)}</td></tr>)}</tbody></table>
            <p className="mt-2 text-xs text-slate-400">{t("Landsat, 30 m, inside the city boundary only. Tide and pond filling on the image dates affect these numbers.", "Landsat, 30 m, hanya di dalam batas kota. Pasang surut dan pengisian tambak pada tanggal citra memengaruhi angka ini.")}</p>
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Where has the line between land and water moved since 1997?", "Di mana batas darat dan air bergeser sejak 1997?")}>{t("Coast", "Pesisir")}</Title>
    <WithData>{(s) => <Coast s={s} />}</WithData></>);
}
