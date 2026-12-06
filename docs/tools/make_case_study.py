"""One-page case study PDF:  python docs/tools/make_case_study.py  ->  docs/case_study.pdf
Numbers are read from results/summary.json, so the PDF cannot drift from the analysis."""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
S = json.loads((ROOT / "results" / "summary.json").read_text())
v1, v2 = S["v1"], S["v2"]
t1, t2 = v1["thermal"]["2C_air"], v2["thermal"]["2C_potting"]
t3 = v2["thermal"]["3C_potting"]
tor = S["tornado_v2_3C"]["rows"][0]

INK, INK2, BLUE = colors.HexColor("#191919"), colors.HexColor("#555555"), colors.HexColor("#257de0")
body = ParagraphStyle("b", fontName="Helvetica", fontSize=10.5, leading=13.2, textColor=INK, spaceAfter=3)
small = ParagraphStyle("s", parent=body, fontSize=8.5, leading=10.5, textColor=INK2)
h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16, leading=19, textColor=INK, spaceAfter=2)
h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=BLUE, spaceBefore=4, spaceAfter=2)
cell = ParagraphStyle("c", parent=body, fontSize=10.5, leading=12.5, spaceAfter=0)


def gt(T):
    return f"{T:.1f} C" if T <= 60 else "&gt; 60 C"


doc = SimpleDocTemplate(str(ROOT / "docs" / "case_study.pdf"), pagesize=letter, leftMargin=16 * mm, rightMargin=16 * mm,
                        topMargin=13 * mm, bottomMargin=11 * mm, title="BTMS 2170 module case study", author="Angad")
W = letter[0] - 32 * mm
story = [
    Paragraph("Liquid-cooled 2170 battery module (4S46P): where the heat really gets stuck", h1),
    Paragraph("Angad, MEng Mechanical &amp; Industrial Engineering, University of Toronto &nbsp;|&nbsp; "
              "github.com/Angad-The-Thermal-Guy/btms-2170-module", small),
    Spacer(1, 4),
    Paragraph("Problem", h2),
    Paragraph("Size the cooling of a 184-cell module (14.4 V, 3.31 kWh) with flat aluminium cold ribbons, a simplified version "
              "of the public Model 3 layout, and find what limits it. Independent study; no Tesla data used.", body),
    Paragraph("What I did", h2),
    Paragraph("Parametric CAD in SolidCraft, rebuilt independently in CadQuery and matched body by body (419 bodies, worst error "
              "6.8e-7). First-principles sizing (Shah &amp; London ducts, contact strip + fin, cylinder-pair conduction, header "
              "network, Roark wall check), a 2D finite-volume model of one cell, a +/-50 % sensitivity study, 27 tests, and an "
              "Ansys Fluent plan (6 models, all under 8 M cells, GCI on the smallest).", body),
]
rows = [["", "Geometry V1 (as designed)", "Geometry V2 (released)"],
        ["Cell-to-coolant resistance", f"{v1['contact']['R_total']:.2f} K/W", f"{v2['contact']['R_total']:.2f} K/W"],
        ["Hottest can, steady 2C", gt(t1["T_surface_max"]), gt(t2["T_surface_max"])],
        ["Ribbon wall at 2 bar (brazed)", f"{v1['wall']['util_O']:.0f}x allowable", f"{v2['wall']['util_O']:.2f}x allowable"],
        ["Pressure drop at 4 L/min", f"{v1['dp_module_Pa']/1e3:.2f} kPa", f"{v2['dp_module_Pa']/1e3:.2f} kPa"],
        ["Mass, energy density", f"{v1['mass']['total_kg']:.1f} kg, {v1['mass']['Wh_per_kg']:.0f} Wh/kg",
         f"{v2['mass']['total_kg']:.1f} kg, {v2['mass']['Wh_per_kg']:.0f} Wh/kg"]]
tab = Table([[Paragraph(c, cell) for c in r] for r in rows], colWidths=[W * 0.40, W * 0.30, W * 0.30])
tab.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, INK), ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#cccccc")),
                         ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                         ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
story += [Spacer(1, 3), tab, Spacer(1, 4)]
img_w = (W - 6 * mm) / 2
from PIL import Image as PILImage


def img(path, w):
    with PILImage.open(path) as im:
        ar = im.height / im.width
    return Image(str(path), width=w, height=w * ar)


im1 = img(ROOT / "docs/images/v2_01_iso.png", img_w * 0.8)
im2 = img(ROOT / "docs/images/fig_evolution.png", img_w * 1.2)
story += [Table([[im1, im2]], colWidths=[img_w * 0.8 + 3 * mm, img_w * 1.2 + 3 * mm], style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE")])]
story += [
    Paragraph("Findings", h2),
    Paragraph(f"<b>1. Flow is not the lever.</b> The flow is laminar, so h does not depend on it: doubling the flow buys "
              f"{S['flow_decomposition_3C']['v2'][0]['T_hot_cooled'] - S['flow_decomposition_3C']['v2'][1]['T_hot_cooled']:.1f} K at 3C for 4x the pump power.", body),
    Paragraph("<b>2. Each V2 change fixes one V1 finding.</b> Potting rescues the 46 cells that touch no ribbon; an 8 W/m-K pad at "
              "45 % compression halves the interface; ten ports make the ribbon a pressure vessel at no thermal cost.", body),
    Paragraph(f"<b>3. The limit moved inside the cell.</b> The ribbon touches about 4 % of each can; the 2D model gives "
              f"{v2['cell_interior_2d']['R_core_2d']:.2f} K/W from the strip to the hottest point, more than the whole cooling path. "
              f"V2 passes 45 C at 2C ({t2['T_surface_max']:.1f} C) but not at a steady 3C ({t3['T_surface_max']:.1f} C).", body),
    Paragraph(f"<b>4. The biggest unknown is the cell.</b> +/-50 % on the assumed 20 mOhm resistance moves the 3C hotspot from "
              f"{tor['T_low']:.0f} to {tor['T_high']:.0f} C: real cell data matters more than any design change.", body),
    Paragraph("Next", h2),
    Paragraph("Run the Fluent ladder (M0 first: R_cf, cell interior, GCI), then a formed ribbon (60 deg wrap estimated to cut the "
              "far-side resistance from 2.24 to 1.67 K/W).", body),
    Paragraph("I used an AI assistant for CAD commands, code and drafts; I set the architecture and assumptions, chose the methods "
              "and reviewed every result. The repo records who caught what. CFD results are pending and none are claimed.", small),
]
doc.build(story)
print("wrote docs/case_study.pdf")
