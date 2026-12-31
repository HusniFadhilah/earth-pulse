"use client";

import { useState } from "react";
import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";
import { CsvButton, EXT, ExtGate, Legend, useExt } from "@/lib/ext";

function Flood({ s }: { s: Summary }) {
  const { t, lang, num } = useApp();
  const { data: f, missing } = useExt<any>("flood/flood.json");
  const [id, setId] = useState("2025-10");
  const [date, setDate] = useState("");
  return (
    <ExtGate data={f} missing={missing}>{() => {
      const e = f.events.find((x: any) => x.id === id) ?? f.events[0];
      const pass = e.passes.find((p: any) => p.date === date);
      const all: any[] = f.events.flatMap((x: any) => x.passes);
      const above = all.filter((p) => p.above_background);
      const clear = all.filter((p) => p.candidate_ha > 1.5 * p.background_ha[1]);
      const margin = Math.max(0, ...above.map((p) => p.candidate_ha - p.background_ha[1]));
      return (
        <>
          <div className="panel mb-4 border border-amber/40 text-sm">
            <b className="text-amber">{clear.length === 0 ? t("Flooding could not be detected reliably", "Banjir tidak berhasil dideteksi secara andal") : t("Candidates only, not a verified flood map", "Hanya kandidat, bukan peta banjir terverifikasi")}</b>
            <p className="mt-1">{t(`Of ${all.length} radar images taken around reported floods, ${above.length} exceeded the highest value seen on ordinary dates (by at most ${num(margin, 1)} ha).`,
              `Dari ${all.length} citra radar di sekitar kejadian banjir, ${above.length} melebihi nilai tertinggi pada tanggal biasa (selisih paling besar ${num(margin, 1)} ha).`)}{" "}
              {t("Do not use these maps to decide where it flooded.", "Jangan pakai peta ini untuk menentukan lokasi yang kebanjiran.")}</p>
            <p className="mt-1 text-white/60">{t("Likely reasons: water between buildings often brightens radar instead of darkening it, fish ponds and rice fields change on their own, and the satellite passes only every few days.",
              "Kemungkinan sebabnya: air di antara bangunan sering membuat radar lebih terang, bukan gelap; tambak dan sawah berubah-ubah sendiri; dan satelit hanya lewat beberapa hari sekali.")}</p>
          </div>
          <div className="mb-2 flex flex-wrap gap-2">
            {f.events.map((x: any) => <button key={x.id} className={`btn ${e.id === x.id ? "btn-on" : ""}`} onClick={() => { setId(x.id); setDate(""); }}>{x.id}</button>)}
          </div>
          <p className="mb-2 text-sm text-white/70">{e.note[lang]} <a className="text-sat underline" href={e.report} target="_blank" rel="noreferrer">{t("News report", "Berita")}</a></p>
          <div className="mb-2 flex flex-wrap gap-2">
            <button className={`btn ${!pass ? "btn-on" : ""}`} onClick={() => setDate("")}>{t("All images", "Semua citra")}</button>
            {e.passes.map((p: any) => <button key={p.date} className={`btn ${date === p.date ? "btn-on" : ""}`} onClick={() => setDate(p.date)}>{p.date}</button>)}
          </div>
          <MapView bounds={s.meta.bounds} image={{ url: `${EXT}flood/web/${pass ? pass.layer : e.layer}`, corners: f.corners }} />
          <Legend items={[["#00e5ff", t("Flood candidate (not verified)", "Kandidat banjir (belum terverifikasi)")]]} />
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Flood images against ordinary dates", "Citra banjir dibanding tanggal biasa")}</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("Image (WIB)", "Citra (WIB)")}</th><th>{t("Candidate ha", "Kandidat ha")}</th><th>{t("Ordinary dates ha", "Tanggal biasa ha")}</th></tr></thead>
              <tbody>{e.passes.map((p: any) => <tr key={p.date}><td>{p.time.replace(" WIB", "")}</td><td className="mono">{num(p.candidate_ha)}</td><td className="mono">{num(p.background_ha[0])}–{num(p.background_ha[1])} ({e.controls.filter((c: any) => String(c.orbit) === String(p.orbit)).length}×)</td></tr>)}</tbody></table></div>
            <p className="mt-2 text-xs text-slate-500">{t("Ordinary dates: images from a period with no reported flood, processed with the same rule. The number in brackets is how many.",
              "Tanggal biasa: citra dari masa tanpa berita banjir, diolah dengan aturan yang sama. Angka dalam kurung adalah jumlahnya.")}</p>
          </div>
          <div className="sheet mt-4">
            <h2 className="mb-2 font-bold">{t("Candidates by district (all images)", "Kandidat per kecamatan (semua citra)")}</h2>
            <div className="scroll"><table className="data"><thead><tr><th>{t("District", "Kecamatan")}</th><th>ha</th><th>%</th></tr></thead>
              <tbody>{e.districts.map((d: any) => <tr key={d.name}><td>{d.name}</td><td className="mono">{num(d.candidate_ha)}</td><td className="mono">{num(d.share_pct, 2)}</td></tr>)}</tbody></table></div>
            <CsvButton name={`flood_districts_${e.id}.csv`} rows={e.districts} />{" "}
            <a className="btn" href={`${EXT}flood/flood_${e.id}.geojson`}>GeoJSON</a>
          </div>
          <div className="panel mt-4 text-sm">
            <b>{t("Rule", "Aturan")}</b>: VH &lt; {f.rule.water_db} dB; {t("drop of at least", "turun minimal")} {f.rule.drop_db} dB {t("from the dry-season median on the same orbit; slope at most", "dari median kemarau pada orbit sama; lereng maksimal")} {f.rule.max_slope_pct}%; {t("patches of at least", "luasan minimal")} {num(f.rule.min_ha, 1)} ha; {t("permanent water removed, and land that looked like water on at least", "air permanen dibuang, begitu juga lahan yang tampak seperti air pada minimal")} {num(f.rule.often_wet_share * 100)}% {t("of 2022 images", "citra 2022")}. {f.source}.
          </div>
        </>
      );
    }}</ExtGate>
  );
}

export default function Page() {
  const { t } = useApp();
  return (<><Title sub={t("Radar flood candidates for three reported floods in Semarang.", "Kandidat banjir dari radar untuk tiga kejadian banjir di Semarang.")}>{t("Flood", "Banjir")}</Title>
    <WithData>{(s) => <Flood s={s} />}</WithData></>);
}
