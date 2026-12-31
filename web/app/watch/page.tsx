"use client";

import { useEffect, useState } from "react";
import MapView from "@/components/MapView";
import { Title, WithData } from "@/components/ui";
import { useApp, type Summary } from "@/lib/core";

function Watch({ s }: { s: Summary }) {
  const { t, num } = useApp();
  const [data, setData] = useState<any>(null);
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    fetch("/data/watch/latest.json", { cache: "no-store" })
      .then(async (r) => { if (!r.ok) throw new Error(); const latest = await r.json(); const h = await fetch("/data/watch/history.json", { cache: "no-store" }).then((x) => (x.ok ? x.json() : [])); setData({ latest, history: h }); })
      .catch(() => setMissing(true));
  }, []);
  if (missing) return <div className="panel">{t("No monitoring run has been published yet.", "Belum ada hasil pemantauan yang diterbitkan.")}</div>;
  if (!data) return <div className="panel">{t("Loading…", "Memuat…")}</div>;
  const d = data.latest;
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-4">
        {[[t("Last run (UTC)", "Terakhir dijalankan (UTC)"), d.run_at.slice(0, 16).replace("T", " ")], [t("Vegetation loss", "Vegetasi hilang"), `${num(d.vegetation_loss_ha, 1)} ha`], [t("Cleared or built (candidate)", "Jadi terbuka/terbangun (kandidat)"), `${num(d.possible_construction_ha, 1)} ha`], [t("Area comparable", "Area bisa dibandingkan"), `${num(d.comparable_pct, 0)}%`]].map(([l, v]) => <div key={l} className="panel"><div className="text-xs text-white/60">{l}</div><div className="mono text-xl">{v}</div></div>)}
      </div>
      <p className={`mt-3 rounded-lg border p-3 text-sm ${d.alert ? "border-coral/60 bg-coral/10" : "border-white/10"}`}>
        {d.status === "insufficient_data" ? t("Too cloudy to compare: no alert decision.", "Terlalu berawan untuk dibandingkan: tidak ada keputusan peringatan.") : d.alert ? t("Alert: flagged area is above the threshold. Check the imagery before acting.", "Peringatan: luas terdeteksi melewati ambang. Periksa citra sebelum bertindak.") : t("Below the alert threshold.", "Di bawah ambang peringatan.")} {t("Comparing", "Membandingkan")} {d.current.start} – {d.current.end} {t("with", "dengan")} {d.baseline.start} – {d.baseline.end}.
      </p>
      <div className="mt-3"><MapView bounds={s.meta.bounds} image={d.layer ? { url: `/data/watch/${d.layer}?v=${d.run_at}`, corners: d.corners } : null} /></div>
      <p className="mt-2 text-xs text-white/60"><span style={{ color: "#f97316" }}>■</span> {t("cleared or newly built (candidate)", "jadi terbuka atau terbangun (kandidat)")} <span style={{ color: "#fbbf24" }}>■</span> {t("vegetation loss", "vegetasi hilang")}</p>
      <div className="panel mt-3 text-sm">
        <b>{t("E-mail alerts", "Peringatan email")}</b>: {t("when the threshold is crossed, a GitHub issue mentions the repository owner, and GitHub e-mails them according to their notification settings.", "saat ambang terlampaui, sebuah issue GitHub menandai pemilik repositori, lalu GitHub mengirim email sesuai pengaturan notifikasinya.")}
      </div>
      <div className="sheet mt-4">
        <h2 className="mb-2 font-bold">{t("History", "Riwayat")}</h2>
        <table className="data"><thead><tr><th>{t("Run", "Dijalankan")}</th><th>{t("Vegetation loss ha", "Vegetasi hilang ha")}</th><th>{t("Cleared/built ha", "Terbuka/terbangun ha")}</th><th>{t("Alert", "Peringatan")}</th></tr></thead>
          <tbody>{[...data.history].reverse().map((h: any) => <tr key={h.run_at}><td>{h.run_at.slice(0, 10)}</td><td className="mono">{num(h.vegetation_loss_ha, 1)}</td><td className="mono">{num(h.possible_construction_ha, 1)}</td><td>{h.status === "insufficient_data" ? "—" : h.alert ? t("yes", "ya") : t("no", "tidak")}</td></tr>)}</tbody></table>
      </div>
      <p className="mt-3 text-xs text-white/50">{t("Runs on a schedule in GitHub Actions. Candidates come from spectral thresholds, not from a survey; harvests, ploughing and dry spells can trigger them.", "Dijalankan terjadwal lewat GitHub Actions. Kandidat berasal dari ambang spektral, bukan survei; panen, pembajakan, dan musim kering bisa memicunya.")}</p>
    </>
  );
}

export default function Page() {
  const { t } = useApp();
  return (
    <>
      <Title sub={t("Scheduled check of the newest Sentinel-2 imagery against the same season a year earlier.", "Pemeriksaan terjadwal citra Sentinel-2 terbaru terhadap musim yang sama setahun sebelumnya.")}>Pulse Watch</Title>
      <WithData>{(s) => <Watch s={s} />}</WithData>
    </>
  );
}
