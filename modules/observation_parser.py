from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any

from modules.pdf_extractor import clean_extracted_text


NOT_AVAILABLE = "Not Available"


@dataclass
class ThermalReading:
    page_number: int
    thermal_image: str = NOT_AVAILABLE
    hotspot: str = NOT_AVAILABLE
    coldspot: str = NOT_AVAILABLE
    date: str = NOT_AVAILABLE
    device: str = NOT_AVAILABLE
    serial_number: str = NOT_AVAILABLE
    area_label: str = NOT_AVAILABLE
    visual_path: str = ""


@dataclass
class Observation:
    area: str
    observation: str
    source_side: str = NOT_AVAILABLE
    source_page: int | None = None
    photo_refs: list[str] = field(default_factory=list)
    supporting_findings: list[str] = field(default_factory=list)
    thermal_readings: list[ThermalReading] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)


def normalise_space(value: str) -> str:
    value = clean_extracted_text(value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\s*\n\s*", " ", value)
    value = re.sub(r"\s{2,}", " ", value)
    return value.strip(" :-\n\t")


def split_page_blocks(document_text: str) -> list[tuple[int, str]]:
    text = clean_extracted_text(document_text)
    page_pattern = re.compile(r"===== PAGE\s+(\d+)\s+=====\s*", re.IGNORECASE)
    parts = page_pattern.split(text)

    if len(parts) < 3:
        return [(1, text)]

    pages: list[tuple[int, str]] = []
    for index in range(1, len(parts), 2):
        pages.append((int(parts[index]), parts[index + 1]))

    return pages


def parse_property_details(inspection_text: str) -> dict[str, str]:
    pages = split_page_blocks(inspection_text)
    first_pages = "\n".join(page_text for page_number, page_text in pages if page_number <= 2)

    labels = {
        "customer_name": "Customer Name",
        "mobile": "Mobile",
        "email": "Email",
        "address": "Address",
        "property_age": "Property Age (In years)",
        "floors": "Floors",
        "previous_structural_audit": "Previous Structural audit done",
        "previous_repair_work": "Previous Repair work done",
        "inspection_date_time": "Inspection Date and Time",
        "inspected_by": "Inspected By",
        "property_type": "Property Type",
    }

    all_label_values = set(labels.values())
    details: dict[str, str] = {}
    for key, label in labels.items():
        value = _value_after_label_from_lines(first_pages, label, all_label_values)
        details[key] = value if value else NOT_AVAILABLE

    impacted = _impacted_areas(inspection_text)
    details["impacted_areas"] = impacted if impacted else NOT_AVAILABLE
    return details


def parse_checklist_findings(inspection_text: str) -> list[str]:
    text = clean_extracted_text(inspection_text)
    findings: list[str] = []

    if _label_has_value(text, "Leakage during", "All time"):
        findings.append("Leakage timing reported as all time.")
    if _label_has_value(text, "Leakage due to concealed plumbing", "Yes"):
        findings.append("Concealed plumbing leakage is marked Yes.")
    if _label_has_value(
        text,
        "Leakage due to damage in Nahani trap/Brickbat coba under tile flooring",
        "Yes",
    ):
        findings.append("Damage below tile flooring or near the Nahani trap is marked Yes.")
    if _label_has_value(text, "Internal WC/Bath/Balcony leakage observed", "Yes"):
        findings.append("Internal WC/Bath/Balcony leakage is marked Yes.")
    if _label_has_value(text, "Stuctural Condition of RCC Members", "Moderate"):
        findings.append("RCC member condition is marked Moderate.")
    if _label_has_value(text, "Condition of cracks observed on RCC Column and Beam", "Moderate"):
        findings.append("RCC column/beam crack condition is marked Moderate.")
    if _label_has_value(text, "Are there any major or minor cracks observed over external surface", "Moderate"):
        findings.append("External surface crack condition is marked Moderate.")
    if _label_has_value(text, "Algae fungus and Moss observed on external wall", "Moderate"):
        findings.append("Algae/fungus/moss on external wall is marked Moderate.")
    if _label_has_value(text, "Previous Structural audit done", "No"):
        findings.append("Previous structural audit is marked No.")
    if _label_has_value(text, "Previous Repair work done", "No"):
        findings.append("Previous repair work is marked No.")

    return _unique_keep_order(findings)


def parse_observations(inspection_text: str) -> list[Observation]:
    text = clean_extracted_text(inspection_text)
    observations: list[Observation] = []

    observations.extend(_parse_summary_table_observations(text))
    observations.extend(_parse_impacted_area_descriptions(text))

    return _deduplicate_observations(observations)


def parse_thermal_readings(thermal_text: str) -> list[ThermalReading]:
    readings: list[ThermalReading] = []

    for page_number, page_text in split_page_blocks(thermal_text):
        page = normalise_space(page_text)

        if not page:
            continue

        readings.append(
            ThermalReading(
                page_number=page_number,
                thermal_image=_match_value(page, r"Thermal image\s*:\s*([^\s]+)"),
                hotspot=_match_value(page, r"Hotspot\s*:\s*([0-9.]+\s*C)"),
                coldspot=_match_value(page, r"Coldspot\s*:\s*([0-9.]+\s*C)"),
                date=_match_value(page, r"(\d{2}/\d{2}/\d{2,4})"),
                device=_match_value(page, r"Device\s*:\s*(.*?)\s+Serial Number"),
                serial_number=_match_value(page, r"Serial Number\s*:\s*([^\s]+)"),
            )
        )

    return readings


def to_plain_dicts(items: list[Any]) -> list[dict[str, Any]]:
    return [asdict(item) for item in items]


def _parse_impacted_area_descriptions(text: str) -> list[Observation]:
    observations: list[Observation] = []
    page_positions = _page_marker_positions(text)
    pattern = re.compile(
        r"(?P<side>Negative|Positive)\s+side\s+Description\s+"
        r"(?P<description>.*?)\s+"
        r"(?P=side)\s+side\s+photographs\s+"
        r"(?P<photos>.*?)(?=(?:Negative|Positive)\s+side\s+Description|"
        r"Impacted\s+Area\s+\d+|SUMMARY TABLE|Inspection Checklists|\Z)",
        re.IGNORECASE | re.DOTALL,
    )

    for match in pattern.finditer(text):
        raw_description = normalise_space(match.group("description"))
        if not raw_description:
            continue

        source_page = _page_for_position(page_positions, match.start())
        photo_refs = _extract_photo_refs(match.group("photos"))
        observation = Observation(
            area=_infer_area(raw_description),
            observation=_client_observation(raw_description),
            source_side=f"{match.group('side').title()} side",
            source_page=source_page,
            photo_refs=photo_refs,
            supporting_findings=[],
        )
        observations.append(observation)

    return observations


def _parse_summary_table_observations(text: str) -> list[Observation]:
    start = text.lower().find("summary table")
    if start == -1:
        return []

    summary_text = text[start:]
    observations: list[Observation] = []
    pattern = re.compile(
        r"(?m)^\s*(\d+(?:\.\d+)?)\s*$\s*"
        r"(Observed.*?)(?=^\s*\d+(?:\.\d+)?\s*$|=====|\Z)",
        re.IGNORECASE | re.DOTALL,
    )

    for match in pattern.finditer(summary_text):
        raw_description = normalise_space(match.group(2))
        if not raw_description.lower().startswith("observed"):
            continue

        observations.append(
            Observation(
                area=_infer_area(raw_description),
                observation=_sentence_case(raw_description),
                source_side="Summary table",
                source_page=10,
                photo_refs=[],
                supporting_findings=[],
            )
        )

    return observations


def _deduplicate_observations(observations: list[Observation]) -> list[Observation]:
    merged: dict[str, Observation] = {}

    for observation in observations:
        key = _dedupe_key(observation.area, observation.observation)

        if key not in merged:
            observation.supporting_findings = _supporting_findings(observation)
            merged[key] = observation
            continue

        existing = merged[key]
        extra_findings = _extra_findings(existing.supporting_findings)
        if observation.observation != existing.observation:
            extra_findings.append(f"Additional source wording: {observation.observation}")
        existing.photo_refs = _sort_photo_refs(existing.photo_refs + observation.photo_refs)
        if observation.source_page and observation.source_page != existing.source_page:
            extra_findings.append(f"Also referenced on inspection page {observation.source_page}.")
        existing.supporting_findings = _unique_keep_order(
            _supporting_findings(existing) + extra_findings
        )

    return list(merged.values())


def _supporting_findings(observation: Observation) -> list[str]:
    findings: list[str] = []

    if observation.source_side != NOT_AVAILABLE:
        findings.append(f"Inspection source: {observation.source_side}.")
    if observation.source_page:
        findings.append(f"Inspection page: {observation.source_page}.")
    if observation.photo_refs:
        findings.append(f"Photo references: {', '.join(observation.photo_refs)}.")

    return findings


def _infer_area(description: str) -> str:
    text = description.lower()

    if re.search(r"flat\s+no\.?\s*203", text):
        return "Flat No. 203 Bathrooms"
    if "parking" in text:
        return "Parking Area"
    if "external wall" in text:
        return "External Wall"
    if "common bathroom" in text:
        return "Common Bathroom"
    if "mb bathroom" in text or "master bedroom bathroom" in text:
        return "Master Bedroom Bathroom"
    if "master bedroom" in text:
        return "Master Bedroom"
    if "kitchen" in text:
        return "Kitchen"
    if "hall" in text:
        return "Hall"
    if "bedroom" in text:
        return "Common Bedroom"
    if "bathroom" in text:
        return "Bathroom"

    return NOT_AVAILABLE


def _client_observation(description: str) -> str:
    area = _infer_area(description)
    text = _fix_common_terms(description)
    lower_text = text.lower()

    if lower_text.strip() == "master bedroom bathroom":
        return "Master Bedroom Bathroom condition noted; exact defect description is Not Available."
    if "skirting level" in lower_text and "damp" in lower_text:
        return f"Dampness observed at skirting level of {area}."
    if "ceiling" in lower_text and "damp" in lower_text:
        return f"Dampness observed at ceiling of {area}."
    if "tile" in lower_text and ("hollowness" in lower_text or "hollow" in lower_text):
        return f"Tile hollowness observed in {area}."
    if "tile joint" in lower_text or "tile joints" in lower_text:
        return f"Open or gapped tile joints observed in {area}."
    if "plumbing issue" in lower_text and "tile" in lower_text:
        return f"Plumbing issue and tile joint gaps observed in {area}."
    if "seepage" in lower_text or "leakage" in lower_text:
        return f"Leakage/seepage observed in {area}."
    if "crack" in lower_text and "duct" in lower_text:
        return f"External wall crack and duct issue observed near {area}."
    if "crack" in lower_text:
        return f"Cracks observed at {area}."
    if "efflorescence" in lower_text:
        return f"Dampness and efflorescence observed in {area}."

    return _sentence_case(text)


def _fix_common_terms(value: str) -> str:
    value = value.replace("damness", "dampness").replace("Damness", "Dampness")
    value = value.replace("hollow sond", "hollow sound")
    value = value.replace("Stuctural", "Structural")
    return value


def _sentence_case(value: str) -> str:
    cleaned = _fix_common_terms(normalise_space(value))
    if not cleaned:
        return NOT_AVAILABLE
    if cleaned.endswith("."):
        return cleaned[0].upper() + cleaned[1:]
    return cleaned[0].upper() + cleaned[1:] + "."


def _extract_photo_refs(text: str) -> list[str]:
    refs = [f"Photo {match}" for match in re.findall(r"\bPhoto\s+(\d+)\b", text, re.IGNORECASE)]
    return _sort_photo_refs(refs)


def _sort_photo_refs(refs: list[str]) -> list[str]:
    unique_refs = _unique_keep_order(refs)
    return sorted(unique_refs, key=lambda ref: int(re.search(r"\d+", ref).group(0)))


def _unique_keep_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for value in values:
        if value not in seen:
            result.append(value)
            seen.add(value)

    return result


def _dedupe_key(area: str, observation: str) -> str:
    haystack = f"{area} {observation}".lower()

    if "parking" in haystack and any(word in haystack for word in ["leak", "seepage"]):
        issue = "parking leakage"
    elif "skirting" in haystack and "damp" in haystack:
        issue = "skirting dampness"
    elif "wall" in haystack and "damp" in haystack:
        issue = "wall dampness efflorescence"
    elif "ceiling" in haystack and any(word in haystack for word in ["damp", "leak", "seepage"]):
        issue = "ceiling dampness"
    elif "tile" in haystack and any(word in haystack for word in ["joint", "gap", "hollow", "plumbing"]):
        issue = "tile joint defect"
    elif "exact defect description is not available" in haystack and "bathroom" in haystack:
        issue = "tile joint defect"
    elif any(word in haystack for word in ["external wall", "external surface"]) and any(word in haystack for word in ["crack", "duct"]):
        issue = "external crack duct"
    elif "efflorescence" in haystack or ("wall surface" in haystack and "damp" in haystack):
        issue = "wall dampness efflorescence"
    else:
        issue = re.sub(r"[^a-z0-9]+", " ", observation).strip()

    raw = f"{area} {issue}".lower()
    return re.sub(r"[^a-z0-9]+", " ", raw).strip()


def _extra_findings(findings: list[str]) -> list[str]:
    return [
        finding
        for finding in findings
        if finding.startswith("Additional source wording") or finding.startswith("Also referenced")
    ]


def _page_marker_positions(text: str) -> list[tuple[int, int]]:
    return [
        (match.start(), int(match.group(1)))
        for match in re.finditer(r"===== PAGE\s+(\d+)\s+=====", text, re.IGNORECASE)
    ]


def _page_for_position(page_positions: list[tuple[int, int]], position: int) -> int | None:
    current_page = None
    for marker_position, page_number in page_positions:
        if marker_position > position:
            break
        current_page = page_number
    return current_page


def _value_after_label(text: str, label: str) -> str:
    pattern = re.compile(rf"{re.escape(label)}\s*:?\s*(.*?)(?=\n\s*\S|\Z)", re.IGNORECASE | re.DOTALL)
    match = pattern.search(text)
    if not match:
        return ""

    value = normalise_space(match.group(1))
    return value


def _value_after_label_from_lines(text: str, label: str, all_labels: set[str]) -> str:
    lines = [line.strip() for line in text.splitlines()]
    normalised_labels = {_normalise_label(item) for item in all_labels}
    target = _normalise_label(label)

    for index, line in enumerate(lines):
        if not line:
            continue

        line_label = _normalise_label(line)
        if line_label == target or line_label.startswith(target + " "):
            value = ""
            if ":" in line:
                value = line.split(":", 1)[1].strip()

            if value:
                return value

            for next_line in lines[index + 1 :]:
                if not next_line:
                    continue
                if _normalise_label(next_line) in normalised_labels:
                    return ""
                if next_line.endswith(":") and _normalise_label(next_line[:-1]) in normalised_labels:
                    return ""
                return next_line.strip(" :")

    return ""


def _impacted_areas(text: str) -> str:
    match = re.search(
        r"Impacted Areas/Rooms\s*(.*?)(?=Impacted Area\s+Impacted Area|Impacted Area\s+\d+)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return ""
    return normalise_space(match.group(1))


def _normalise_label(value: str) -> str:
    value = value.strip().rstrip(":")
    value = re.sub(r"\s+", " ", value)
    return value.lower()


def _label_has_value(text: str, label: str, expected: str) -> bool:
    index = text.lower().find(label.lower())
    if index == -1:
        return False

    window = normalise_space(text[index : index + 350]).lower()
    return expected.lower() in window


def _match_value(text: str, pattern: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return NOT_AVAILABLE
    return normalise_space(match.group(1))
