"""Generate 8 synthetic Hillrom-format quote PDFs for QA agent demo corpus.

Each PDF matches the layout of the real CHRISTUS quote (QWAQ22453):
  - Cover page with Hillrom branding, project name, company description, contact info
  - Disclaimer page (Preliminary Quote notice)
  - Pricing Summary page (category totals + group breakdown)
  - Line-item detail pages per group
  - Final totals page

Pricing uses the same real Hillrom part numbers with deliberate, realistic variations
across customers and over time — designed for a QA agent to detect anomalies.
"""

import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, ListFlowable, ListItem
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "quotes")

# ---------------------------------------------------------------------------
# Hillrom branding constants
# ---------------------------------------------------------------------------
HILLROM_BLUE = colors.HexColor("#003366")
HILLROM_GRAY = colors.HexColor("#666666")
LIGHT_GRAY = colors.HexColor("#F0F0F0")
HEADER_BG = colors.HexColor("#003366")

COMPANY_DESC = (
    "Hillrom provides safe effective products and services of the highest "
    "possible quality on a timely basis that meet or exceed the requirements "
    "and expectations of its customers and patients, and that are in "
    "compliance with applicable international, federal, state, and local "
    "regulations. Our unique market position allows for integration of our "
    "products, providing enhanced customer value. Since the inception of "
    "Hillrom, our sole focus has been on the healthcare industry. All of our "
    "6,700+ nationwide Hillrom associates make vital contributions to patients "
    "and caregivers worldwide by developing and delivering innovative solutions "
    "that improve the quality and dignity of patient care through a customized "
    "combination of people, products, and services."
)

PORTFOLIO_ITEMS = [
    "Care Communications (nurse call, device connectivity)",
    "Patient Support Systems (frames, surfaces, stretchers)",
    "Architectural Products (surgical columns, lighting)",
    "Healthcare Furniture (recliners, sleepers, seating, cabinets and overbed tables)",
    "Patient Handling Solutions (lifts, accessories)",
    "Medical Equipment Rentals",
    "Clinical Programs and Services",
]

WEBSITE_TEXT = (
    "To explore our complete portfolio, please visit our website: "
    "<b>www.hillrom.com</b>"
)

FINANCING_TEXT = (
    "FINANCING OPTIONS NOW AVAILABLE, please contact your Hillrom "
    "sales representative for more information."
)

CONTACT_INFO = (
    "Morgana Meader RN, MSN, CEN\n"
    "Care Communications Account Executive\n"
    "Care & Connectivity Solutions Division\n"
    "Baxter Healthcare Corporation\n"
    "1225 Crescent Green Drive / Cary, NC 27518\n"
    "M +1.303.241.8431  Technical Support +1.800.445.3720\n"
    "morgana_meader@baxter.com"
)

PRELIMINARY_DISCLAIMER_LINES = [
    "This Preliminary Quote does not include:",
    "Prevailing Wages",
    "",
    "Purchase Orders can not be issued against this Preliminary Quote.",
    "No walkthrough has been performed and the cost is subject to changes "
    "with additional information.",
]


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
def get_styles():
    ss = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "QuoteTitle", parent=ss["Heading1"],
            fontSize=16, textColor=HILLROM_BLUE, spaceAfter=6,
            fontName="Helvetica-Bold",
        ),
        "subtitle": ParagraphStyle(
            "QuoteSubtitle", parent=ss["Heading2"],
            fontSize=12, textColor=HILLROM_BLUE, spaceAfter=4,
            fontName="Helvetica-Bold",
        ),
        "body": ParagraphStyle(
            "QuoteBody", parent=ss["Normal"],
            fontSize=9, leading=12, textColor=colors.black,
        ),
        "body_small": ParagraphStyle(
            "QuoteBodySmall", parent=ss["Normal"],
            fontSize=8, leading=10, textColor=HILLROM_GRAY,
        ),
        "header_white": ParagraphStyle(
            "HeaderWhite", parent=ss["Normal"],
            fontSize=9, textColor=colors.white, fontName="Helvetica-Bold",
        ),
        "right": ParagraphStyle(
            "RightAlign", parent=ss["Normal"],
            fontSize=9, alignment=TA_RIGHT,
        ),
        "center": ParagraphStyle(
            "CenterAlign", parent=ss["Normal"],
            fontSize=9, alignment=TA_CENTER,
        ),
        "bold": ParagraphStyle(
            "Bold", parent=ss["Normal"],
            fontSize=9, fontName="Helvetica-Bold",
        ),
        "disclaimer": ParagraphStyle(
            "Disclaimer", parent=ss["Normal"],
            fontSize=10, textColor=colors.red, fontName="Helvetica-BoldOblique",
            spaceAfter=12,
        ),
        "grand_total": ParagraphStyle(
            "GrandTotal", parent=ss["Normal"],
            fontSize=12, fontName="Helvetica-Bold", textColor=HILLROM_BLUE,
        ),
    }
    return styles


# ---------------------------------------------------------------------------
# PDF builder helpers
# ---------------------------------------------------------------------------

def _fmt(val):
    """Format a number as currency."""
    return f"${val:,.2f}"


def _build_header_table(q, styles):
    """Hillrom logo line + quote metadata table."""
    data = [
        ["Account Number", str(q["account_number"])],
        ["Quote Number", q["quote_number"]],
        ["Quote Date", q["quote_date"]],
        ["Expiration Date", q["expiration_date"]],
        ["Prepared By", q["prepared_by"]],
    ]
    t = Table(data, colWidths=[2 * inch, 2.5 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_GRAY),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, HILLROM_GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _build_sold_to_and_meta(q, styles):
    """Combined sold-to address and quote metadata at page top.
    Matches original: Sold To block on left, key-value meta table on right."""
    addr_parts = ["<b>Sold To:</b>"]
    if q.get('fka'):
        addr_parts.append(q['fka'])
    addr_parts.extend([q['customer_name'], q['address_line1'], q['address_line2']])
    sold_to_para = Paragraph("<br/>".join(addr_parts), styles["body"])

    meta_data = [
        ["Quote Number:", q["quote_number"]],
        ["Quote Date:", q["quote_date"]],
        ["JDE Number:", q["account_number"]],
    ]
    meta_tbl = Table(meta_data, colWidths=[1.2 * inch, 1.5 * inch])
    meta_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))

    layout = Table(
        [[sold_to_para, meta_tbl]],
        colWidths=[4.0 * inch, 3.0 * inch]
    )
    layout.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return layout


def _build_pricing_summary(q, styles):
    """Category totals table."""
    cats = q["category_totals"]
    data = [
        [Paragraph("<b>Quote Category Totals</b>", styles["body"]), ""],
    ]
    for cat_name, cat_val in cats.items():
        data.append([cat_name, _fmt(cat_val)])

    t = Table(data, colWidths=[4 * inch, 2 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HILLROM_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, HILLROM_GRAY),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _build_group_summary(q, styles):
    """Group breakdown table."""
    header = [
        Paragraph("<b>Group<br/>Code</b>", styles["header_white"]),
        Paragraph("<b>GroupTotals</b>", styles["header_white"]),
        Paragraph("<b>Group<br/>Description</b>", styles["header_white"]),
        Paragraph("<b>Category<br/>Categories</b>", styles["header_white"]),
        Paragraph("<b>SalesTax</b>", styles["header_white"]),
    ]
    data = [header]

    for gi, grp in enumerate(q["groups"]):
        code = f"A{gi + 1}"
        data.append([code, _fmt(grp["subtotal"]), grp["name"], "", ""])
        for cat_name, cat_val in grp["category_breakdown"].items():
            data.append(["", "", "", cat_name, _fmt(cat_val)])

    t = Table(data, colWidths=[0.7 * inch, 1.2 * inch, 2.2 * inch, 1.8 * inch, 1.1 * inch])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HILLROM_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, HILLROM_GRAY),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ALIGN", (4, 0), (4, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    # Bold the group header rows
    row = 1
    for grp in q["groups"]:
        style_cmds.append(("FONTNAME", (0, row), (2, row), "Helvetica-Bold"))
        style_cmds.append(("BACKGROUND", (0, row), (-1, row), LIGHT_GRAY))
        row += 1 + len(grp["category_breakdown"])

    t.setStyle(TableStyle(style_cmds))
    return t


def _build_line_items_table(grp, styles):
    """Line items table for one group."""
    header = [
        Paragraph("<b>Qty</b>", styles["header_white"]),
        Paragraph("<b>Part Number</b>", styles["header_white"]),
        Paragraph("<b>Description</b>", styles["header_white"]),
        Paragraph("<b>Unit</b>", styles["header_white"]),
        Paragraph("<b>Extended</b>", styles["header_white"]),
    ]
    data = [header]

    # Group header row
    data.append(["", "Group", Paragraph(f"<b>{grp['name']}</b>", styles["bold"]), "", ""])

    for item in grp["items"]:
        ext = item["qty"] * item["unit_price"]
        data.append([
            str(item["qty"]),
            item["part_number"],
            item["description"],
            _fmt(item["unit_price"]),
            _fmt(ext),
        ])

    # Subtotal row
    data.append(["", "", Paragraph("<b>SubTotal</b>", styles["bold"]), "", _fmt(grp["subtotal"])])

    t = Table(data, colWidths=[0.5 * inch, 1.4 * inch, 2.8 * inch, 1.0 * inch, 1.2 * inch])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HILLROM_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, HILLROM_GRAY),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (3, 0), (4, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        # Group header row
        ("BACKGROUND", (0, 1), (-1, 1), LIGHT_GRAY),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        # Subtotal row
        ("BACKGROUND", (0, -1), (-1, -1), LIGHT_GRAY),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]
    t.setStyle(TableStyle(style_cmds))
    return t


# ---------------------------------------------------------------------------
# Main PDF builder
# ---------------------------------------------------------------------------

def _page_footer(canvas, doc):
    """Draw 'Preliminary Quote' footer and page number on every page."""
    canvas.saveState()
    page_num = canvas.getPageNumber()
    # Page number centered
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(HILLROM_GRAY)
    canvas.drawCentredString(letter[0] / 2, 0.4 * inch, str(page_num))
    # "Preliminary Quote" right-aligned
    canvas.setFont("Helvetica-Oblique", 8)
    canvas.drawRightString(letter[0] - 0.6 * inch, 0.4 * inch, "Preliminary Quote")
    canvas.restoreState()


def build_quote_pdf(q, output_path):
    """Build a complete Hillrom-style quote PDF."""
    styles = get_styles()
    doc = SimpleDocTemplate(
        output_path, pagesize=letter,
        leftMargin=0.6 * inch, rightMargin=0.6 * inch,
        topMargin=0.6 * inch, bottomMargin=0.7 * inch,
    )
    story = []

    # ---- PAGE 1: COVER ----
    # Project name header
    story.append(Paragraph("Project Name:", styles["body"]))
    story.append(Paragraph(q["project_name"], styles["subtitle"]))
    story.append(Spacer(1, 8))

    # Company description
    story.append(Paragraph(COMPANY_DESC, styles["body_small"]))
    story.append(Spacer(1, 8))

    # Portfolio as bulleted list (matches original)
    story.append(Paragraph("Our portfolio includes:", styles["body_small"]))
    bullet_items = []
    for item_text in PORTFOLIO_ITEMS:
        bullet_items.append(
            ListItem(Paragraph(item_text, styles["body_small"]), leftIndent=18)
        )
    story.append(ListFlowable(bullet_items, bulletType='bullet', bulletFontSize=6, leftIndent=12))
    story.append(Spacer(1, 6))

    # Website + financing (matches original)
    story.append(Paragraph(WEBSITE_TEXT, styles["body_small"]))
    story.append(Paragraph(FINANCING_TEXT, styles["body_small"]))
    story.append(Spacer(1, 12))

    # Contact info on left, address + header table on right
    contact_para = Paragraph(
        CONTACT_INFO.replace("\n", "<br/>"), styles["body_small"]
    )
    # Build address block
    addr_parts = []
    if q.get('fka'):
        addr_parts.append(q['fka'])
    addr_parts.extend([q['customer_name'], q['address_line1'], q['address_line2']])
    addr_para = Paragraph("<br/>".join(addr_parts), styles["body"])

    header_tbl = _build_header_table(q, styles)

    # Two-column layout: contact left, quote-meta + address right
    right_content = [
        [header_tbl],
        [Spacer(1, 6)],
        [addr_para],
    ]
    right_tbl = Table(right_content, colWidths=[4.5 * inch])
    right_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))

    layout = Table(
        [[contact_para, right_tbl]],
        colWidths=[3.0 * inch, 4.2 * inch]
    )
    layout.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(layout)

    # ---- PAGE 2: DISCLAIMER ----
    story.append(PageBreak())
    story.append(Paragraph(q["project_name"], styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=HILLROM_BLUE))
    story.append(Spacer(1, 16))
    for line in PRELIMINARY_DISCLAIMER_LINES:
        if line:
            story.append(Paragraph(line, styles["disclaimer"]))
        else:
            story.append(Spacer(1, 8))
    story.append(Spacer(1, 20))

    # ---- PAGE 3: PRICING SUMMARY ----
    story.append(PageBreak())
    story.append(_build_sold_to_and_meta(q, styles))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Purchase Orders can not be issued against this Preliminary Quote.",
        styles["disclaimer"]
    ))
    story.append(Spacer(1, 8))

    # Pricing Summary heading + Grand total
    story.append(Paragraph("<b>Pricing Summary</b>", styles["subtitle"]))
    gt_data = [["Quote Grand Total", _fmt(q['grand_total'])]]
    gt_tbl = Table(gt_data, colWidths=[4 * inch, 2 * inch])
    gt_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("TEXTCOLOR", (0, 0), (-1, -1), HILLROM_BLUE),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, 0), 1, HILLROM_BLUE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(gt_tbl)
    story.append(Spacer(1, 10))

    # Category totals
    story.append(_build_pricing_summary(q, styles))
    story.append(Spacer(1, 14))

    # Group breakdown
    story.append(_build_group_summary(q, styles))

    # ---- PAGES 4+: LINE ITEM DETAIL PER GROUP ----
    for grp in q["groups"]:
        story.append(PageBreak())
        story.append(_build_sold_to_and_meta(q, styles))
        story.append(Spacer(1, 10))
        story.append(_build_line_items_table(grp, styles))

    # ---- FINAL PAGE: TOTALS ----
    story.append(Spacer(1, 20))
    totals_data = [
        ["Total Tax", "$0.00"],
        ["Quote Grand Total", _fmt(q['grand_total'])],
    ]
    tt = Table(totals_data, colWidths=[4 * inch, 2 * inch])
    tt.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, 0), (-1, 0), 1, HILLROM_BLUE),
        ("LINEBELOW", (0, -1), (-1, -1), 2, HILLROM_BLUE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tt)
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "* Unless noted otherwise, taxes are NOT included in the quote price.",
        styles["body_small"]
    ))

    doc.build(story, onFirstPage=_page_footer, onLaterPages=_page_footer)
    print(f"  Created: {output_path}")


# ---------------------------------------------------------------------------
# Helper to compute totals from line items
# ---------------------------------------------------------------------------

def _compute_group(name, items, category_map):
    """Build a group dict with subtotal and category breakdown computed from items.
    category_map: dict mapping part_number -> category name
    """
    subtotal = sum(i["qty"] * i["unit_price"] for i in items)
    cats = {}
    for i in items:
        cat = category_map.get(i["part_number"], "Services(SV)")
        cats[cat] = cats.get(cat, 0) + i["qty"] * i["unit_price"]
    return {
        "name": name,
        "items": items,
        "subtotal": round(subtotal, 2),
        "category_breakdown": {k: round(v, 2) for k, v in cats.items()},
    }


def _compute_quote(q_partial):
    """Compute grand_total and category_totals from groups."""
    grand = sum(g["subtotal"] for g in q_partial["groups"])
    cat_totals = {}
    for g in q_partial["groups"]:
        for cat, val in g["category_breakdown"].items():
            cat_totals[cat] = cat_totals.get(cat, 0) + val
    q_partial["grand_total"] = round(grand, 2)
    q_partial["category_totals"] = {k: round(v, 2) for k, v in cat_totals.items()}
    return q_partial


# ---------------------------------------------------------------------------
# Category mapping for Hillrom part numbers
# ---------------------------------------------------------------------------
CAT = {
    "P0100HPL1D00": "Hardware(HW)",
    "P0700HPL1B00": "Hardware(HW)",
    "P0101HPL1A00": "Hardware(HW)",
    "P2549A03": "Hardware(HW)",
    "P0600HPL1B00": "Hardware(HW)",
    "P0300HPL1C00": "Hardware(HW)",
    "P0301HPL1B00": "Hardware(HW)",
    "P2536A0701": "Hardware(HW)",
    "P2537C0101": "Hardware(HW)",
    "P2519NNC3B24": "Hardware(HW)",
    "P2519NNCFA00": "Hardware(HW)",
    "P2521B02": "Hardware(HW)",
    "P25HPL006": "Software(SW)",
    "P2570IMPLSERV": "Services(SV)",
    "P2570PMSERVICE": "Services(SV)",
    "P25NNC411-HRLY": "Clinical Consulting(CC)",
    "RPLMAPSM": "Services(SV)",
    "P0700HPLSM": "Software Maintenance(SM)",
    "P2570A0003": "Services(SV)",
    "P25PRJCONT1": "Contingency(CT)",
    # Nurse call part numbers
    "P2500NNC3A00": "Hardware(HW)",
    "P2500NNC4A00": "Hardware(HW)",
    "P2500NNC5B00": "Hardware(HW)",
    "P2501NNC1A00": "Hardware(HW)",
    "P2502NNC1A00": "Hardware(HW)",
    "P2503NNC1B00": "Hardware(HW)",
    "P2510NNC1A00": "Hardware(HW)",
    "P25NNC003": "Software(SW)",
    "P25NNC004": "Software(SW)",
    "P25NNC005": "Software(SW)",
    "P25NNCSM01": "Software Maintenance(SM)",
    # Architectural / surgical
    "P3100TRU1A00": "Hardware(HW)",
    "P3101TRU1B00": "Hardware(HW)",
    "P3200LED1A00": "Hardware(HW)",
    "P3201LED1B00": "Hardware(HW)",
    "P3300GAS1A00": "Hardware(HW)",
    "P31TRUSW01": "Software(SW)",
    "P31TRUSM01": "Software Maintenance(SM)",
}


# =========================================================================
# QUOTE DEFINITIONS — 8 synthetic quotes
# =========================================================================

def define_quotes():
    quotes = []

    # ------------------------------------------------------------------
    # Q2: CHRISTUS Southern NM — Nurse Call Upgrade ICU & PCU
    # ------------------------------------------------------------------
    q2_icu = _compute_group("ICU NURSE CALL UPGRADE", [
        {"qty": 32, "part_number": "P2500NNC3A00", "description": "NURSE CALL STATION, PILLOW SPEAKER", "unit_price": 142.00},
        {"qty": 32, "part_number": "P2500NNC4A00", "description": "NURSE CALL PATIENT STATION", "unit_price": 285.00},
        {"qty": 8,  "part_number": "P2501NNC1A00", "description": "NURSE CALL STAFF STATION", "unit_price": 465.00},
        {"qty": 4,  "part_number": "P2502NNC1A00", "description": "NURSE CALL MASTER STATION", "unit_price": 1285.00},
        {"qty": 2,  "part_number": "P2503NNC1B00", "description": "NURSE CALL DOME LIGHT", "unit_price": 178.00},
        {"qty": 2,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 728.00},
        {"qty": 1,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1775.82},
        {"qty": 1,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 720.27},
        {"qty": 32, "part_number": "P25NNC003",    "description": "NURSE CALL SW LICENSE PER BED", "unit_price": 195.00},
        {"qty": 12, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 208.58},
        {"qty": 2,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 304.00},
        {"qty": 4,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 405.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 28500.00},
        {"qty": 1,  "part_number": "P25NNCSM01",   "description": "NURSE CALL SMA", "unit_price": 2840.00},
    ], CAT)

    q2_pcu = _compute_group("PCU NURSE CALL UPGRADE", [
        {"qty": 24, "part_number": "P2500NNC3A00", "description": "NURSE CALL STATION, PILLOW SPEAKER", "unit_price": 142.00},
        {"qty": 24, "part_number": "P2500NNC4A00", "description": "NURSE CALL PATIENT STATION", "unit_price": 285.00},
        {"qty": 6,  "part_number": "P2501NNC1A00", "description": "NURSE CALL STAFF STATION", "unit_price": 465.00},
        {"qty": 2,  "part_number": "P2502NNC1A00", "description": "NURSE CALL MASTER STATION", "unit_price": 1285.00},
        {"qty": 2,  "part_number": "P2503NNC1B00", "description": "NURSE CALL DOME LIGHT", "unit_price": 178.00},
        {"qty": 2,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 728.00},
        {"qty": 24, "part_number": "P25NNC003",    "description": "NURSE CALL SW LICENSE PER BED", "unit_price": 195.00},
        {"qty": 10, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 208.58},
        {"qty": 2,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 304.00},
        {"qty": 3,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 405.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 21200.00},
        {"qty": 1,  "part_number": "P25NNCSM01",   "description": "NURSE CALL SMA", "unit_price": 2180.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22510",
        "quote_date": "9/15/2025",
        "expiration_date": "12/15/2025",
        "prepared_by": "Jack Arnold",
        "account_number": "601297",
        "customer_name": "CHRISTUS SOUTHERN NEW MEXICO",
        "fka": "FKA GERALD CHAMPION RMC",
        "address_line1": "2669 N SCENIC DR",
        "address_line2": "ALAMOGORDO, NM 88310-8700",
        "project_name": "NURSE CALL UPGRADE FOR ICU & PCU",
        "groups": [q2_icu, q2_pcu],
    }))

    # ------------------------------------------------------------------
    # Q3: CHRISTUS Southern NM — Patient Monitoring ED
    # ------------------------------------------------------------------
    q3_ed = _compute_group("EMERGENCY DEPARTMENT", [
        {"qty": 45, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 84.00},
        {"qty": 2,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 256.00},
        {"qty": 45, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 33.00},
        {"qty": 2,  "part_number": "P2549A03",     "description": "ENCLOSURE, ROOM BOX, ASSY", "unit_price": 49.84},
        {"qty": 2,  "part_number": "P0600HPL1B00", "description": "Staff Tag Charging Station Table", "unit_price": 185.00},
        {"qty": 40, "part_number": "P0300HPL1C00", "description": "Staff Tag (Ships in packages of 10)", "unit_price": 69.00},
        {"qty": 40, "part_number": "P0301HPL1B00", "description": "Staff Tag Clip (Ships in packages of 10)", "unit_price": 7.00},
        {"qty": 2,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 728.00},
        {"qty": 1,  "part_number": "P2537C0101",   "description": "RJ45 PLUG, 100 PACK, CAT6 & 5E", "unit_price": 29.55},
        {"qty": 1,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1775.82},
        {"qty": 1,  "part_number": "P2519NNCFA00", "description": "FIBER OPTIC SFF GBIC", "unit_price": 84.46},
        {"qty": 1,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 720.27},
        {"qty": 22, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 219.00},
        {"qty": 15, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 208.58},
        {"qty": 2,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 304.00},
        {"qty": 5,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 405.00},
        {"qty": 1,  "part_number": "RPLMAPSM",     "description": "HPL Locating Map", "unit_price": 7000.00},
        {"qty": 1,  "part_number": "P0700HPLSM",   "description": "HPL SMA", "unit_price": 1540.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 32750.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22587",
        "quote_date": "10/05/2025",
        "expiration_date": "1/05/2026",
        "prepared_by": "Jack Arnold",
        "account_number": "601297",
        "customer_name": "CHRISTUS SOUTHERN NEW MEXICO",
        "fka": "FKA GERALD CHAMPION RMC",
        "address_line1": "2669 N SCENIC DR",
        "address_line2": "ALAMOGORDO, NM 88310-8700",
        "project_name": "PRECISION LOCATING FOR EMERGENCY DEPARTMENT",
        "groups": [q3_ed],
    }))

    # ------------------------------------------------------------------
    # Q4: Banner — Precision Locating OR & PACU
    # ------------------------------------------------------------------
    q4_or = _compute_group("OPERATING ROOMS", [
        {"qty": 48, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 79.00},
        {"qty": 3,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 248.00},
        {"qty": 48, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 31.00},
        {"qty": 3,  "part_number": "P2549A03",     "description": "ENCLOSURE, ROOM BOX, ASSY", "unit_price": 49.84},
        {"qty": 3,  "part_number": "P0600HPL1B00", "description": "Staff Tag Charging Station Table", "unit_price": 175.00},
        {"qty": 60, "part_number": "P0300HPL1C00", "description": "Staff Tag (Ships in packages of 10)", "unit_price": 65.00},
        {"qty": 60, "part_number": "P0301HPL1B00", "description": "Staff Tag Clip (Ships in packages of 10)", "unit_price": 7.00},
        {"qty": 4,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 728.00},
        {"qty": 2,  "part_number": "P2537C0101",   "description": "RJ45 PLUG, 100 PACK, CAT6 & 5E", "unit_price": 29.55},
        {"qty": 2,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1775.82},
        {"qty": 2,  "part_number": "P2519NNCFA00", "description": "FIBER OPTIC SFF GBIC", "unit_price": 84.46},
        {"qty": 1,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 720.27},
        {"qty": 24, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 215.00},
        {"qty": 18, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 195.00},
        {"qty": 3,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 295.00},
        {"qty": 5,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 395.00},
        {"qty": 1,  "part_number": "RPLMAPSM",     "description": "HPL Locating Map", "unit_price": 7000.00},
        {"qty": 1,  "part_number": "P0700HPLSM",   "description": "HPL SMA", "unit_price": 2250.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 38500.00},
    ], CAT)

    q4_pacu = _compute_group("PACU", [
        {"qty": 28, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 79.00},
        {"qty": 1,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 248.00},
        {"qty": 28, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 31.00},
        {"qty": 1,  "part_number": "P2549A03",     "description": "ENCLOSURE, ROOM BOX, ASSY", "unit_price": 49.84},
        {"qty": 14, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 215.00},
        {"qty": 8,  "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 195.00},
        {"qty": 1,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 295.00},
        {"qty": 3,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 395.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 18200.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22601",
        "quote_date": "7/12/2025",
        "expiration_date": "10/12/2025",
        "prepared_by": "Sarah Mitchell",
        "account_number": "504812",
        "customer_name": "BANNER UNIVERSITY MEDICAL CENTER TUCSON",
        "fka": "",
        "address_line1": "1501 N CAMPBELL AVE",
        "address_line2": "TUCSON, AZ 85724-5128",
        "project_name": "PRECISION LOCATING FOR OR & PACU",
        "groups": [q4_or, q4_pacu],
    }))

    # ------------------------------------------------------------------
    # Q5: Banner — Nurse Call Replacement Med-Surg Tower
    # ------------------------------------------------------------------
    q5_ms = _compute_group("MED-SURG TOWER NURSE CALL", [
        {"qty": 96, "part_number": "P2500NNC3A00", "description": "NURSE CALL STATION, PILLOW SPEAKER", "unit_price": 138.00},
        {"qty": 96, "part_number": "P2500NNC4A00", "description": "NURSE CALL PATIENT STATION", "unit_price": 278.00},
        {"qty": 24, "part_number": "P2501NNC1A00", "description": "NURSE CALL STAFF STATION", "unit_price": 455.00},
        {"qty": 8,  "part_number": "P2502NNC1A00", "description": "NURSE CALL MASTER STATION", "unit_price": 1260.00},
        {"qty": 8,  "part_number": "P2503NNC1B00", "description": "NURSE CALL DOME LIGHT", "unit_price": 172.00},
        {"qty": 6,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 728.00},
        {"qty": 3,  "part_number": "P2537C0101",   "description": "RJ45 PLUG, 100 PACK, CAT6 & 5E", "unit_price": 29.55},
        {"qty": 2,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1775.82},
        {"qty": 2,  "part_number": "P2519NNCFA00", "description": "FIBER OPTIC SFF GBIC", "unit_price": 84.46},
        {"qty": 2,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 720.27},
        {"qty": 96, "part_number": "P25NNC003",    "description": "NURSE CALL SW LICENSE PER BED", "unit_price": 185.00},
        {"qty": 30, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 195.00},
        {"qty": 4,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 295.00},
        {"qty": 10, "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 395.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 62000.00},
        {"qty": 1,  "part_number": "P25NNCSM01",   "description": "NURSE CALL SMA", "unit_price": 5480.00},
    ], CAT)

    q5_cont = _compute_group("PROJECT CONTINGENCY", [
        {"qty": 1, "part_number": "P25PRJCONT1", "description": "PROJECT CONTINGENCY - UNBILLED", "unit_price": 35000.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22634",
        "quote_date": "8/02/2025",
        "expiration_date": "11/02/2025",
        "prepared_by": "Sarah Mitchell",
        "account_number": "504812",
        "customer_name": "BANNER UNIVERSITY MEDICAL CENTER TUCSON",
        "fka": "",
        "address_line1": "1501 N CAMPBELL AVE",
        "address_line2": "TUCSON, AZ 85724-5128",
        "project_name": "NURSE CALL REPLACEMENT — MED-SURG TOWER",
        "groups": [q5_ms, q5_cont],
    }))

    # ------------------------------------------------------------------
    # Q6: Banner — Care Communications L&D
    # ------------------------------------------------------------------
    q6_ld = _compute_group("LABOR & DELIVERY", [
        {"qty": 20, "part_number": "P2500NNC3A00", "description": "NURSE CALL STATION, PILLOW SPEAKER", "unit_price": 138.00},
        {"qty": 20, "part_number": "P2500NNC4A00", "description": "NURSE CALL PATIENT STATION", "unit_price": 278.00},
        {"qty": 5,  "part_number": "P2501NNC1A00", "description": "NURSE CALL STAFF STATION", "unit_price": 455.00},
        {"qty": 2,  "part_number": "P2502NNC1A00", "description": "NURSE CALL MASTER STATION", "unit_price": 1260.00},
        {"qty": 20, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 79.00},
        {"qty": 1,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 248.00},
        {"qty": 20, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 31.00},
        {"qty": 20, "part_number": "P0300HPL1C00", "description": "Staff Tag (Ships in packages of 10)", "unit_price": 65.00},
        {"qty": 20, "part_number": "P0301HPL1B00", "description": "Staff Tag Clip (Ships in packages of 10)", "unit_price": 7.00},
        {"qty": 2,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 728.00},
        {"qty": 1,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1775.82},
        {"qty": 1,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 720.27},
        {"qty": 10, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 215.00},
        {"qty": 20, "part_number": "P25NNC003",    "description": "NURSE CALL SW LICENSE PER BED", "unit_price": 185.00},
        {"qty": 12, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 195.00},
        {"qty": 2,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 295.00},
        {"qty": 4,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 395.00},
        {"qty": 1,  "part_number": "RPLMAPSM",     "description": "HPL Locating Map", "unit_price": 7000.00},
        {"qty": 1,  "part_number": "P0700HPLSM",   "description": "HPL SMA", "unit_price": 1680.00},
        {"qty": 1,  "part_number": "P25NNCSM01",   "description": "NURSE CALL SMA", "unit_price": 1920.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 24800.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22671",
        "quote_date": "9/10/2025",
        "expiration_date": "12/10/2025",
        "prepared_by": "Sarah Mitchell",
        "account_number": "504812",
        "customer_name": "BANNER UNIVERSITY MEDICAL CENTER TUCSON",
        "fka": "",
        "address_line1": "1501 N CAMPBELL AVE",
        "address_line2": "TUCSON, AZ 85724-5128",
        "project_name": "CARE COMMUNICATIONS FOR LABOR & DELIVERY",
        "groups": [q6_ld],
    }))

    # ------------------------------------------------------------------
    # Q7: Providence — RTLS + Nurse Call Integration Behavioral Health
    # ------------------------------------------------------------------
    q7_bh = _compute_group("BEHAVIORAL HEALTH UNIT", [
        {"qty": 55, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 86.00},
        {"qty": 3,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 260.00},
        {"qty": 55, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 35.00},
        {"qty": 3,  "part_number": "P2549A03",     "description": "ENCLOSURE, ROOM BOX, ASSY", "unit_price": 52.00},
        {"qty": 3,  "part_number": "P0600HPL1B00", "description": "Staff Tag Charging Station Table", "unit_price": 185.00},
        {"qty": 45, "part_number": "P0300HPL1C00", "description": "Staff Tag (Ships in packages of 10)", "unit_price": 72.00},
        {"qty": 45, "part_number": "P0301HPL1B00", "description": "Staff Tag Clip (Ships in packages of 10)", "unit_price": 7.50},
        {"qty": 3,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 735.00},
        {"qty": 2,  "part_number": "P2537C0101",   "description": "RJ45 PLUG, 100 PACK, CAT6 & 5E", "unit_price": 29.55},
        {"qty": 1,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1790.00},
        {"qty": 1,  "part_number": "P2519NNCFA00", "description": "FIBER OPTIC SFF GBIC", "unit_price": 86.00},
        {"qty": 1,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 725.00},
        {"qty": 30, "part_number": "P2500NNC4A00", "description": "NURSE CALL PATIENT STATION", "unit_price": 290.00},
        {"qty": 30, "part_number": "P2500NNC3A00", "description": "NURSE CALL STATION, PILLOW SPEAKER", "unit_price": 145.00},
        {"qty": 6,  "part_number": "P2501NNC1A00", "description": "NURSE CALL STAFF STATION", "unit_price": 470.00},
        {"qty": 28, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 225.00},
        {"qty": 30, "part_number": "P25NNC003",    "description": "NURSE CALL SW LICENSE PER BED", "unit_price": 198.00},
        {"qty": 20, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 210.00},
        {"qty": 3,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 310.00},
        {"qty": 6,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 415.00},
        {"qty": 1,  "part_number": "RPLMAPSM",     "description": "HPL Locating Map", "unit_price": 7500.00},
        {"qty": 1,  "part_number": "P0700HPLSM",   "description": "HPL SMA", "unit_price": 2380.00},
        {"qty": 1,  "part_number": "P25NNCSM01",   "description": "NURSE CALL SMA", "unit_price": 2640.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 52000.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22715",
        "quote_date": "6/20/2025",
        "expiration_date": "9/20/2025",
        "prepared_by": "David Chen",
        "account_number": "703945",
        "customer_name": "PROVIDENCE ST. VINCENT MEDICAL CENTER",
        "fka": "",
        "address_line1": "9205 SW BARNES RD",
        "address_line2": "PORTLAND, OR 97225-6681",
        "project_name": "RTLS + NURSE CALL INTEGRATION — BEHAVIORAL HEALTH",
        "groups": [q7_bh],
    }))

    # ------------------------------------------------------------------
    # Q8: Providence — Precision Locating Oncology & Infusion
    # ------------------------------------------------------------------
    q8_onc = _compute_group("ONCOLOGY WING", [
        {"qty": 38, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 86.00},
        {"qty": 2,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 260.00},
        {"qty": 38, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 35.00},
        {"qty": 2,  "part_number": "P2549A03",     "description": "ENCLOSURE, ROOM BOX, ASSY", "unit_price": 52.00},
        {"qty": 2,  "part_number": "P0600HPL1B00", "description": "Staff Tag Charging Station Table", "unit_price": 185.00},
        {"qty": 30, "part_number": "P0300HPL1C00", "description": "Staff Tag (Ships in packages of 10)", "unit_price": 72.00},
        {"qty": 30, "part_number": "P0301HPL1B00", "description": "Staff Tag Clip (Ships in packages of 10)", "unit_price": 7.50},
        {"qty": 2,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 735.00},
        {"qty": 1,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1790.00},
        {"qty": 1,  "part_number": "P2519NNCFA00", "description": "FIBER OPTIC SFF GBIC", "unit_price": 86.00},
        {"qty": 1,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 725.00},
        {"qty": 19, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 225.00},
        {"qty": 14, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 210.00},
        {"qty": 2,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 310.00},
        {"qty": 4,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 415.00},
        {"qty": 1,  "part_number": "RPLMAPSM",     "description": "HPL Locating Map", "unit_price": 7500.00},
        {"qty": 1,  "part_number": "P0700HPLSM",   "description": "HPL SMA", "unit_price": 1850.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 29500.00},
    ], CAT)

    q8_inf = _compute_group("INFUSION CENTER", [
        {"qty": 22, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 86.00},
        {"qty": 1,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 260.00},
        {"qty": 22, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 35.00},
        {"qty": 1,  "part_number": "P2549A03",     "description": "ENCLOSURE, ROOM BOX, ASSY", "unit_price": 52.00},
        {"qty": 11, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 225.00},
        {"qty": 8,  "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 210.00},
        {"qty": 1,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 310.00},
        {"qty": 2,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 415.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 15200.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22748",
        "quote_date": "7/28/2025",
        "expiration_date": "10/28/2025",
        "prepared_by": "David Chen",
        "account_number": "703945",
        "customer_name": "PROVIDENCE ST. VINCENT MEDICAL CENTER",
        "fka": "",
        "address_line1": "9205 SW BARNES RD",
        "address_line2": "PORTLAND, OR 97225-6681",
        "project_name": "PRECISION LOCATING FOR ONCOLOGY & INFUSION CENTER",
        "groups": [q8_onc, q8_inf],
    }))

    # ------------------------------------------------------------------
    # Q9: Providence — Surgical Columns & Lighting OR Renovation
    # ------------------------------------------------------------------
    q9_or = _compute_group("OR RENOVATION — SURGICAL INFRASTRUCTURE", [
        {"qty": 12, "part_number": "P3100TRU1A00", "description": "SURGICAL COLUMN, SINGLE ARM, CEILING MT", "unit_price": 4850.00},
        {"qty": 6,  "part_number": "P3101TRU1B00", "description": "SURGICAL COLUMN, DUAL ARM, CEILING MT", "unit_price": 7200.00},
        {"qty": 12, "part_number": "P3200LED1A00", "description": "SURGICAL LED LIGHT, SINGLE HEAD", "unit_price": 8500.00},
        {"qty": 6,  "part_number": "P3201LED1B00", "description": "SURGICAL LED LIGHT, DUAL HEAD", "unit_price": 14200.00},
        {"qty": 12, "part_number": "P3300GAS1A00", "description": "GAS COLUMN, CEILING MOUNTED", "unit_price": 3200.00},
        {"qty": 12, "part_number": "P31TRUSW01",   "description": "SURGICAL COLUMN INTEGRATION SW LICENSE", "unit_price": 425.00},
        {"qty": 24, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 210.00},
        {"qty": 4,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 310.00},
        {"qty": 8,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 415.00},
        {"qty": 1,  "part_number": "P31TRUSM01",   "description": "SURGICAL COLUMN SMA", "unit_price": 4200.00},
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 85000.00},
    ], CAT)

    q9_cont = _compute_group("PROJECT CONTINGENCY", [
        {"qty": 1, "part_number": "P25PRJCONT1", "description": "PROJECT CONTINGENCY - UNBILLED", "unit_price": 40000.00},
    ], CAT)

    quotes.append(_compute_quote({
        "quote_number": "QWAQ22789",
        "quote_date": "8/15/2025",
        "expiration_date": "11/15/2025",
        "prepared_by": "David Chen",
        "account_number": "703945",
        "customer_name": "PROVIDENCE ST. VINCENT MEDICAL CENTER",
        "fka": "",
        "address_line1": "9205 SW BARNES RD",
        "address_line2": "PORTLAND, OR 97225-6681",
        "project_name": "SURGICAL COLUMNS & LIGHTING — OR RENOVATION",
        "groups": [q9_or, q9_cont],
    }))

    return quotes


# =========================================================================
# Main
# =========================================================================

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    quotes = define_quotes()

    for q in quotes:
        acct = q["account_number"]
        qnum = q["quote_number"]
        # Build filename: PRC <quote#> <customer_name>.pdf
        safe_name = q["customer_name"].replace(",", "").strip()
        filename = f"PRC {qnum} {safe_name}.pdf"
        path = os.path.join(OUTPUT_DIR, filename)
        build_quote_pdf(q, path)

    print(f"\nDone! Generated {len(quotes)} quote PDFs in {OUTPUT_DIR}/")
    print("\nPricing variation summary (key SKUs across customers):")
    print(f"  {'SKU':<18} {'CHRISTUS':>10} {'Banner':>10} {'Providence':>10}")
    print(f"  {'─'*18} {'─'*10} {'─'*10} {'─'*10}")
    sku_prices = {}
    for q in quotes:
        cust = "CHRISTUS" if "601297" in q["account_number"] else \
               "Banner" if "504812" in q["account_number"] else "Providence"
        for g in q["groups"]:
            for item in g["items"]:
                key = item["part_number"]
                if key not in sku_prices:
                    sku_prices[key] = {}
                sku_prices[key][cust] = item["unit_price"]

    for sku in ["P0100HPL1D00", "P0300HPL1C00", "P25HPL006",
                "P2570IMPLSERV", "P25NNC411-HRLY", "P2570A0003"]:
        prices = sku_prices.get(sku, {})
        c = prices.get("CHRISTUS", "—")
        b = prices.get("Banner", "—")
        p = prices.get("Providence", "—")
        c_str = f"${c}" if isinstance(c, (int, float)) else c
        b_str = f"${b}" if isinstance(b, (int, float)) else b
        p_str = f"${p}" if isinstance(p, (int, float)) else p
        print(f"  {sku:<18} {c_str:>10} {b_str:>10} {p_str:>10}")


if __name__ == "__main__":
    main()
