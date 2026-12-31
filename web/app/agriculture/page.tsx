"use client";

import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, Legend, useExt } from "@/lib/ext";

function Agriculture({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const { data: a, missing } = useExt<any>("modules/agriculture.json");
  return (
    <ExtGate data={a} missing={missing}>{() => {
      const range = a.sensitivity.map((r: any) => r.ha);
      return (
        <>
          <MapView bounds={s.meta.bounds} image={{ url: `${EXT}modules/web/${a.layer}`, corners: a.corners }} />
          <Legend items={[["#c98500", t("1 flood-and-growth cycle", "1 siklus genang lalu tumbuh")], ["#199e70", t("2 cycles", "2 siklus")], ["#3987e5", t("3 cycles", "3 siklus")]]} />
          <p className="mt-2 text-xs text-slate-400">{t("Fields are small: zoom in to see them.", "Petak sawahnya kecil: perbesar peta untuk melihatnya.")}</p>
          <div className="panel mt-4">
            <div className="text-xs text-slate-400">{t("Likely paddy fields", "Indikasi sawah")}</div>
            <div className="mono text-2xl">{num(a.paddy_ha)} ha</div>
            <div className="text-xs text-slate-400">{t(`Between ${num(Math.min(...range))} and ${num(Math.max(...range))} ha when the rule is changed. Not checked in the field.`, `Antara ${num(Math.min(...range))} dan ${num(Math.max(...range))} ha bila aturannya digeser. Belum dicek di lapangan.`)}</div>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("How this is found", "Cara menemukannya")}</h2>
            <p className="text-sm">{t(`${a.window.scenes} radar images from ${a.window.start} to ${a.window.end}. A field counts when its signal drops as if flooded and then rises strongly within ${a.rule.rise_days[1]} days, as rice does after transplanting. Ponds, built-up land and thin strips are left out.`,
              `${a.window.scenes} citra radar dari ${a.window.start} sampai ${a.window.end}. Petak dihitung bila sinyalnya turun seperti tergenang lalu naik tajam dalam ${a.rule.rise_days[1]} hari, seperti padi setelah tanam. Tambak, lahan terbangun, dan jalur tipis dikeluarkan.`)}</p>
            <p className="mt-2 text-xs text-slate-400">{t(`${num(a.cropland_class_pct)}% of these pixels are also cropland on the optical map. Other wet-then-vegetated land can give the same signal, including fishponds that are drained (especially in Tugu).`, `${num(a.cropland_class_pct)}% piksel ini juga terbaca lahan pertanian pada peta optik. Lahan lain bisa memberi sinyal serupa, termasuk tambak yang dikeringkan (terutama di Tugu).`)}</p>
            <table className="data mt-3"><thead><tr><th>{t("Flood below", "Genang di bawah")}</th><th>{t("Rise of at least", "Naik minimal")}</th><th>ha</th></tr></thead>
              <tbody>{a.sensitivity.map((r: any) => <tr key={`${r.flood_db}-${r.rise_db}`}><td className="mono">{num(r.flood_db)} dB</td><td className="mono">{num(r.rise_db)} dB</td><td className="mono">{num(r.ha)}</td></tr>)}</tbody></table>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("By district", "Per kecamatan")}</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th><th>{t("Paddy ha", "Sawah ha")}</th><th>{t("1 cycle", "1 siklus")}</th><th>{t("2+ cycles", "2+ siklus")}</th><th>{t("Cropland built on, ha", "Tani jadi bangunan, ha")}</th></tr></thead>
              <tbody>{a.districts.map((d: any) => <tr key={d.name}><td>{d.name}</td><td className="mono">{num(d.paddy_ha)}</td><td className="mono">{num(d.one_ha)}</td><td className="mono">{num(d.multi_ha)}</td><td className="mono">{num(d.to_built_ha, 1)}</td></tr>)}</tbody></table></div>
            <p className="mt-2 text-xs text-slate-400">{t(`Cropland built on: ${num(a.cropland_to_built_ha, 1)} ha of persistent new built-up land was cropland before.`, `Tani jadi bangunan: ${num(a.cropland_to_built_ha, 1)} ha lahan terbangun baru yang menetap semula lahan pertanian.`)}</p>
            <CsvButton name="agriculture_districts.csv" rows={a.districts} />
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Where does the land behave like a paddy field through the year?", "Di mana lahan berperilaku seperti sawah sepanjang tahun?")}>{t("Agriculture", "Pertanian")}</Title>
    <WithData>{(s) => <Agriculture s={s} />}</WithData></>);
}
