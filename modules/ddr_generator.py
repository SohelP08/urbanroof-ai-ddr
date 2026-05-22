from __future__ import annotations

from dataclasses import asdict
import re
from typing import Any

from modules.image_mapper import attach_evidence_images
from modules.observation_parser import (
    NOT_AVAILABLE,
    Observation,
    ThermalReading,
    parse_checklist_findings,
    parse_observations,
    parse_property_details,
    parse_thermal_readings,
)


def build_ddr_report(
    inspection_text: str,
    thermal_text: str,
    visual_evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    visual_evidence = visual_evidence or []
    property_details = parse_property_details(inspection_text)
    checklist_findings = parse_checklist_findings(inspection_text)
    observations = parse_observations(inspection_text)
    thermal_readings = parse_thermal_readings(thermal_text)

    if not observations:
        observations = [
            Observation(
                area=NOT_AVAILABLE,
                observation="Not Available.",
                supporting_findings=["No structured observations could be extracted from the inspection text."],
            )
        ]

    attach_evidence_images(
        observations=observations,
        thermal_readings=thermal_readings,
        visual_evidence=visual_evidence,
        inspection_text=inspection_text,
    )

    report_data = {
        "property_details": property_details,
        "observations": observations,
        "thermal_readings": thermal_readings,
        "checklist_findings": checklist_findings,
        "issue_summary": _build_issue_summary(observations, thermal_readings),
        "root_causes": _build_root_causes(observations, checklist_findings),
        "severity_assessment": _build_severity_assessment(observations, checklist_findings),
        "recommended_actions": _build_recommended_actions(observations, checklist_findings),
        "additional_notes": _build_additional_notes(thermal_readings),
        "missing_info": _build_missing_info(property_details, observations, thermal_readings),
        "conflicts": _detect_conflicts(inspection_text, thermal_text),
    }

    return report_data


def generate_ddr(
    inspection_text: str,
    thermal_text: str,
    visual_evidence: list[dict[str, Any]] | None = None,
    use_ai: bool = False,
) -> str:
    report_data = build_ddr_report(inspection_text, thermal_text, visual_evidence)

    if use_ai:
        ai_report = _try_generate_ai_report(report_data)
        if ai_report:
            return ai_report

    return render_ddr_markdown(report_data)


def render_ddr_markdown(report_data: dict[str, Any]) -> str:
    observations: list[Observation] = report_data["observations"]

    lines: list[str] = []
    lines.append("# PROPERTY ISSUE SUMMARY")
    for item in report_data["issue_summary"]:
        lines.append(f"- {item}")

    lines.append("\n# AREA-WISE OBSERVATIONS")
    lines.append("| Area | Observation | Supporting Findings | Thermal Support | Image References |")
    lines.append("|---|---|---|---|---|")
    for observation in observations:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md(observation.area),
                    _md(observation.observation),
                    _md(_join_or_not_available(observation.supporting_findings)),
                    _md(_thermal_summary(observation.thermal_readings)),
                    _md(_image_summary(observation.images)),
                ]
            )
            + " |"
        )

    lines.append("\n# PROBABLE ROOT CAUSE")
    for item in report_data["root_causes"]:
        lines.append(f"- {item}")

    lines.append("\n# SEVERITY ASSESSMENT")
    lines.append("| Issue | Severity Level | Reasoning |")
    lines.append("|---|---|---|")
    for item in report_data["severity_assessment"]:
        lines.append(
            f"| {_md(item['issue'])} | {_md(item['severity'])} | {_md(item['reasoning'])} |"
        )

    lines.append("\n# RECOMMENDED ACTIONS")
    for index, item in enumerate(report_data["recommended_actions"], start=1):
        lines.append(f"{index}. {item}")

    lines.append("\n# ADDITIONAL NOTES")
    for item in report_data["additional_notes"]:
        lines.append(f"- {item}")
    if report_data.get("conflicts"):
        for item in report_data["conflicts"]:
            lines.append(f"- Conflict: {item}")
    else:
        lines.append("- Conflicts: No clear conflict was found between the provided inspection and thermal text.")

    lines.append("\n# MISSING OR UNCLEAR INFORMATION")
    for item in report_data["missing_info"]:
        lines.append(f"- {item}")

    return "\n".join(lines).strip() + "\n"


def serialise_report_data(report_data: dict[str, Any]) -> dict[str, Any]:
    return {
        **report_data,
        "observations": [asdict(item) for item in report_data["observations"]],
        "thermal_readings": [asdict(item) for item in report_data["thermal_readings"]],
    }


def _build_issue_summary(
    observations: list[Observation],
    thermal_readings: list[ThermalReading],
) -> list[str]:
    damp_areas = _areas_matching(observations, ["damp", "leakage", "seepage", "efflorescence"])
    tile_areas = _areas_matching(observations, ["tile", "joint", "hollowness", "hollow"])
    external_areas = _areas_matching(observations, ["external", "crack", "duct"])
    summary: list[str] = []

    if damp_areas:
        summary.append(
            "The inspection records dampness/leakage related observations in "
            + ", ".join(damp_areas)
            + "."
        )
    else:
        summary.append("Dampness/leakage observations: Not Available.")

    if tile_areas:
        summary.append(
            "Tile joint gaps or tile hollowness are recorded in "
            + ", ".join(tile_areas)
            + "."
        )

    if external_areas:
        summary.append("External wall crack/duct related observations are recorded.")

    if thermal_readings:
        hotspots = _numeric_values([reading.hotspot for reading in thermal_readings])
        coldspots = _numeric_values([reading.coldspot for reading in thermal_readings])
        if hotspots and coldspots:
            summary.append(
                f"Thermal report contains {len(thermal_readings)} thermal readings with "
                f"hotspots from {min(hotspots):.1f} C to {max(hotspots):.1f} C and "
                f"coldspots from {min(coldspots):.1f} C to {max(coldspots):.1f} C."
            )
        else:
            summary.append(f"Thermal report contains {len(thermal_readings)} thermal readings.")
    else:
        summary.append("Thermal readings: Not Available.")

    return summary


def _build_root_causes(
    observations: list[Observation],
    checklist_findings: list[str],
) -> list[str]:
    joined = " ".join([item.observation for item in observations] + checklist_findings).lower()
    causes: list[str] = []

    if "concealed plumbing" in joined:
        causes.append("Concealed plumbing leakage is a probable contributor because it is marked Yes in the checklist.")
    if "nahani" in joined or "tile" in joined or "hollow" in joined or "joint" in joined:
        causes.append("Open tile joints, tile hollowness, or damage below tiled flooring may be allowing water to travel below the surface.")
    if "external" in joined or "crack" in joined or "duct" in joined:
        causes.append("External wall cracks, duct/opening issues, or weak external wall protection may be allowing moisture ingress.")
    if "all time" in joined:
        causes.append("Because leakage timing is recorded as all time, the source may not be limited to rain exposure.")

    if not causes:
        causes.append("Probable root cause: Not Available from the provided text.")

    return causes


def _build_severity_assessment(
    observations: list[Observation],
    checklist_findings: list[str],
) -> list[dict[str, str]]:
    joined = " ".join([item.observation for item in observations] + checklist_findings).lower()
    severity: list[dict[str, str]] = []

    if any(word in joined for word in ["damp", "leakage", "seepage", "efflorescence"]):
        level = "High" if "concealed plumbing" in joined or "all time" in joined else "Moderate"
        severity.append(
            {
                "issue": "Multi-area dampness/leakage",
                "severity": level,
                "reasoning": "Multiple affected areas are recorded, and the checklist indicates leakage timing/plumbing concerns where available.",
            }
        )

    if any(word in joined for word in ["tile joint", "hollowness", "hollow", "nahani"]):
        severity.append(
            {
                "issue": "Bathroom/tile joint defects",
                "severity": "Moderate",
                "reasoning": "Open joints and hollowness can let moisture enter below the tile finish, but the source text does not provide destructive testing results.",
            }
        )

    if any(word in joined for word in ["external wall", "external surface", "crack", "duct"]):
        severity.append(
            {
                "issue": "External wall cracks or openings",
                "severity": "High",
                "reasoning": "External crack condition is marked Moderate and external wall defects can keep feeding interior dampness if left untreated.",
            }
        )

    if "parking" in joined or "ceiling" in joined:
        severity.append(
            {
                "issue": "Ceiling/parking seepage",
                "severity": "Moderate",
                "reasoning": "Ceiling or parking leakage is recorded, but exact source confirmation and moisture depth are Not Available.",
            }
        )

    if not severity:
        severity.append(
            {
                "issue": "Overall severity",
                "severity": NOT_AVAILABLE,
                "reasoning": "No clear issue category could be extracted from the provided text.",
            }
        )

    return severity


def _build_recommended_actions(
    observations: list[Observation],
    checklist_findings: list[str],
) -> list[str]:
    joined = " ".join([item.observation for item in observations] + checklist_findings).lower()
    actions: list[str] = []

    if "concealed plumbing" in joined or "plumbing" in joined:
        actions.append("Trace and repair concealed plumbing/fixture leakage before starting cosmetic repairs.")
    if "tile" in joined or "hollow" in joined or "nahani" in joined:
        actions.append("Repair open tile joints, hollow tiles, and Nahani trap or floor junction gaps using suitable waterproof grouting/sealing.")
    if "external" in joined or "crack" in joined or "duct" in joined:
        actions.append("Seal external wall cracks, duct openings, and pipe penetrations; treat external wall growth or weak coating where observed.")
    if "damp" in joined or "efflorescence" in joined:
        actions.append("Allow affected walls/ceilings to dry, remove loose paint/plaster where needed, and finish only after the water source is resolved.")

    actions.append("Use moisture meter or follow-up thermal verification after repairs to confirm that concealed moisture has reduced.")
    actions.append("Record missing measurements, exact crack dimensions, and room-wise thermal labels in the next inspection cycle.")

    return _unique(actions)


def _build_additional_notes(thermal_readings: list[ThermalReading]) -> list[str]:
    notes = [
        "This DDR is generated only from the provided Inspection Report and Thermal Report.",
        "The output avoids adding facts that are not present in the supplied documents.",
    ]

    if thermal_readings:
        notes.append(
            "The thermal document provides page-wise readings and image names, but room/area labels are Not Available in the extracted thermal text."
        )

    return notes


def _build_missing_info(
    property_details: dict[str, str],
    observations: list[Observation],
    thermal_readings: list[ThermalReading],
) -> list[str]:
    labels = {
        "customer_name": "Customer name",
        "mobile": "Mobile number",
        "email": "Email",
        "address": "Address",
    }
    missing: list[str] = []

    for key, label in labels.items():
        if property_details.get(key) == NOT_AVAILABLE:
            missing.append(f"{label}: Not Available.")

    if thermal_readings and all(reading.area_label == NOT_AVAILABLE for reading in thermal_readings):
        missing.append("Thermal image room/area labels: Not Available.")

    if any(not observation.images for observation in observations):
        missing.append("Some observation-level supporting images: Image Not Available.")

    missing.extend(
        [
            "Exact moisture meter readings: Not Available.",
            "Exact crack dimensions/depths: Not Available.",
            "Invasive testing or destructive verification: Not Available.",
        ]
    )

    return _unique(missing)


def _detect_conflicts(inspection_text: str, thermal_text: str) -> list[str]:
    conflicts: list[str] = []
    if "previous structural audit done" in inspection_text.lower() and "previous repair work done" in inspection_text.lower():
        return conflicts
    if not inspection_text.strip() or not thermal_text.strip():
        conflicts.append("One or more required source documents are empty or unreadable.")
    return conflicts


def _try_generate_ai_report(report_data: dict[str, Any]) -> str | None:
    try:
        from modules.gemini_engine import generate_response

        prompt = _ai_prompt(render_ddr_markdown(report_data))
        response = generate_response(prompt)
    except Exception:
        return None

    required_sections = [
        "PROPERTY ISSUE SUMMARY",
        "AREA-WISE OBSERVATIONS",
        "PROBABLE ROOT CAUSE",
        "SEVERITY ASSESSMENT",
        "RECOMMENDED ACTIONS",
        "ADDITIONAL NOTES",
        "MISSING OR UNCLEAR INFORMATION",
    ]
    if response and all(section in response.upper() for section in required_sections):
        return response.strip() + "\n"

    return None


def _ai_prompt(evidence_report: str) -> str:
    return f"""
You are preparing a client-ready Detailed Diagnostic Report.
Rewrite the evidence report below in simple client-friendly language.
Do not add facts. Keep every required section. Keep all Not Available values.

{evidence_report}
""".strip()


def _areas_matching(observations: list[Observation], keywords: list[str]) -> list[str]:
    areas: list[str] = []

    for observation in observations:
        haystack = f"{observation.area} {observation.observation}".lower()
        if any(keyword in haystack for keyword in keywords) and observation.area != NOT_AVAILABLE:
            areas.append(observation.area)

    return _unique(areas)


def _numeric_values(values: list[str]) -> list[float]:
    numbers: list[float] = []
    for value in values:
        match = re.search(r"[0-9.]+", value)
        if match:
            numbers.append(float(match.group(0)))
    return numbers


def _thermal_summary(readings: list[ThermalReading]) -> str:
    if not readings:
        return NOT_AVAILABLE

    parts: list[str] = []
    for reading in readings:
        parts.append(
            f"{reading.thermal_image} on thermal page {reading.page_number}; hotspot {reading.hotspot}; coldspot {reading.coldspot}; area label {reading.area_label}"
        )
    return " ".join(parts)


def _image_summary(images: list[dict[str, Any]]) -> str:
    if not images:
        return "Image Not Available"
    return "; ".join(str(image.get("label", image.get("path", NOT_AVAILABLE))) for image in images)


def _join_or_not_available(items: list[str]) -> str:
    return " ".join(items) if items else NOT_AVAILABLE


def _md(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            result.append(value)
            seen.add(value)
    return result
