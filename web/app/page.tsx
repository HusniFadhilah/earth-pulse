"use client";

import Link from "next/link";
import MapView from "@/components/MapView";
import { AreaBars } from "@/components/charts";
import { Legend, Title, WithData } from "@/components/ui";
import { useApp } from "@/lib/core";

export default function Home() {
  const { t, num, base } = useApp();
  return (
    <WithData>
      {(s) => {
        const first = s.periods[0], last = s.periods[s.periods.length - 1];
        const stat = (label: string, value: string, note: string) => (
          <div className="panel">
            <div className="text-xs text-white/60">{label}</div>
            <div className="mono mt-1 text-2xl">{value}</div>
            <div className="mt-1 text-xs text-white/50">{note}</div>
          </div>
        );
        const delta = (c: string) => {
          const a = first.areas_common_ha[c], b = last.areas_common_ha[c];
          return `${num(a)} → ${num(b)} ha`;
        };
        return (
          <>
            <Title sub={t("Select a location. Explore its history. Measure its transformation.",
              "Pilih lokasi. Telusuri sejarahnya. Ukur perubahannya.")}>
              {s.meta.name}: {first.label}–{last.label}
            </Title>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {stat(t("Mapped built-up", "Lahan terbangun terpetakan"), delta("5"), t("post-classification, common mask", "pasca-klasifikasi, masker bersama"))}
              {stat(t("Mapped trees / forest", "Pepohonan / hutan terpetakan"), delta("2"), t("not a deforestation measure", "bukan ukuran deforestasi"))}
              {stat(s.change.persistence_applied === false ? t("Built-up gain (no persistence test)", "Terbangun baru (tanpa uji persistensi)") : t("Persistent built-up gain", "Pertambahan terbangun persisten"), `${num(s.change.persistent_builtup_gain_ha)} ha`, t("candidate, needs verification", "kandidat, perlu verifikasi"))}
              {stat(t("Comparable area", "Area yang bisa dibandingkan"), `${num(s.common.pct_of_aoi, 1)}%`, `${num(s.meta.aoi_area_ha)} ha AOI · ${s.meta.resolution_m} m`)}
            </div>
            <div className="mt-4 grid gap-4 lg:grid-cols-[2fr_1fr]">
              <div>
                <MapView height="52vh" bounds={s.meta.bounds}
                  image={{ url: base + "web/" + s.layers.periods[last.label].landcover, corners: s.layers.corners, opacity: 0.85 }} />
                <div className="mt-2"><Legend summary={s} /></div>
              </div>
              <div className="panel">
                <h2 className="mb-2 font-bold">{t("Where built-up gain concentrates", "Di mana lahan terbangun bertambah")}</h2>
                {!s.districts.length && <p className="text-sm text-white/60">{t("District breakdown exists only for the Semarang pilot.", "Rincian per kecamatan hanya tersedia untuk pilot Semarang.")}</p>}
                <table className="w-full text-sm">
                  <tbody>
                    {s.districts.slice(0, 8).map((d) => (
                      <tr key={d.name} className="border-b border-white/10">
                        <td className="py-1">{d.name}</td>
                        <td className="mono py-1 text-right">{num(d.builtup_gain_ha, 1)} ha</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Link className="btn btn-on" href="/explorer/">{t("Explore the map", "Jelajahi peta")}</Link>
                  <Link className="btn" href="/change/">{t("See transitions", "Lihat transisi")}</Link>
                </div>
              </div>
            </div>
            <div className="sheet mt-4">
              <h2 className="mb-3 font-bold">{t("Mapped area by class (ha)", "Luas terpetakan per kelas (ha)")}</h2>
              <AreaBars summary={s} />
            </div>
          </>
        );
      }}
    </WithData>
  );
}
