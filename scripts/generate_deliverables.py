"""Generate Coffee Haven's data-backed Word report, PowerPoint, and submission ZIP.

Run from the repository root with the documented project dependencies installed:
    python scripts/generate_deliverables.py
"""

from __future__ import annotations

import html
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DOCS = ROOT / "docs"
FIGURES = DOCS / "figures"
REPORT_PATH = DOCS / "Coffee_Haven_Assignment_Report.docx"
PRESENTATION_PATH = DOCS / "Coffee_Haven_Presentation.pptx"
ZIP_PATH = ROOT / "Coffee_Haven_Submission.zip"

COFFEE = "6F4E37"
NAVY = "1E3A5F"
SAGE = "2E7D6B"
GREY = "667085"
GROSS_PROFIT_LABEL = "Gross profit"


def _money(value: float) -> str:
    return f"${value:,.2f}"


def _chart_style(ax, title: str, ylabel: str = "") -> None:
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color="#1F2937", pad=12)
    ax.set_ylabel(ylabel, color="#4B5563")
    ax.grid(axis="y", color="#E5E7EB", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#D0D5DD")
    ax.tick_params(colors="#667085")


def build_figures(warehouse) -> list[Path]:
    FIGURES.mkdir(parents=True, exist_ok=True)
    sales = warehouse.sales[warehouse.sales["is_realized"]].copy()
    outputs: list[Path] = []

    channel = sales.groupby("sales_channel", as_index=False)["total_revenue"].sum().sort_values("total_revenue")
    fig, ax = plt.subplots(figsize=(8.4, 4.2), layout="constrained")
    ax.barh(channel["sales_channel"], channel["total_revenue"], color=[f"#{COFFEE}", f"#{SAGE}", f"#{NAVY}", "#3B82A6"][-len(channel):])
    ax.xaxis.set_major_formatter(lambda value, _: f"${value:,.0f}")
    _chart_style(ax, "Realized revenue by sales channel", "Revenue")
    path = FIGURES / "revenue_by_channel.png"
    fig.savefig(path, dpi=170, facecolor="white")
    plt.close(fig)
    outputs.append(path)

    trend = sales.assign(period=pd.to_datetime(sales["order_datetime"]).dt.to_period("W").dt.start_time)
    trend = trend.groupby(["period", "channel_group"], as_index=False)["total_revenue"].sum()
    fig, ax = plt.subplots(figsize=(8.4, 4.2), layout="constrained")
    for name, color in [("POS", f"#{COFFEE}"), ("Online", f"#{NAVY}")]:
        part = trend[trend["channel_group"] == name]
        if not part.empty:
            ax.plot(part["period"], part["total_revenue"], marker="o", linewidth=2, label=name, color=color)
    ax.yaxis.set_major_formatter(lambda value, _: f"${value:,.0f}")
    ax.legend(frameon=False)
    _chart_style(ax, "Weekly realized revenue", "Revenue")
    path = FIGURES / "weekly_revenue_trend.png"
    fig.savefig(path, dpi=170, facecolor="white")
    plt.close(fig)
    outputs.append(path)

    products = sales.groupby("product_name", as_index=False).agg(gross_profit=("gross_profit", "sum"), revenue=("total_revenue", "sum"))
    products = products.sort_values("gross_profit", ascending=False).head(10).sort_values("gross_profit")
    fig, ax = plt.subplots(figsize=(8.4, 4.2), layout="constrained")
    ax.barh(products["product_name"], products["gross_profit"], color=f"#{SAGE}")
    ax.xaxis.set_major_formatter(lambda value, _: f"${value:,.0f}")
    _chart_style(ax, "Top products by gross profit", GROSS_PROFIT_LABEL)
    path = FIGURES / "top_products_profit.png"
    fig.savefig(path, dpi=170, facecolor="white")
    plt.close(fig)
    outputs.append(path)

    seg = sales.assign(segment=sales["is_loyalty_member"].map({True: "Loyalty-tagged", False: "Non-loyalty"}))
    seg = seg.groupby("segment", as_index=False).agg(revenue=("total_revenue", "sum"), transactions=("transaction_id", "nunique"))
    fig, ax = plt.subplots(figsize=(8.4, 4.2), layout="constrained")
    ax.bar(seg["segment"], seg["revenue"], color=[f"#{NAVY}", "#98A2B3"][:len(seg)])
    ax.yaxis.set_major_formatter(lambda value, _: f"${value:,.0f}")
    _chart_style(ax, "Revenue by recorded loyalty status", "Revenue")
    path = FIGURES / "loyalty_revenue.png"
    fig.savefig(path, dpi=170, facecolor="white")
    plt.close(fig)
    outputs.append(path)
    return outputs


def _set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def add_table(document: Document, headers: list[str], rows: Iterable[Iterable[object]]) -> None:
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Light Shading Accent 1"
    for cell, text in zip(table.rows[0].cells, headers):
        cell.text = str(text)
        _set_cell_shading(cell, NAVY)
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)
    for values in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, values):
            cell.text = str(value)
    document.add_paragraph()


def add_report_section_evidence(
    document: Document,
    heading: str,
    channel: pd.DataFrame,
    top_products: pd.DataFrame,
    stores: pd.DataFrame,
    figures: list[Path],
) -> None:
    if heading == "9. Sales Performance Analysis":
        add_table(
            document,
            ["Channel", "Realized revenue", "Transactions"],
            [(row.sales_channel, _money(row.revenue), f"{int(row.transactions):,}") for row in channel.itertuples()],
        )
    if heading == "11. Product and Store Performance":
        add_table(
            document,
            [f"Top products by {GROSS_PROFIT_LABEL.lower()}", "Units", "Revenue", GROSS_PROFIT_LABEL],
            [(row.product_name, f"{int(row.units):,}", _money(row.revenue), _money(row.gross_profit)) for row in top_products.itertuples()],
        )
        add_table(
            document,
            ["Store / node", "Revenue", GROSS_PROFIT_LABEL, "Transactions"],
            [(row.store_label, _money(row.revenue), _money(row.gross_profit), f"{int(row.transactions):,}") for row in stores.itertuples()],
        )
    if heading == "13. Integrated Data Visualisations":
        for path in figures:
            document.add_picture(str(path), width=Inches(6.2))
            document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        screenshots = sorted((DOCS / "screenshots").glob("*.png"))
        if screenshots:
            document.add_heading("Streamlit application screenshots", level=2)
            for path in screenshots:
                document.add_picture(str(path), width=Inches(6.2))
                document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                caption = document.add_paragraph(path.stem.replace("_", " ").title())
                caption.alignment = WD_ALIGN_PARAGRAPH.CENTER


def create_report(warehouse, figures: list[Path]) -> None:
    from src.analytics.sales import compute_kpis

    sales = warehouse.sales[warehouse.sales["is_realized"]].copy()
    kpis = compute_kpis(sales)
    channel = sales.groupby("sales_channel", as_index=False).agg(revenue=("total_revenue", "sum"), transactions=("transaction_id", "nunique"))
    products = sales.groupby("product_name", as_index=False).agg(revenue=("total_revenue", "sum"), gross_profit=("gross_profit", "sum"), units=("quantity", "sum"))
    top_products = products.sort_values("gross_profit", ascending=False).head(8)
    stores = sales.groupby("store_label", as_index=False).agg(revenue=("total_revenue", "sum"), gross_profit=("gross_profit", "sum"), transactions=("transaction_id", "nunique")).sort_values("revenue", ascending=False)
    raw_files = warehouse.raw.file_metadata
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)
    styles = doc.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(10)
    styles["Normal"].font.color.rgb = RGBColor(31, 41, 55)
    for style_name, size, color in [("Title", 28, COFFEE), ("Heading 1", 17, NAVY), ("Heading 2", 12, COFFEE)]:
        styles[style_name].font.name = "Aptos Display"
        styles[style_name].font.size = Pt(size)
        styles[style_name].font.color.rgb = RGBColor.from_string(color)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("COFFEE HAVEN")
    run.bold = True
    run.font.size = Pt(15)
    run.font.color.rgb = RGBColor.from_string(COFFEE)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("Omnichannel Business Intelligence\n& Customer Loyalty Analytics")
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run("Data preparation, integration, analytics and Streamlit delivery").italic = True
    doc.add_paragraph(
        f"Assignment report | Coffee Haven | Reporting window: {sales['order_date'].min()}–{sales['order_date'].max()}"
    ).alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(f"Prepared: {datetime.now().strftime('%d %B %Y')}").alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()

    doc.add_heading("2. Executive Summary", level=1)
    doc.add_paragraph(
        f"This project integrates point-of-sale (POS), online ordering and loyalty programme extracts into a reproducible Python analytics workflow and multi-page Streamlit dashboard. "
        f"The supplied files contain {sum(int(m['rows']) for m in raw_files.values()):,} source records across {len(raw_files)} CSV tables. After validation, cleaning and referentially safe joins, the warehouse contains {len(warehouse.sales):,} line/order records, including {kpis['total_transactions']:,} realized transactions. "
        f"Realized sales total {_money(kpis['total_revenue'])}, with {_money(kpis['gross_profit'])} estimated gross profit and a {kpis['gross_margin_pct']:.1f}% item gross margin using the supplied standard unit costs. "
        f"Results are descriptive: only {kpis['active_loyalty_ids']:,} distinct loyalty IDs link directly to the sales extract, so member-level conclusions require caution."
    )
    add_table(doc, ["Measure", "Observed result"], [
        ("Realized revenue", _money(kpis["total_revenue"])),
        ("Realized transactions", f"{kpis['total_transactions']:,}"),
        ("Average transaction value", _money(kpis["average_order_value"])),
        (f"{GROSS_PROFIT_LABEL} / item margin", f"{_money(kpis['gross_profit'])} / {kpis['gross_margin_pct']:.1f}%"),
        ("POS / online revenue mix", f"{kpis['pos_revenue_pct']:.1f}% / {kpis['online_revenue_pct']:.1f}%"),
        ("Cancelled online orders", f"{int((~warehouse.sales['is_realized']).sum()):,}"),
    ])

    sections = [
        ("3. Introduction", "Coffee Haven's sales data are distributed across operational systems. The platform creates an integrated view for management while retaining source tables and documenting data-quality decisions."),
        ("4. Project Objectives", "The objectives are to profile the supplied data; standardize, validate and integrate records; calculate consistent sales, customer, product and store measures; present interactive findings in Streamlit; and provide reproducible documentation and evidence."),
        ("5. Dataset Description", "The inputs comprise POS product catalogue, receipt header and receipt line exports; online customer and order exports; and loyalty member and points-activity exports. Keys include product_id, pos_receipt_id, online_order_id, online_customer_id and loyalty_member_id. The extracts do not provide a complete store master or a validated crosswalk between every customer identity."),
        ("6. Data Cleaning and Preparation", "CSV ingestion preserves raw values as strings for validation. Cleaning parses dates and numeric fields, normalizes emails and categories, removes an extraneous unnamed POS header column and a spurious product receipt field, standardizes blank product size, and separates invalid or unmatched POS lines. Missing loyalty links and store IDs are retained as meaningful unknowns rather than fabricated values. Duplicate POS receipt headers are deterministically resolved and retained in a quarantine table."),
        ("7. Data Integration Methodology", "The warehouse is built at unified POS-line/online-order grain. POS receipt headers join to line items only after receipt-key deduplication; product and member aggregates are merged using explicit many-to-one/one-to-one validation. Online orders join to unique online customers, products and loyalty members. POS and online facts are aligned to a canonical schema, with temporal fields derived from each source timestamp."),
        ("8. Data Analytics and Findings", f"The integrated realized dataset reports {kpis['total_transactions']:,} transactions, {kpis['total_units']:,} units and {_money(kpis['average_order_value'])} average transaction value. This extract covers {sales['order_date'].min()} to {sales['order_date'].max()}. A transaction is counted once for AOV even where a POS receipt has multiple product lines."),
        ("9. Sales Performance Analysis", f"POS produced {_money(kpis['pos_revenue'])} ({kpis['pos_revenue_pct']:.1f}%) and online produced {_money(kpis['online_revenue'])} ({kpis['online_revenue_pct']:.1f}%) of realized revenue. Channel totals are listed below. Online contains {int(((warehouse.sales['channel_group']=='Online') & (~warehouse.sales['is_realized'])).sum()):,} cancelled orders; cancelled orders remain auditable but contribute zero realized revenue, units and COGS."),
        ("10. Customer Loyalty Analysis", f"The {len(warehouse.loyalty_members):,}-member source register is enriched with points-activity features and empirical engagement tiers. Within realized sales, loyalty-tagged transactions account for {kpis['loyalty_txn_pct']:.1f}% of transactions and {kpis['loyalty_revenue_pct']:.1f}% of revenue; however, only {kpis['active_loyalty_ids']:,} distinct loyalty IDs are directly linked. Loyalty-tagged AOV must therefore not be interpreted as a causal programme effect. The online frequency comparison is descriptive and is constrained by the extract window and identity match quality."),
        ("11. Product and Store Performance", f"The product file supplies unit_cost and list_price, enabling estimated {GROSS_PROFIT_LABEL.lower()} = net item revenue − standard product COGS. The leading product by {GROSS_PROFIT_LABEL.lower()} in the realized sample is {top_products.iloc[0]['product_name']} ({_money(float(top_products.iloc[0]['gross_profit']))}). The highest revenue-labelled store/fulfilment node is {stores.iloc[0]['store_label']} ({_money(float(stores.iloc[0]['revenue']))}); online fulfilment nodes are not physical-store equivalents."),
        ("12. Streamlit Application Design and Implementation", "The app uses a modular architecture: ingestion, preprocessing, integration, analytics, visualization and Streamlit presentation. Shared sidebar filters scope date, channel, store, category and loyalty segment. Cached warehouse generation avoids repeated ETL work between pages. The interface contains executive overview, sales, loyalty, product/store and data-quality pages, along with a filtered integrated-sales CSV export."),
        ("13. Integrated Data Visualisations", "Plotly charts support interactive channel/time trends, store and product comparisons, loyalty-tagged and non-loyalty segment summaries, tier performance and trading-time heatmaps. This report includes four rendered charts generated from the same integrated realized dataset."),
        ("14. Business Recommendations", "Improve loyalty ID capture at POS and online checkout; establish comparable date coverage and a stable store/product reference dimension; review cancellation causes by fulfilment channel; monitor gross margin and discounting alongside revenue; and design a controlled or matched-cohort evaluation before attributing incremental spend to loyalty membership."),
        ("15. Technical Challenges and Limitations", "The source extracts are incomplete snapshots, not a fully conformed enterprise warehouse. POS receipt headers contain duplicate keys and POS line records include unmatched receipt IDs. Loyalty identity linkage is sparse. Online orders are single-product records in this extract while POS is line-item based. Product unit costs are standard catalogue costs rather than necessarily realized accounting costs; estimated gross profit excludes operating, labour and overhead costs. Time coverage and selection effects limit causal inference."),
        ("16. Conclusion", "The platform supplies a reproducible integrated reporting layer with explicit join cardinality, audit summaries and clear distinction between revenue and estimated gross profit. It is suitable for exploratory management reporting on the supplied data; improved identity linkage, source reconciliation and prospective measurement are needed for stronger customer-value claims."),
    ]
    for heading, text in sections:
        doc.add_heading(heading, level=1)
        doc.add_paragraph(text)
        if heading.startswith("7."):
            code = doc.add_paragraph(style="No Spacing")
            code.paragraph_format.left_indent = Inches(0.25)
            code_run = code.add_run(
                'pos = pos_lines.merge(pos_header, on="pos_receipt_id", how="inner", validate="many_to_one")\n'
                'pos = pos.merge(products, on="product_id", how="left", validate="many_to_one")'
            )
            code_run.font.name = "Consolas"
            code_run.font.size = Pt(8)
        add_report_section_evidence(doc, heading, channel, top_products, stores, figures)

    doc.add_heading("17. Harvard References", level=1)
    for reference in [
        "Coffee Haven (2024) POS, online orders, customer and loyalty programme CSV extracts supplied for the assignment. Unpublished dataset.",
        "McKinney, W. (2022) Python for Data Analysis. 3rd edn. Sebastopol: O'Reilly Media.",
        "Pandas development team (2025) pandas documentation. Available at: https://pandas.pydata.org/docs/ (Accessed: 15 December 2026).",
        "Plotly Technologies Inc. (2025) Plotly Python graphing library documentation. Available at: https://plotly.com/python/ (Accessed: 15 December 2026).",
        "Streamlit, Inc. (2025) Streamlit documentation. Available at: https://docs.streamlit.io/ (Accessed: 15 December 2026).",
    ]:
        doc.add_paragraph(reference, style="List Bullet")

    doc.add_heading("18. Appendices", level=1)
    doc.add_heading("Appendix A — Source table inventory", level=2)
    add_table(doc, ["Source table", "CSV file", "Raw rows", "Columns"], [(key, meta["filename"], f"{meta['rows']:,}", str(meta["columns"])) for key, meta in raw_files.items()])
    doc.add_heading("Appendix B — Data quality and test evidence", level=2)
    doc.add_paragraph(
        f"Validation executed {len(warehouse.validation.checks)} checks, including {int((warehouse.validation.to_dataframe()['status']=='WARN').sum())} warnings. "
        f"The cleaning audit records {int(warehouse.cleaned.missing_value_audit['missing_count'].sum()):,} missing/blank source cells. "
        f"The baseline automated test suite is executed by the deliverable generator before packaging. See docs/testing_evidence.md."
    )
    doc.save(REPORT_PATH)


def _shape_text(shape_id: int, name: str, x: int, y: int, cx: int, cy: int, paragraphs: list[str], size: int, color: str, bold: bool = False) -> str:
    runs = []
    for paragraph in paragraphs:
        runs.append(
            f'<a:p><a:pPr algn="l"/><a:r><a:rPr lang="en-US" sz="{size}" b="{1 if bold else 0}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Aptos"/></a:rPr><a:t>{html.escape(paragraph)}</a:t></a:r><a:endParaRPr lang="en-US" sz="{size}"/></a:p>'
        )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="{html.escape(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{"".join(runs)}</p:txBody></p:sp>'
    )


def _picture(shape_id: int, image_rid: str, x: int, y: int, cx: int, cy: int) -> str:
    return (
        f'<p:pic><p:nvPicPr><p:cNvPr id="{shape_id}" name="Chart"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
        f'<p:blipFill><a:blip r:embed="{image_rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
    )


def _slide_xml(title: str, body: list[str], image_rid: str | None) -> str:
    shapes = _shape_text(2, "Title", 460000, 270000, 11100000, 850000, [title], 2600, COFFEE, True)
    if image_rid:
        shapes += _picture(3, image_rid, 900000, 1450000, 10000000, 4700000)
        body_y, body_h, body_size = 6250000, 700000, 1400
    else:
        body_y, body_h, body_size = 1550000, 5000000, 1900
    shapes += _shape_text(4 if image_rid else 3, "Key points", 650000, body_y, 10800000, body_h, body, body_size, "344054")
    tree = (
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + shapes
    )
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="F8F9FA"/></a:solidFill></p:bgPr></p:bg><p:spTree>{tree}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'


def _notes_xml(note: str) -> str:
    text = html.escape(note)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes Placeholder 2"/><p:cNvSpPr/><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr/><a:r><a:rPr lang="en-US"/><a:t>{text}</a:t></a:r><a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>'
        '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>'
    )


def create_presentation(warehouse, figures: list[Path]) -> None:
    from src.analytics.sales import compute_kpis

    sales = warehouse.sales[warehouse.sales["is_realized"]]
    kpis = compute_kpis(sales)
    channels = sales.groupby("sales_channel")["total_revenue"].sum().sort_values(ascending=False)
    top = sales.groupby("product_name")["gross_profit"].sum().sort_values(ascending=False).head(3)
    raw_files = warehouse.raw.file_metadata
    raw_record_count = sum(int(metadata["rows"]) for metadata in warehouse.raw.file_metadata.values())
    duplicate_count = len(warehouse.cleaned.pos_header_duplicates)
    orphan_count = len(warehouse.cleaned.pos_line_orphan)
    validation_warnings = int((warehouse.validation.to_dataframe()["status"] == "WARN").sum())
    slide_data = [
        ("Coffee Haven | Business Intelligence", ["Omnichannel sales, customer loyalty and performance analytics", "A data-backed management view from the supplied source extracts."], None, "Introduce the assignment and explain that every numeric result in this deck is computed from the local Coffee Haven CSV files. The reporting window is the source data's observed period, not a forecast."),
        ("Project scope and objectives", ["Integrate POS, online orders and loyalty activity", "Provide validated sales, customer, product and store analytics", "Deliver a five-page Streamlit BI application plus report and presentation"], None, "Summarize how the three operational domains are represented in seven CSV tables. Emphasize that the implementation preserves original inputs, and that findings are descriptive rather than causal."),
        ("Source data and processing", [f"{raw_record_count:,} raw records across {len(raw_files):,} source tables", "Standardize dates, keys, numeric types and missing values", "Quarantine duplicate receipt headers and orphan POS lines", "Validate every fact-to-dimension join cardinality"], None, f"There are {len(raw_files)} input CSV files with {raw_record_count:,} total records. POS header duplicates and orphan lines are investigated rather than silently dropped; strict join validation prevents duplicate keys from multiplying revenue."),
        ("Revenue by sales channel", [f"Realized revenue: {_money(kpis['total_revenue'])}", f"POS share {kpis['pos_revenue_pct']:.1f}% | Online share {kpis['online_revenue_pct']:.1f}%", f"Largest channel: {channels.index[0]} ({_money(float(channels.iloc[0]))})"], figures[0], "Explain the realized revenue comparison by channel. POS is a combined category for its recorded till channels and online is split into Web and Mobile App. Avoid comparing channel productivity without accounting for coverage and order grain."),
        ("Sales trends and transaction value", [f"{kpis['total_transactions']:,} realized transactions", f"Average transaction value: {_money(kpis['average_order_value'])}", "POS receipts are multi-line; online orders are order-level records", "Use date controls for period-matched comparisons"], figures[1], "This weekly chart is generated from realized orders. POS line rows are grouped back to transaction IDs for transaction counts and average order value. Coverage should be aligned before claiming one channel outperforms another."),
        ("Product and store performance", [f"Estimated gross profit: {_money(kpis['gross_profit'])}", f"Item gross margin: {kpis['gross_margin_pct']:.1f}%", f"Top product by gross profit: {top.index[0]} ({_money(float(top.iloc[0]))})", "Gross profit is not net profit; overheads are unavailable"], figures[2], "Unit cost in the catalogue enables an estimated product-level gross profit measure. This excludes labour, rent, waste and other operating expenses, so it must not be presented as net profit."),
        ("Loyalty behaviour", [f"Loyalty-tagged transactions: {kpis['loyalty_txn_pct']:.1f}%", f"Loyalty-tagged revenue share: {kpis['loyalty_revenue_pct']:.1f}%", f"Only {kpis['active_loyalty_ids']} distinct member IDs link to sales", "Observed differences do not demonstrate causal loyalty impact"], figures[3], "The chart shows revenue by recorded loyalty status. Sparse loyalty linkage means the apparent segment share over-represents a handful of linked members; do not make a causal claim. The dashboard displays this linkage caveat prominently."),
        ("Data quality and integration", [f"{len(warehouse.validation.checks)} validation checks; {validation_warnings} warnings visible in the app", f"{duplicate_count:,} duplicate POS receipt headers quarantined", f"{orphan_count:,} orphan POS lines isolated", f"{int((~warehouse.sales['is_realized']).sum()):,} cancelled online orders retained for audit; zero realized sales value"], None, "Describe the main data quality issues. Duplicate receipt IDs would expand POS facts in a naive join. Cancelled orders stay available for operational audit while contributing zero realized revenue, units and COGS."),
        ("Streamlit platform", ["Executive overview and shared global filters", "Sales analytics: channel, time, store, product and payment", "Loyalty: spend, repeat frequency, channel preference and tiers", "Product/store and data quality / processing pages"], None, "Walk through the user-facing capabilities. Filters are shared across pages, and the ETL warehouse is cached to support efficient navigation. Data refresh clears the cached result and re-runs local processing."),
        ("Business recommendations", ["Improve loyalty-ID capture at every checkout", "Review cancellation rate and reasons by fulfilment type", "Monitor discounting and estimated gross margins", "Standardize store/product dimensions and source date coverage", "Use controlled measurement to estimate loyalty lift"], None, "Prioritize identity capture, because current linkage is the strongest limitation on customer analytics. Investigate order cancellations operationally and measure programme lift using a designed comparison instead of observational averages."),
        ("Limitations and validation", ["Source extracts are partial snapshots, not a complete warehouse", "Customer linkage and store dimensions are incomplete", "Standard catalogue COGS excludes operating costs", "Automated test suite executes before ZIP packaging"], None, "The test suite covers cleaning, integration safeguards and core analytics on supplied records. It does not substitute for stakeholder acceptance testing, production monitoring or accounting reconciliation."),
        ("Conclusion and references", ["A reproducible, auditable omnichannel reporting foundation", "Results are specific to the supplied Coffee Haven extract", "References: Coffee Haven data extracts; pandas; Plotly; Streamlit documentation"], None, "Close by restating the value: integrated descriptive analytics and transparent auditability. Mention that raw sources and software references are documented in the accompanying formal report."),
    ]
    # Notes are stored in the PowerPoint Open XML package, not only in a sidecar file.
    ET.register_namespace("a", "http://schemas.openxmlformats.org/drawingml/2006/main")
    ET.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")
    ET.register_namespace("p", "http://schemas.openxmlformats.org/presentationml/2006/main")

    files: dict[str, bytes] = {}
    files["[Content_Types].xml"] = ('''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/><Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/><Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/><Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/><Override PartName="/ppt/notesMasters/notesMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml"/>''' + ''.join(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/><Override PartName="/ppt/notesSlides/notesSlide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>' for i in range(1, len(slide_data)+1)) + '</Types>').encode()
    files["_rels/.rels"] = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/></Relationships>'''
    slide_ids = ''.join(f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>' for i in range(len(slide_data)))
    presentation = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:notesMasterIdLst><p:notesMasterId r:id="rId14"/></p:notesMasterIdLst><p:sldIdLst>{slide_ids}</p:sldIdLst><p:sldSz cx="12192000" cy="6858000" type="screen16x9"/><p:notesSz cx="6858000" cy="9144000"/><p:defaultTextStyle><a:defPPr><a:defRPr lang="en-US"/></a:defPPr></p:defaultTextStyle></p:presentation>'''
    files["ppt/presentation.xml"] = presentation.encode()
    pres_rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
    pres_rels += ''.join(f'<Relationship Id="rId{i+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i+1}.xml"/>' for i in range(len(slide_data)))
    pres_rels += '<Relationship Id="rId14" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="notesMasters/notesMaster1.xml"/></Relationships>'
    files["ppt/_rels/presentation.xml.rels"] = pres_rels.encode()
    files["ppt/slideMasters/slideMaster1.xml"] = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMap accent1="6F4E37" accent2="1E3A5F" accent3="2E7D6B" accent4="B45309" accent5="B91C1C" accent6="3B82A6" bg1="lt1" bg2="lt2" tx1="dk1" tx2="dk2" hlink="hlink" folHlink="folHlink"/><p:sldLayoutIdLst><p:sldLayoutId id="1" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'''
    files["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = b'''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/></Relationships>'''
    files["ppt/slideLayouts/slideLayout1.xml"] = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1"><p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'''
    files["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = b'''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>'''
    files["ppt/theme/theme1.xml"] = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Coffee Haven"><a:themeElements><a:clrScheme name="Coffee Haven"><a:dk1><a:srgbClr val="1F2937"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="1E3A5F"/></a:dk2><a:lt2><a:srgbClr val="F8F9FA"/></a:lt2><a:accent1><a:srgbClr val="6F4E37"/></a:accent1><a:accent2><a:srgbClr val="1E3A5F"/></a:accent2><a:accent3><a:srgbClr val="2E7D6B"/></a:accent3><a:accent4><a:srgbClr val="B45309"/></a:accent4><a:accent5><a:srgbClr val="B91C1C"/></a:accent5><a:accent6><a:srgbClr val="3B82A6"/></a:accent6><a:hlink><a:srgbClr val="0563C1"/></a:hlink><a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme><a:fontScheme name="Aptos"><a:majorFont><a:latin typeface="Aptos Display"/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/></a:minorFont></a:fontScheme><a:fmtScheme name="Office"><a:fillStyleLst/><a:lnStyleLst/><a:effectStyleLst/><a:bgFillStyleLst/></a:fmtScheme></a:themeElements></a:theme>'''
    files["ppt/notesMasters/notesMaster1.xml"] = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:notesMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMap accent1="6F4E37" accent2="1E3A5F" accent3="2E7D6B" accent4="B45309" accent5="B91C1C" accent6="3B82A6" bg1="lt1" bg2="lt2" tx1="dk1" tx2="dk2" hlink="hlink" folHlink="folHlink"/></p:notesMaster>'''
    files["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = b'''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/></Relationships>'''

    for index, (title, body, image, note) in enumerate(slide_data, start=1):
        rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide' + str(index) + '.xml"/>'
        image_rid = None
        if image:
            image_rid = "rId3"
            media_name = f"image{figures.index(image)+1}.png"
            rels += f'<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{media_name}"/>'
            files[f"ppt/media/{media_name}"] = image.read_bytes()
        files[f"ppt/slides/slide{index}.xml"] = _slide_xml(title, body, image_rid).encode()
        files[f"ppt/slides/_rels/slide{index}.xml.rels"] = (rels + '</Relationships>').encode()
        files[f"ppt/notesSlides/notesSlide{index}.xml"] = _notes_xml(note).encode()
        files[f"ppt/notesSlides/_rels/notesSlide{index}.xml.rels"] = (
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{index}.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="../notesMasters/notesMaster1.xml"/></Relationships>'
        ).encode()
    with zipfile.ZipFile(PRESENTATION_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def create_evidence() -> str:
    result = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, capture_output=True, text=True)
    output = result.stdout + result.stderr
    smoke_script = """
import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest

targets = [("Executive Overview", "app.py")]
targets += [(path.stem, str(path)) for path in sorted(Path("pages").glob("*.py"))]
failed = False
for label, path in targets:
    app = AppTest.from_file(path, default_timeout=45).run()
    errors = [item.message for item in app.exception]
    print(f"{label}: exceptions={len(errors)}, charts={len(app.get('plotly_chart'))}")
    if errors:
        print(errors)
        failed = True
if failed:
    sys.exit(1)
"""
    smoke_result = subprocess.run(
        [sys.executable, "-c", smoke_script],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    smoke_output = smoke_result.stdout
    (DOCS / "testing_evidence.md").write_text(
        "# Testing evidence\n\n"
        f"Executed: {datetime.now().isoformat(timespec='seconds')}\n\n"
        f"Command: `python -m pytest -q`\n\n"
        f"Exit code: {result.returncode}\n\n"
        "```text\n" + output + "\n```\n",
        encoding="utf-8",
    )
    with (DOCS / "testing_evidence.md").open("a", encoding="utf-8") as evidence:
        evidence.write(
            "\n## Streamlit page smoke tests\n\n"
            "Command: `streamlit.testing.v1.AppTest` on app.py and each page\n\n"
            f"Exit code: {smoke_result.returncode}\n\n"
            "```text\n" + smoke_output + "\n```\n"
        )
    if result.returncode or smoke_result.returncode:
        raise RuntimeError(f"Automated tests failed; see {DOCS / 'testing_evidence.md'}")
    return output + "\n" + smoke_output


def create_zip() -> None:
    excluded_parts = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".qodo"}
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for path in ROOT.rglob("*"):
            if not path.is_file() or path == ZIP_PATH:
                continue
            relative = path.relative_to(ROOT)
            if any(part in excluded_parts for part in relative.parts):
                continue
            if path.suffix in {".pyc", ".log"}:
                continue
            archive.write(path, relative.as_posix())


def main() -> None:
    from src.analytics.customers import loyalty_vs_non_loyalty_summary
    from src.analytics.sales import compute_kpis
    from src.integration.integration import build_integrated_warehouse

    DOCS.mkdir(exist_ok=True)
    warehouse = build_integrated_warehouse(save_processed=True)
    figures = build_figures(warehouse)
    create_report(warehouse, figures)
    create_presentation(warehouse, figures)
    test_output = create_evidence()
    create_zip()
    print(f"Report: {REPORT_PATH}")
    print(f"Presentation (12 slides): {PRESENTATION_PATH}")
    print(f"Test evidence: {DOCS / 'testing_evidence.md'}")
    print(f"Submission archive: {ZIP_PATH}")
    print(test_output)


if __name__ == "__main__":
    main()
