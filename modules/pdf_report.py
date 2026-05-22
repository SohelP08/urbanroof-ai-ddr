from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Any

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from modules.observation_parser import NOT_AVAILABLE


PAGE_WIDTH, PAGE_HEIGHT = A4
LOGO_PATH = Path("data/assets/logo.png")


def generate_pdf_report(report: dict[str, Any], output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=78,
        bottomMargin=54,
        title="Detailed Diagnostic Report",
    )

    styles = _styles()
    story: list[Any] = []

    story.extend(_cover(report, styles))
    story.append(PageBreak())
    story.extend(_disclaimer(styles))
    story.append(PageBreak())
    story.extend(_table_of_contents(styles))
    story.append(PageBreak())
    story.extend(_general_information(report, styles))
    story.extend(_issue_summary(report, styles))
    story.extend(_area_observations(report, styles))
    story.append(PageBreak())
    story.extend(_analysis_and_suggestions(report, styles))
    story.extend(_missing_information(report, styles))

    doc.build(story, onFirstPage=_draw_header_footer, onLaterPages=_draw_header_footer)


def _cover(report: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list[Any]:
    details = report.get("property_details", {})
    prepared_for = details.get("address") if details.get("address") != NOT_AVAILABLE else "Not Available"
    inspected_by = details.get("inspected_by", NOT_AVAILABLE)
    inspection_date = details.get("inspection_date_time", NOT_AVAILABLE)

    content: list[Any] = [Spacer(1, 1.3 * inch)]
    if LOGO_PATH.exists():
        logo = Image(str(LOGO_PATH), width=2.45 * inch, height=0.65 * inch)
        logo.hAlign = "CENTER"
        content.extend([logo, Spacer(1, 0.45 * inch)])

    content.extend(
        [
            Paragraph("Detailed Diagnostic Report", styles["CoverTitle"]),
            Spacer(1, 0.16 * inch),
            Paragraph("Inspection + Thermal Evidence Report", styles["CoverSubTitle"]),
            Spacer(1, 0.65 * inch),
            _key_value_table(
                [
                    ("Report ID", "AI-DDR"),
                    ("Prepared For", prepared_for),
                    ("Inspected & Prepared By", inspected_by),
                    ("Inspection Date", inspection_date),
                    ("Property Type", details.get("property_type", NOT_AVAILABLE)),
                    ("Floors", details.get("floors", NOT_AVAILABLE)),
                ],
                styles,
            ),
        ]
    )
    return content


def _disclaimer(styles: dict[str, ParagraphStyle]) -> list[Any]:
    return [
        Paragraph("Data and Information Disclaimer", styles["SectionTitle"]),
        Paragraph(
            "This report is generated from the provided inspection and thermal documents. "
            "It is not an exhaustive structural audit and does not replace invasive testing, "
            "moisture meter verification, plumbing testing, or a qualified engineer's site judgement.",
            styles["Body"],
        ),
        Spacer(1, 8),
        Paragraph(
            "Only visible, extractable, and document-supported information has been used. "
            "Where information is missing or unclear, the report explicitly states Not Available.",
            styles["Body"],
        ),
    ]


def _table_of_contents(styles: dict[str, ParagraphStyle]) -> list[Any]:
    sections = [
        "Section 1: General Information",
        "Section 2: Property Issue Summary",
        "Section 3: Area-wise Observations and Evidence Images",
        "Section 4: Probable Root Cause",
        "Section 5: Severity Assessment",
        "Section 6: Recommended Actions",
        "Section 7: Additional Notes",
        "Section 8: Missing or Unclear Information",
    ]
    return [
        Paragraph("Table of Contents", styles["SectionTitle"]),
        _bullets(sections, styles),
    ]


def _general_information(report: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list[Any]:
    details = report.get("property_details", {})
    rows = [
        ("Customer Name", details.get("customer_name", NOT_AVAILABLE)),
        ("Address", details.get("address", NOT_AVAILABLE)),
        ("Property Type", details.get("property_type", NOT_AVAILABLE)),
        ("Property Age", details.get("property_age", NOT_AVAILABLE)),
        ("Floors", details.get("floors", NOT_AVAILABLE)),
        ("Inspection Date", details.get("inspection_date_time", NOT_AVAILABLE)),
        ("Inspected By", details.get("inspected_by", NOT_AVAILABLE)),
        ("Previous Structural Audit", details.get("previous_structural_audit", NOT_AVAILABLE)),
        ("Previous Repair Work", details.get("previous_repair_work", NOT_AVAILABLE)),
        ("Impacted Areas/Rooms", details.get("impacted_areas", NOT_AVAILABLE)),
    ]
    return [
        Paragraph("Section 1: General Information", styles["SectionTitle"]),
        _key_value_table(rows, styles),
        Spacer(1, 12),
    ]


def _issue_summary(report: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list[Any]:
    return [
        Paragraph("Section 2: Property Issue Summary", styles["SectionTitle"]),
        _bullets(report.get("issue_summary", []), styles),
        Spacer(1, 12),
    ]


def _area_observations(report: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list[Any]:
    content: list[Any] = [Paragraph("Section 3: Area-wise Observations", styles["SectionTitle"])]
    observations = report.get("observations", [])

    for index, observation in enumerate(observations, start=1):
        area = _get(observation, "area")
        issue = _get(observation, "observation")
        findings = _get(observation, "supporting_findings", [])
        thermal = [_thermal_line(item) for item in _get(observation, "thermal_readings", [])]

        block: list[Any] = [
            Paragraph(f"Observation {index}: {escape(area)}", styles["CardTitle"]),
            Paragraph(escape(issue), styles["Body"]),
            Spacer(1, 5),
            Paragraph("Inspection Evidence", styles["SmallHeading"]),
            _bullets(findings or [NOT_AVAILABLE], styles),
            Paragraph("Thermal Evidence", styles["SmallHeading"]),
            _bullets(thermal or [NOT_AVAILABLE], styles),
        ]

        image_table = _image_grid(_get(observation, "images", []), styles)
        if image_table:
            block.extend([Spacer(1, 6), image_table])
        else:
            block.append(Paragraph("Image Not Available", styles["Warning"]))

        content.extend(block)
        content.append(Spacer(1, 14))

    return content


def _analysis_and_suggestions(report: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list[Any]:
    severity_rows = [["Issue", "Severity", "Reasoning"]]
    for item in report.get("severity_assessment", []):
        severity_rows.append(
            [
                Paragraph(escape(item.get("issue", NOT_AVAILABLE)), styles["TableCell"]),
                Paragraph(escape(item.get("severity", NOT_AVAILABLE)), styles["TableCell"]),
                Paragraph(escape(item.get("reasoning", NOT_AVAILABLE)), styles["TableCell"]),
            ]
        )

    return [
        Paragraph("Section 4: Probable Root Cause", styles["SectionTitle"]),
        _bullets(report.get("root_causes", []), styles),
        Spacer(1, 12),
        Paragraph("Section 5: Severity Assessment", styles["SectionTitle"]),
        _table(severity_rows, widths=[1.55 * inch, 1.05 * inch, 3.55 * inch]),
        Spacer(1, 12),
        Paragraph("Section 6: Recommended Actions", styles["SectionTitle"]),
        _numbered(report.get("recommended_actions", []), styles),
        Spacer(1, 12),
        Paragraph("Section 7: Additional Notes", styles["SectionTitle"]),
        _bullets(_notes(report), styles),
        Spacer(1, 12),
    ]


def _missing_information(report: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list[Any]:
    return [
        Paragraph("Section 8: Missing or Unclear Information", styles["SectionTitle"]),
        _bullets(report.get("missing_info", []), styles),
    ]


def _key_value_table(rows: list[tuple[str, str]], styles: dict[str, ParagraphStyle]) -> Table:
    table_rows = [
        [
            Paragraph(f"<b>{escape(label)}</b>", styles["TableCell"]),
            Paragraph(escape(str(value or NOT_AVAILABLE)), styles["TableCell"]),
        ]
        for label, value in rows
    ]
    return _table(table_rows, widths=[2.05 * inch, 4.1 * inch], header=False)


def _image_grid(images: list[dict[str, Any]], styles: dict[str, ParagraphStyle]) -> Table | None:
    cells: list[Any] = []
    for image in images[:4]:
        path = Path(image.get("path", ""))
        if not path.exists():
            continue
        cells.append(
            [
                _report_image(path),
                Paragraph(escape(str(image.get("label", path.name))), styles["Caption"]),
            ]
        )

    if not cells:
        return None

    while len(cells) % 2:
        cells.append("")

    rows = [cells[index : index + 2] for index in range(0, len(cells), 2)]
    table = Table(rows, colWidths=[3.0 * inch, 3.0 * inch], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def _report_image(path: Path) -> Image:
    with PILImage.open(path) as pil_image:
        width, height = pil_image.size

    max_width = 2.8 * inch
    max_height = 1.95 * inch
    ratio = min(max_width / width, max_height / height)
    image = Image(str(path), width=width * ratio, height=height * ratio)
    image.hAlign = "LEFT"
    return image


def _bullets(items: list[str], styles: dict[str, ParagraphStyle]) -> ListFlowable:
    safe_items = items or [NOT_AVAILABLE]
    return ListFlowable(
        [ListItem(Paragraph(escape(str(item)), styles["Body"]), leftIndent=10) for item in safe_items],
        bulletType="bullet",
        start="circle",
        leftIndent=16,
    )


def _numbered(items: list[str], styles: dict[str, ParagraphStyle]) -> ListFlowable:
    safe_items = items or [NOT_AVAILABLE]
    return ListFlowable(
        [ListItem(Paragraph(escape(str(item)), styles["Body"]), leftIndent=12) for item in safe_items],
        bulletType="1",
        leftIndent=18,
    )


def _table(rows: list[list[Any]], widths: list[float], header: bool = True) -> Table:
    table = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#c8d1dc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]
    if header:
        style.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e79")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    table.setStyle(TableStyle(style))
    return table


def _notes(report: dict[str, Any]) -> list[str]:
    notes = list(report.get("additional_notes", []))
    conflicts = report.get("conflicts") or ["No clear conflict was found between the provided inspection and thermal text."]
    notes.extend([f"Conflict check: {item}" for item in conflicts])
    return notes


def _thermal_line(reading: Any) -> str:
    return (
        f"{_get(reading, 'thermal_image')}, page {_get(reading, 'page_number')}; "
        f"hotspot {_get(reading, 'hotspot')}; coldspot {_get(reading, 'coldspot')}; "
        f"area label {_get(reading, 'area_label')}."
    )


def _get(item: Any, key: str, default: Any = NOT_AVAILABLE) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _draw_header_footer(canvas, doc) -> None:
    canvas.saveState()
    if LOGO_PATH.exists():
        canvas.drawImage(
            str(LOGO_PATH),
            doc.leftMargin,
            PAGE_HEIGHT - 0.64 * inch,
            width=1.55 * inch,
            height=0.41 * inch,
            preserveAspectRatio=True,
            mask="auto",
        )
    canvas.setStrokeColor(colors.HexColor("#d3382f"))
    canvas.setLineWidth(2)
    canvas.line(doc.leftMargin, PAGE_HEIGHT - 0.72 * inch, PAGE_WIDTH - doc.rightMargin, PAGE_HEIGHT - 0.72 * inch)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#5b6675"))
    canvas.drawRightString(PAGE_WIDTH - doc.rightMargin, PAGE_HEIGHT - 0.48 * inch, "Detailed Diagnosis Report")
    canvas.drawString(doc.leftMargin, 0.36 * inch, "UrbanRoof Private Limited")
    canvas.drawRightString(PAGE_WIDTH - doc.rightMargin, 0.36 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    body = ParagraphStyle(
        "DDRBody",
        parent=base["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12.5,
        spaceAfter=5,
    )
    return {
        "Body": body,
        "CoverTitle": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#1f4e79"),
            fontName="Helvetica-Bold",
            fontSize=26,
            leading=32,
        ),
        "CoverSubTitle": ParagraphStyle(
            "CoverSubTitle",
            parent=body,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#5b6675"),
            fontSize=12,
            leading=16,
        ),
        "SectionTitle": ParagraphStyle(
            "SectionTitle",
            parent=base["Heading2"],
            textColor=colors.HexColor("#1f4e79"),
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            spaceBefore=10,
            spaceAfter=8,
            borderColor=colors.HexColor("#d3382f"),
            borderWidth=0,
            borderPadding=0,
        ),
        "CardTitle": ParagraphStyle(
            "CardTitle",
            parent=base["Heading3"],
            textColor=colors.HexColor("#1f4e79"),
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            spaceBefore=7,
            spaceAfter=5,
        ),
        "SmallHeading": ParagraphStyle(
            "SmallHeading",
            parent=body,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor("#1f4e79"),
            spaceBefore=4,
        ),
        "TableCell": ParagraphStyle(
            "TableCell",
            parent=body,
            fontSize=8.4,
            leading=11,
        ),
        "Caption": ParagraphStyle(
            "Caption",
            parent=body,
            fontSize=7.5,
            leading=9.5,
            textColor=colors.HexColor("#5b6675"),
        ),
        "Warning": ParagraphStyle(
            "Warning",
            parent=body,
            textColor=colors.HexColor("#8a5a00"),
        ),
    }
