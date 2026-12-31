"""Scientific report in Indonesian and English: HTML, Markdown, DOCX and PDF from one block list.

Every number is read from summary.json, which is computed by the pipeline.
"""
from __future__ import annotations

import base64
import html
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from PIL import Image

from .indices import FORMULAS


def _figure(s: dict, web: Path, layers: list[tuple[str, str]], out: Path, legend: dict | None):
    x0, y0, x1, y1 = s["layers"]["mercator_bounds"]
    lat = (s["meta"]["bounds"][1] + s["meta"]["bounds"][3]) / 2
    ground = math.cos(math.radians(lat))  # Web Mercator metres -> ground metres
    fig, axes = plt.subplots(1, len(layers), figsize=(5.2 * len(layers), 4.9), dpi=150, squeeze=False)
    for ax, (name, title) in zip(axes[0], layers):
        im = Image.open(web / name)
        ax.imshow(im, extent=[0, (x1 - x0) * ground / 1000, 0, (y1 - y0) * ground / 1000],
                  interpolation="nearest")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("km")
        ax.tick_params(labelsize=7)
        w = (x1 - x0) * ground / 1000
        ax.plot([w * 0.04, w * 0.04 + 5], [0.8, 0.8], color="black", lw=3)
        ax.text(w * 0.04 + 2.5, 1.2, "5 km", ha="center", fontsize=8)
        ax.annotate("N", xy=(0.96, 0.97), xytext=(0.96, 0.87), xycoords="axes fraction", ha="center",
                    arrowprops=dict(arrowstyle="-|>"), fontsize=9)
    if legend:
        fig.legend(handles=[Patch(color=c, label=l) for l, c in legend.items()], loc="lower center",
                   ncol=min(len(legend), 6), fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out)
    plt.close(fig)


def _n(v, lang, d=1):
    text = f"{v:,.{d}f}"
    return text.translate(str.maketrans({",": ".", ".": ","})) if lang == "id" else text


def build_blocks(s: dict, lang: str, figs: dict) -> list[tuple]:
    L = lambda en, id_: id_ if lang == "id" else en
    cls = {str(k): v for k, v in s["classes"].items()}
    name = lambda c: cls[str(c)][lang]
    m, P, t, ch, v = s["meta"], s["periods"], s["transitions"], s["change"], s["validation"]
    first, last = m["periods"][0], m["periods"][-1]
    modelled = [c for c, info in cls.items() if info["modelled"]]
    persistent = ch.get("persistence_applied", True)
    persistent = ch.get("persistence_applied", True)
    B: list[tuple] = []
    h = lambda x: B.append(("h", x))
    p = lambda x: B.append(("p", x))
    table = lambda rows: B.append(("t", rows))

    B.append(("title", f"EARTH PULSE - {m['name']}: {first}-{last}"))
    p(L("PRELIMINARY MAPPED ESTIMATES. No independent field or high-resolution reference data were used, "
        "so none of these figures is a validated estimate of actual land-cover area.",
        "ESTIMASI PETA AWAL. Tidak ada data referensi lapangan atau citra resolusi tinggi yang independen, "
        "sehingga angka di laporan ini bukan estimasi luas tutupan lahan yang tervalidasi."))

    h(L("1-2. Study area and location", "1-2. Wilayah studi dan lokasi"))
    west, south, east, north = m["bounds"]
    p(L(f"{m['name']}, boundary from OpenStreetMap. Bounding box {west:.4f}, {south:.4f} to {east:.4f}, "
        f"{north:.4f} (WGS84). Area {_n(m['aoi_area_ha'], lang, 0)} ha. Analysis grid {m['crs']}.",
        f"{m['name']}, batas dari OpenStreetMap. Kotak batas {west:.4f}, {south:.4f} sampai {east:.4f}, "
        f"{north:.4f} (WGS84). Luas {_n(m['aoi_area_ha'], lang, 0)} ha. Grid analisis {m['crs']}."))

    h(L("3-6. Data, dates, sensor and resolution", "3-6. Data, tanggal, sensor, dan resolusi"))
    p(L("Sentinel-2 MSI Level-2A surface reflectance (Element 84 Earth Search STAC). Visible and NIR bands are "
        "observed at 10 m; red-edge and SWIR at 20 m and are resampled to the 10 m grid, which adds no detail.",
        "Reflektansi permukaan Sentinel-2 MSI Level-2A (katalog STAC Earth Search, Element 84). Band tampak dan "
        "NIR diamati pada 10 m; red-edge dan SWIR pada 20 m lalu di-resample ke grid 10 m, tanpa menambah detail."))
    table([[L("Period", "Periode"), L("Dates", "Tanggal"), L("Scenes used / found", "Adegan dipakai / ditemukan"),
            L("AOI observed %", "AOI teramati %"), L("Median clear obs.", "Median pengamatan jernih")]] +
          [[q["label"], f"{q['start']} - {q['end']}", f"{len(q['scenes'])} / {q['n_candidates']}",
            _n(q["observed_pct"], lang, 2), _n(q["clear_observations"]["median"], lang, 0)] for q in P])

    h(L("7. Preprocessing", "7. Pra-pemrosesan"))
    p(L("Scenes ranked by clear fraction inside the AOI. Scene Classification Layer classes 4-7 kept; cloud, "
        "shadow and cirrus masks dilated by 30 m. BOA offset handled per item. Per-pixel median composite of "
        "clear observations; NDVI 10th and 90th percentiles describe the within-season range. Pixels with no "
        "clear observation are NoData and excluded from every comparison.",
        "Adegan diurutkan menurut fraksi jernih di dalam AOI. Kelas SCL 4-7 dipakai; masker awan, bayangan, dan "
        "sirus diperluas 30 m. Offset BOA ditangani per item. Komposit median per piksel dari pengamatan jernih; "
        "persentil NDVI ke-10 dan ke-90 menggambarkan rentang dalam musim. Piksel tanpa pengamatan jernih "
        "diberi NoData dan dikeluarkan dari semua perbandingan."))
    p("; ".join(f"{k.upper()} = {f}" for k, f in FORMULAS.items()))

    h(L("8-9. Classification and change detection", "8-9. Metode klasifikasi dan deteksi perubahan"))
    p(L(f"Random forest trained on the {m['training_period']} composite with ESA WorldCover 2021 pseudo-labels, "
        "then applied to all periods. Temperature scaling is applied only if it improves held-out calibration. Change detection is post-classification "
        f"on the common observed mask. A candidate change requires confidence >= {m['confident_threshold']} on both "
        f"dates and a patch >= {m['min_mapping_unit_ha']} ha. " + ("Persistent built-up gain requires non-built in the first two periods and built-up in the last two."
             if persistent else "Fewer than four periods: NO persistence test was applied; gain and loss are single-pair candidates."),
        f"Random forest dilatih pada komposit {m['training_period']} dengan label semu ESA WorldCover 2021, lalu "
        "diterapkan ke semua periode. Temperature scaling hanya diterapkan bila memperbaiki kalibrasi pada data yang ditahan. Deteksi perubahan "
        "bersifat pasca-klasifikasi pada masker pengamatan bersama. Kandidat perubahan mensyaratkan keyakinan "
        f">= {m['confident_threshold']} pada kedua tanggal dan petak >= {m['min_mapping_unit_ha']} ha. " +
        ("Pertambahan lahan terbangun persisten mensyaratkan bukan terbangun pada dua periode pertama dan "
         "terbangun pada dua periode terakhir." if persistent else
         "Kurang dari empat periode: TIDAK ada uji persistensi; pertambahan dan kehilangan adalah kandidat "
         "dari satu pasang tanggal.")))

    h(L("10-11. Validation and performance", "10-11. Strategi validasi dan kinerja"))
    p(L(f"Reference: {v['reference']}. Design: {v['design']}. These scores measure AGREEMENT with another map, "
        "not accuracy on the ground.",
        f"Acuan: {v['reference']}. Desain: {v['design']}. Skor berikut mengukur KESESUAIAN dengan peta lain, "
        "bukan akurasi di lapangan."))
    table([[L("Model", "Model"), "OA", L("Balanced acc.", "Akurasi seimbang"), "mIoU", "Macro F1"]] +
          [[k, _n(r["overall_accuracy"], lang, 3), _n(r["balanced_accuracy"], lang, 3),
            _n(r["mean_iou"], lang, 3), _n(r["macro_f1"], lang, 3)] for k, r in v["comparison"].items()])
    rf = v["comparison"]["random_forest"]
    table([[L("Class", "Kelas"), L("User's acc.", "Akurasi pengguna"), L("Producer's acc.", "Akurasi produsen"),
            "F1/Dice", "IoU", "n"]] +
          [[name(c), _n(x["precision_users"], lang, 3), _n(x["recall_producers"], lang, 3),
            _n(x["f1_dice"], lang, 3), _n(x["iou"], lang, 3), x["support"]] for c, x in rf["per_class"].items()])
    table([[L("Reference / predicted", "Acuan / prediksi"), *[name(c) for c in rf["classes"]]]] +
          [[name(c), *row] for c, row in zip(rf["classes"], rf["confusion_matrix"])])
    table([[L("Geographic holdout", "Holdout geografis"), "OA", "mIoU"]] +
          [[k, _n(r["overall_accuracy"], lang, 3), _n(r["mean_iou"], lang, 3)]
           for k, r in v["geographic_transfer"].items()])

    h(L("12. Land-cover statistics (mapped area, ha)", "12. Statistik tutupan lahan (luas terpetakan, ha)"))
    table([[L("Class", "Kelas"), *m["periods"], L(f"Change {first}-{last}", f"Perubahan {first}-{last}")]] +
          [[name(c), *[_n(q["areas_common_ha"][c], lang, 0) for q in P],
            _n(P[-1]["areas_common_ha"][c] - P[0]["areas_common_ha"][c], lang, 0)] for c in modelled])
    p(L(f"Computed on pixels observed in all periods ({_n(s['common']['pct_of_aoi'], lang, 2)}% of the AOI), "
        "pixel area 0.01 ha in UTM (scale error below about 0.1%).",
        f"Dihitung pada piksel yang teramati di semua periode ({_n(s['common']['pct_of_aoi'], lang, 2)}% AOI), "
        "luas piksel 0,01 ha pada UTM (galat skala di bawah sekitar 0,1%)."))
    B.append(("img", figs["cover"], L("Land cover", "Tutupan lahan")))

    h(L("13. Transition matrix (ha)", "13. Matriks transisi (ha)") + f" {first} -> {last}")
    ids = [i for i, c in enumerate(t["order"]) if str(c) in modelled]
    table([[L("From / to", "Dari / ke"), *[name(t["order"][j]) for j in ids]]] +
          [[name(t["order"][i]), *[_n(t["matrix_ha"][i][j], lang, 0) for j in ids]] for i in ids])

    h(L("14. Geographic change", "14. Perubahan geografis"))
    B.append(("img", figs["change"], L("Candidate change", "Kandidat perubahan")))
    gain_en, gain_id = (("Persistent built-up gain", "Pertambahan lahan terbangun persisten") if persistent else
                        ("Candidate built-up gain (no persistence test)", "Kandidat terbangun baru (tanpa uji persistensi)"))
    loss_en, loss_id = (("Persistent tree-cover loss", "Kehilangan tutupan pohon persisten") if persistent else
                        ("Candidate tree-cover loss (no persistence test)", "Kandidat hilang tutupan pohon (tanpa uji persistensi)"))
    p(L(f"Raw map difference: {_n(ch['all_changed_ha'], lang, 0)} ha. Candidate (confident, >= MMU): "
        f"{_n(ch['candidate_changed_ha'], lang, 0)} ha. {gain_en}: "
        f"{_n(ch['persistent_builtup_gain_ha'], lang, 0)} ha. {loss_en} (not evidence of "
        f"deforestation): {_n(ch['persistent_tree_loss_ha'], lang, 0)} ha.",
        f"Selisih peta mentah: {_n(ch['all_changed_ha'], lang, 0)} ha. Kandidat (yakin, >= unit pemetaan "
        f"minimum): {_n(ch['candidate_changed_ha'], lang, 0)} ha. {gain_id}: "
        f"{_n(ch['persistent_builtup_gain_ha'], lang, 0)} ha. {loss_id} (bukan bukti "
        f"deforestasi): {_n(ch['persistent_tree_loss_ha'], lang, 0)} ha."))
    ndvi = ", ".join(f"{q['label']}: {_n(q['indices']['ndvi']['median'], lang, 2)}" for q in P)
    p(L(f"Read class swings with care. Median dry-season NDVI differs between years ({ndvi}), so part of the "
        "movement between trees, cropland and other vegetation is likely greenness and model confusion, not land "
        "conversion. The raw map difference is an upper, noisy figure.",
        f"Baca naik-turun luas kelas dengan hati-hati. Median NDVI musim kemarau berbeda antartahun ({ndvi}), "
        "sehingga sebagian pergeseran antara pepohonan, lahan pertanian, dan vegetasi lain kemungkinan berasal dari "
        "tingkat kehijauan dan kekeliruan model, bukan alih fungsi lahan. Selisih peta mentah adalah angka atas "
        "yang banyak derau."))
    if s["districts"]:
        table([[L("District", "Kecamatan"), L("Built-up gain (ha)", "Tambah terbangun (ha)"),
                L("Tree loss (ha)", "Hilang pohon (ha)"), L("Comparable %", "Sebanding %")]] +
              [[d["name"], _n(d["builtup_gain_ha"], lang), _n(d["tree_loss_ha"], lang),
                _n(d["comparable_pct"], lang)] for d in s["districts"]])

    h(L("15. Uncertainty", "15. Ketidakpastian"))
    c = v["calibration"]
    if not c.get("applied", True):
        p(L(f"Temperature scaling (T={c['candidate_temperature']}) was tested on held-out blocks and made calibration "
            f"worse (ECE {c['ece_before']} to {c['ece_candidate']}), so it was NOT applied.",
            f"Temperature scaling (T={c['candidate_temperature']}) diuji pada blok yang ditahan dan justru memperburuk "
            f"kalibrasi (ECE {c['ece_before']} menjadi {c['ece_candidate']}), sehingga TIDAK diterapkan."))
    if c.get("applied", True):
        p(L(f"Temperature {c['temperature']}; expected calibration error {c['ece_before']} before and "
            f"{c['ece_after']} after, on held-out blocks, against pseudo-labels only.",
            f"Temperature {c['temperature']}; expected calibration error {c['ece_before']} sebelum dan "
            f"{c['ece_after']} sesudah, pada blok yang ditahan, hanya terhadap label semu."))
    table([[L("Confidence threshold", "Ambang keyakinan"), L("Changed (ha)", "Berubah (ha)"),
            L("Changed to built-up (ha)", "Berubah jadi terbangun (ha)")]] +
          [[r["threshold"], _n(r["changed_ha"], lang, 0), _n(r["to_built_ha"], lang, 0)]
           for r in ch["threshold_sensitivity"]])
    table([[L("Class", "Kelas"), *[f"{q['label']} (p5-p95 ha)" for q in P]]] +
          [[name(k), *[" - ".join(_n(x, lang, 0) for x in (q["area_interval_ha"].get(k) or q["area_interval_ha"].get(int(k))))
                       for q in P]] for k in modelled])
    p(L("The p5-p95 range is model variability (spatial block-bootstrap ensemble of small forests on a pixel "
        "sample), NOT a confidence interval of true area.",
        "Rentang p5-p95 adalah variasi model (ensemble bootstrap blok spasial dari random forest kecil pada sampel "
        "piksel), BUKAN selang kepercayaan luas sebenarnya."))

    h(L("16. Limitations", "16. Keterbatasan ilmiah"))
    for en, id_ in LIMITATIONS:
        B.append(("li", L(en, id_)))

    h(L("17. References", "17. Referensi"))
    for r in ("Copernicus Sentinel-2 Level-2A, European Space Agency. https://dataspace.copernicus.eu",
              "Zanaga, D. et al. (2022). ESA WorldCover 10 m 2021 v200. https://doi.org/10.5281/zenodo.7254221",
              "Breiman, L. (2001). Random forests. Machine Learning 45, 5-32.",
              "Guo, C. et al. (2017). On calibration of modern neural networks. ICML.",
              "Olofsson, P. et al. (2014). Good practices for estimating area and assessing accuracy of land "
              "change. Remote Sensing of Environment 148, 42-57.",
              "OpenStreetMap contributors (ODbL). https://www.openstreetmap.org/copyright"):
        B.append(("li", r))

    h(L("18. Reproducibility", "18. Reproduksibilitas"))
    p(f"{m['software']}; {m['created']}; manifest.json (config, versions, scene IDs, SHA-256).")
    table([[L("Period", "Periode"), L("Scene IDs", "ID adegan")]] +
          [[q["label"], ", ".join(x["id"] for x in q["scenes"])] for q in P])
    return B


LIMITATIONS = [
    ("No independent reference data: accuracy-adjusted areas and confidence intervals cannot be computed.",
     "Tidak ada data referensi independen: luas terkoreksi akurasi dan selang kepercayaan tidak bisa dihitung."),
    ("Labels come from WorldCover 2021, whose own errors are inherited by the model.",
     "Label berasal dari WorldCover 2021; galat produk itu ikut terwarisi model."),
    ("The model is trained on 2021 only; applying it to other years adds temporal and atmospheric shift.",
     "Model hanya dilatih pada 2021; penerapan ke tahun lain menambah pergeseran temporal dan atmosfer."),
    ("Mixed 10 m pixels in kampung housing with tree canopy make built-up, trees and cropland easy to confuse.",
     "Piksel campuran 10 m pada permukiman kampung bertajuk pohon membuat terbangun, pohon, dan sawah mudah tertukar."),
    ("Fishponds are mapped as water; mangrove is merged into trees; shrub, grass and wetland are one class.",
     "Tambak dipetakan sebagai air; mangrove digabung ke pepohonan; semak, rumput, dan lahan basah satu kelas."),
    ("Built-up is a land-cover class, not building footprints or land use.",
     "Lahan terbangun adalah kelas tutupan lahan, bukan tapak bangunan atau penggunaan lahan."),
    ("Spatial registration between dates (about one pixel) can create false change along edges.",
     "Ketidaktepatan registrasi antartanggal (sekitar satu piksel) dapat memunculkan perubahan palsu di tepi objek."),
    ("Water extent depends on tides and reservoir levels on the acquisition dates.",
     "Luas air bergantung pada pasang surut dan muka waduk pada tanggal akuisisi."),
]


def _html(blocks) -> str:
    out = ["<!doctype html><meta charset='utf-8'><title>EARTH PULSE report</title><style>body{font:14px/1.6 system-ui;"
           "max-width:960px;margin:32px auto;padding:0 16px;color:#10202c}table{border-collapse:collapse;width:100%;"
           "margin:12px 0;font-size:12px}td,th{border:1px solid #cbd5e1;padding:4px 7px;text-align:left}"
           "th{background:#eef6fb}img{max-width:100%}.w{overflow-x:auto}</style>"]
    for b in blocks:
        e = html.escape
        if b[0] == "title":
            out.append(f"<h1>{e(b[1])}</h1>")
        elif b[0] == "h":
            out.append(f"<h2>{e(b[1])}</h2>")
        elif b[0] == "p":
            out.append(f"<p>{e(b[1])}</p>")
        elif b[0] == "li":
            out.append(f"<ul><li>{e(b[1])}</li></ul>")
        elif b[0] == "t":
            head, *rows = b[1]
            out.append("<div class='w'><table><tr>" + "".join(f"<th>{e(str(c))}</th>" for c in head) + "</tr>" +
                       "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in r) + "</tr>" for r in rows) +
                       "</table></div>")
        elif b[0] == "img":
            data = base64.b64encode(Path(b[1]).read_bytes()).decode()
            out.append(f"<figure><img alt='{e(b[2])}' src='data:image/png;base64,{data}'><figcaption>{e(b[2])}</figcaption></figure>")
    return "".join(out)


def _markdown(blocks, root: Path) -> str:
    out = []
    for b in blocks:
        if b[0] == "title":
            out.append(f"# {b[1]}")
        elif b[0] == "h":
            out.append(f"## {b[1]}")
        elif b[0] == "p":
            out.append(b[1])
        elif b[0] == "li":
            out.append(f"- {b[1]}")
        elif b[0] == "t":
            head, *rows = b[1]
            line = lambda r: "| " + " | ".join(str(c) for c in r) + " |"
            out.append("\n".join([line(head), line(["---"] * len(head)), *map(line, rows)]))
        elif b[0] == "img":
            out.append(f"![{b[2]}]({Path(b[1]).relative_to(root)})")
    return "\n\n".join(out) + "\n"


def _docx(blocks, path: Path):
    from docx import Document
    from docx.shared import Inches, Pt

    d = Document()
    d.styles["Normal"].font.size = Pt(10)
    for sec in d.sections:
        sec.left_margin = sec.right_margin = Inches(0.7)
    for b in blocks:
        if b[0] == "title":
            d.add_heading(b[1], 0)
        elif b[0] == "h":
            d.add_heading(b[1], 1)
        elif b[0] == "p":
            d.add_paragraph(b[1])
        elif b[0] == "li":
            d.add_paragraph(b[1], style="List Bullet")
        elif b[0] == "t":
            rows = b[1]
            tb = d.add_table(rows=len(rows), cols=len(rows[0]))
            tb.style = "Light Grid Accent 1"
            for i, r in enumerate(rows):
                for j, c in enumerate(r):
                    cell = tb.cell(i, j)
                    cell.text = str(c)
                    for run_ in cell.paragraphs[0].runs:
                        run_.font.size = Pt(7.5)
        elif b[0] == "img":
            d.add_picture(str(b[1]), width=Inches(6.8))
    d.save(path)


def _pdf(blocks, path: Path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Image as RImage
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    st = getSampleStyleSheet()
    cell = st["BodyText"].clone("cell", fontSize=6.5, leading=8)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36,
                            title="EARTH PULSE report")
    width = A4[0] - 72
    flow = []
    for b in blocks:
        e = html.escape
        if b[0] == "title":
            flow.append(Paragraph(e(b[1]), st["Title"]))
        elif b[0] == "h":
            flow.append(Paragraph(e(b[1]), st["Heading2"]))
        elif b[0] == "p":
            flow += [Paragraph(e(b[1]), st["BodyText"]), Spacer(1, 4)]
        elif b[0] == "li":
            flow.append(Paragraph(e(b[1]), st["Bullet"], bulletText="-"))
        elif b[0] == "t":
            rows = [[Paragraph(e(str(c)), cell) for c in r] for r in b[1]]
            n = len(b[1][0])
            widths = [70, width - 70] if n == 2 else [width / n] * n
            tb = Table(rows, colWidths=widths, repeatRows=1, splitInRow=1)
            tb.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef6fb"))]))
            flow += [tb, Spacer(1, 8)]
        elif b[0] == "img":
            im = Image.open(b[1])
            flow.append(RImage(str(b[1]), width=width, height=width * im.height / im.width))
    doc.build(flow)


def write_reports(s: dict, out: Path) -> None:
    rdir = out / "reports"
    rdir.mkdir(exist_ok=True)
    web, lay = out / "web", s["layers"]
    first, last = s["meta"]["periods"][0], s["meta"]["periods"][-1]
    for lang in ("id", "en"):
        legend = {v[lang]: v["color"] for v in s["classes"].values() if v["modelled"]}
        cover, chg = rdir / f"fig_landcover_{lang}.png", rdir / f"fig_change_{lang}.png"
        _figure(s, web, [(lay["periods"][first]["landcover"], first), (lay["periods"][last]["landcover"], last)],
                cover, legend)
        _figure(s, web, [(lay["change"]["candidate"], "Kandidat perubahan (kelas akhir)" if lang == "id" else "Candidate change (new class)"),
                         (lay["change"]["builtup_gain"], ("Terbangun persisten baru" if lang == "id" else "Persistent built-up gain")
                          if s["change"].get("persistence_applied", True) else
                          ("Kandidat terbangun baru" if lang == "id" else "Candidate built-up gain"))],
                chg, legend)
        blocks = build_blocks(s, lang, {"cover": cover, "change": chg})
        (rdir / f"report_{lang}.html").write_text(_html(blocks), encoding="utf-8")
        (rdir / f"report_{lang}.md").write_text(_markdown(blocks, rdir), encoding="utf-8")
        _docx(blocks, rdir / f"report_{lang}.docx")
        _pdf(blocks, rdir / f"report_{lang}.pdf")
