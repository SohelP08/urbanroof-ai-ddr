from __future__ import annotations

import base64
from html import escape
import mimetypes
from pathlib import Path
from typing import Any

import markdown

from modules.ddr_generator import render_ddr_markdown
from modules.observation_parser import NOT_AVAILABLE


def generate_html_report(report: dict[str, Any] | str, output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if isinstance(report, str):
        body = markdown.markdown(report, extensions=["tables"])
    else:
        body = _render_structured_report(report, output_path)

    logo_path = Path("data/assets/logo.png")
    logo_html = ""
    if logo_path.exists():
        logo_html = f'<img src="{_asset_src(logo_path)}" class="logo" alt="UrbanRoof logo">'

    final_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Detailed Diagnostic Report</title>
    <style>
        :root {{
            --ink: #1f2933;
            --muted: #607086;
            --line: #d8dee8;
            --paper: #ffffff;
            --wash: #f5f7fa;
            --accent: #1f4e79;
            --accent-soft: #eaf2f8;
            --danger: #d3382f;
            --warn: #8a5a00;
            --warn-soft: #fff4d8;
        }}
        * {{ box-sizing: border-box; }}
        body {{
            margin: 0;
            font-family: Arial, Helvetica, sans-serif;
            color: var(--ink);
            background: var(--wash);
            line-height: 1.5;
        }}
        .shell {{
            width: min(1120px, calc(100% - 32px));
            margin: 24px auto;
            background: var(--paper);
            border: 1px solid var(--line);
            overflow: hidden;
        }}
        .masthead {{
            display: flex;
            gap: 20px;
            justify-content: space-between;
            align-items: center;
            padding: 22px 34px;
            border-bottom: 5px solid var(--danger);
            background: #fff;
        }}
        .logo {{ width: 190px; max-height: 72px; object-fit: contain; object-position: left center; }}
        .title-block {{ text-align: right; }}
        .title-block h1 {{ margin: 0; font-size: 28px; letter-spacing: 0; color: var(--accent); }}
        .title-block p {{ margin: 4px 0 0; color: var(--muted); }}
        .report-kicker {{
            padding: 8px 34px;
            color: var(--muted);
            font-size: 13px;
            border-bottom: 1px solid var(--line);
            background: #f8fafc;
            display: flex;
            justify-content: space-between;
            gap: 14px;
        }}
        main {{ padding: 30px 34px 38px; }}
        h2 {{
            margin: 34px 0 14px;
            padding: 10px 12px;
            border-left: 5px solid var(--danger);
            background: var(--accent-soft);
            color: var(--accent);
            font-size: 22px;
        }}
        h3 {{ margin: 0 0 8px; font-size: 18px; }}
        ul, ol {{ padding-left: 22px; }}
        li {{ margin: 8px 0; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 12px 0 20px;
            font-size: 14px;
        }}
        th, td {{ border: 1px solid var(--line); padding: 10px; vertical-align: top; }}
        th {{ background: var(--accent); color: white; text-align: left; }}
        .meta-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 10px;
            margin: 18px 0 22px;
        }}
        .meta-item {{
            border: 1px solid var(--line);
            padding: 10px 12px;
            background: #fbfcfe;
        }}
        .meta-label {{ color: var(--muted); font-size: 12px; text-transform: uppercase; }}
        .meta-value {{ margin-top: 4px; font-weight: 600; }}
        .intro-panel {{
            border: 1px solid var(--line);
            padding: 18px;
            background: #fbfcfe;
            margin: 0 0 20px;
        }}
        .intro-panel h2 {{ margin-top: 0; }}
        .toc-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
            gap: 8px;
            counter-reset: toc;
        }}
        .toc-grid div {{
            border: 1px solid var(--line);
            padding: 9px 11px;
            background: #fff;
        }}
        .toc-grid div::before {{
            counter-increment: toc;
            content: "Section " counter(toc) ": ";
            color: var(--accent);
            font-weight: 700;
        }}
        .observation-card {{
            border: 1px solid var(--line);
            padding: 18px;
            margin: 18px 0;
            background: #fff;
        }}
        .area-pill {{
            display: inline-block;
            padding: 4px 8px;
            background: var(--accent-soft);
            color: var(--accent);
            font-size: 13px;
            font-weight: 700;
            margin-bottom: 10px;
        }}
        .support-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 14px;
            margin-top: 12px;
        }}
        .support-box {{
            border-left: 3px solid var(--accent);
            padding: 8px 10px;
            background: #fbfcfe;
        }}
        .image-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 12px;
            margin-top: 14px;
        }}
        figure {{
            margin: 0;
            border: 1px solid var(--line);
            overflow: hidden;
            background: #fff;
        }}
        figure img {{
            width: 100%;
            aspect-ratio: 4 / 3;
            object-fit: contain;
            background: #eef2f6;
            display: block;
        }}
        figcaption {{
            padding: 8px 10px;
            font-size: 13px;
            color: var(--muted);
            border-top: 1px solid var(--line);
        }}
        .missing-image {{
            padding: 20px;
            border: 1px dashed var(--line);
            color: var(--warn);
            background: var(--warn-soft);
        }}
        .footer {{
            padding: 16px 32px 24px;
            color: var(--muted);
            font-size: 13px;
            border-top: 1px solid var(--line);
            background: #fbfcfe;
        }}
        @media (max-width: 640px) {{
            .masthead {{ align-items: flex-start; flex-direction: column; }}
            .title-block {{ text-align: left; }}
            main {{ padding: 22px 18px 28px; }}
            .shell {{ width: calc(100% - 18px); margin: 9px auto; }}
        }}
    </style>
</head>
<body>
    <div class="shell">
        <header class="masthead">
            {logo_html}
            <div class="title-block">
                <h1>Detailed Diagnostic Report</h1>
                <p>Inspection + Thermal Evidence Report</p>
            </div>
        </header>
        <div class="report-kicker">
            <span>UrbanRoof Private Limited</span>
            <span>AI Generated DDR</span>
        </div>
        <main>
            {body}
        </main>
        <div class="footer">Generated using the UrbanRoof AI DDR workflow.</div>
    </div>
</body>
</html>
"""

    output_path.write_text(final_html, encoding="utf-8")


def _render_structured_report(report: dict[str, Any], output_path: Path) -> str:
    observations = report["observations"]
    body: list[str] = []

    body.append(_report_intro(report))

    body.append("<h2>Section 1: General Information</h2>")
    body.append(_property_details(report.get("property_details", {})))

    body.append("<h2>Section 2: Property Issue Summary</h2>")
    body.append(_list(report.get("issue_summary", [])))

    body.append("<h2>Section 3: Area-wise Observations</h2>")
    for observation in observations:
        body.append(_observation_card(observation, output_path))

    body.append("<h2>Section 4: Probable Root Cause</h2>")
    body.append(_list(report.get("root_causes", [])))

    body.append("<h2>Section 5: Severity Assessment</h2>")
    body.append(_severity_table(report.get("severity_assessment", [])))

    body.append("<h2>Section 6: Recommended Actions</h2>")
    body.append(_ordered_list(report.get("recommended_actions", [])))

    body.append("<h2>Section 7: Additional Notes</h2>")
    notes = list(report.get("additional_notes", []))
    conflicts = report.get("conflicts") or ["No clear conflict was found between the provided inspection and thermal text."]
    notes.extend([f"Conflict check: {item}" for item in conflicts])
    body.append(_list(notes))

    body.append("<h2>Section 8: Missing or Unclear Information</h2>")
    body.append(_list(report.get("missing_info", [])))

    markdown_text = render_ddr_markdown(report)
    body.append("<!-- Markdown backup\n" + escape(markdown_text) + "\n-->")

    return "\n".join(body)


def _report_intro(report: dict[str, Any]) -> str:
    details = report.get("property_details", {})
    contents = [
        "General Information",
        "Property Issue Summary",
        "Area-wise Observations",
        "Probable Root Cause",
        "Severity Assessment",
        "Recommended Actions",
        "Additional Notes",
        "Missing or Unclear Information",
    ]
    content_items = "".join(f"<div>{escape(item)}</div>" for item in contents)
    prepared_for = details.get("address", NOT_AVAILABLE)
    prepared_by = details.get("inspected_by", NOT_AVAILABLE)
    inspection_date = details.get("inspection_date_time", NOT_AVAILABLE)

    return f"""
    <section class="intro-panel">
        <h2>Report Details</h2>
        <div class="meta-grid">
            <div class="meta-item"><div class="meta-label">Report ID</div><div class="meta-value">AI-DDR</div></div>
            <div class="meta-item"><div class="meta-label">Prepared For</div><div class="meta-value">{escape(prepared_for)}</div></div>
            <div class="meta-item"><div class="meta-label">Prepared By</div><div class="meta-value">{escape(prepared_by)}</div></div>
            <div class="meta-item"><div class="meta-label">Inspection Date</div><div class="meta-value">{escape(inspection_date)}</div></div>
        </div>
        <h2>Data and Information Disclaimer</h2>
        <p>This DDR is generated from the provided inspection and thermal documents. It is not an exhaustive structural audit and does not replace invasive testing, moisture meter verification, plumbing testing, or a qualified engineer's site judgement.</p>
        <p>Only visible, extractable, and document-supported information has been used. Where information is missing or unclear, the report explicitly states Not Available.</p>
        <h2>Table of Contents</h2>
        <div class="toc-grid">{content_items}</div>
    </section>
    """


def _property_details(details: dict[str, str]) -> str:
    labels = [
        ("customer_name", "Customer"),
        ("address", "Address"),
        ("property_type", "Property Type"),
        ("property_age", "Property Age"),
        ("floors", "Floors"),
        ("inspection_date_time", "Inspection Date"),
        ("inspected_by", "Inspected By"),
        ("previous_structural_audit", "Previous Structural Audit"),
        ("previous_repair_work", "Previous Repair Work"),
    ]
    items = []

    for key, label in labels:
        value = details.get(key, NOT_AVAILABLE) or NOT_AVAILABLE
        items.append(
            f'<div class="meta-item"><div class="meta-label">{escape(label)}</div>'
            f'<div class="meta-value">{escape(value)}</div></div>'
        )

    return '<div class="meta-grid">' + "".join(items) + "</div>"


def _observation_card(observation: Any, output_path: Path) -> str:
    area = _get(observation, "area")
    issue = _get(observation, "observation")
    findings = _get(observation, "supporting_findings", [])
    thermal_readings = _get(observation, "thermal_readings", [])
    images = _get(observation, "images", [])

    html = [
        '<section class="observation-card">',
        f'<div class="area-pill">{escape(area)}</div>',
        f"<h3>{escape(issue)}</h3>",
        '<div class="support-grid">',
        '<div class="support-box"><strong>Inspection Evidence</strong>',
        _list(findings),
        "</div>",
        '<div class="support-box"><strong>Thermal Evidence</strong>',
        _list([_thermal_line(item) for item in thermal_readings] or [NOT_AVAILABLE]),
        "</div>",
        "</div>",
    ]

    if images:
        html.append('<div class="image-grid">')
        for image in images:
            path = image.get("path", "")
            label = image.get("label", path)
            html.append(
                "<figure>"
                f'<img src="{_asset_src(path)}" alt="{escape(label)}">'
                f"<figcaption>{escape(label)}</figcaption>"
                "</figure>"
            )
        html.append("</div>")
    else:
        html.append('<div class="missing-image">Image Not Available</div>')

    html.append("</section>")
    return "\n".join(html)


def _severity_table(items: list[dict[str, str]]) -> str:
    rows = ["<table><thead><tr><th>Issue</th><th>Severity</th><th>Reasoning</th></tr></thead><tbody>"]

    for item in items:
        rows.append(
            "<tr>"
            f"<td>{escape(item.get('issue', NOT_AVAILABLE))}</td>"
            f"<td>{escape(item.get('severity', NOT_AVAILABLE))}</td>"
            f"<td>{escape(item.get('reasoning', NOT_AVAILABLE))}</td>"
            "</tr>"
        )

    rows.append("</tbody></table>")
    return "".join(rows)


def _list(items: list[str]) -> str:
    if not items:
        return f"<p>{NOT_AVAILABLE}</p>"
    return "<ul>" + "".join(f"<li>{escape(str(item))}</li>" for item in items) + "</ul>"


def _ordered_list(items: list[str]) -> str:
    if not items:
        return f"<p>{NOT_AVAILABLE}</p>"
    return "<ol>" + "".join(f"<li>{escape(str(item))}</li>" for item in items) + "</ol>"


def _thermal_line(reading: Any) -> str:
    image = _get(reading, "thermal_image")
    page = _get(reading, "page_number")
    hotspot = _get(reading, "hotspot")
    coldspot = _get(reading, "coldspot")
    area_label = _get(reading, "area_label")
    return f"{image}, page {page}; hotspot {hotspot}; coldspot {coldspot}; area label {area_label}."


def _get(item: Any, key: str, default: Any = NOT_AVAILABLE) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _asset_src(path: str | Path) -> str:
    if not path:
        return ""

    raw_path = Path(path)
    if not raw_path.exists():
        return ""

    mime_type = mimetypes.guess_type(raw_path.name)[0] or "application/octet-stream"
    encoded = base64.b64encode(raw_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"
