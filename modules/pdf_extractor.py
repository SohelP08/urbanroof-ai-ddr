from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Iterable

import fitz


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True)
class VisualEvidence:
    source: str
    page_number: int
    path: str
    label: str
    kind: str = "embedded_image"
    photo_ref: str = ""
    image_role: str = ""
    sort_index: int = 0


def clean_extracted_text(text: str) -> str:
    """Clean common PDF extraction artifacts without changing the meaning."""
    replacements = {
        "\u00c2\u00b0C": " C",
        "\u00b0C": " C",
        "\u00e2\u20ac\u201c": "-",
        "\u00e2\u20ac\u2018": "-",
        "\u00e2\u20ac\u2122": "'",
        "\u00e2\u20ac\u0153": '"',
        "\u00e2\u20ac\u009d": '"',
        "\u00a0": " ",
    }

    cleaned = text
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)

    return cleaned


def extract_pages_from_pdf(pdf_path: str | Path) -> list[PageText]:
    pdf_path = Path(pdf_path)
    pages: list[PageText] = []

    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            text = clean_extracted_text(page.get_text())
            pages.append(
                PageText(
                    page_number=page_index + 1,
                    text=text,
                )
            )

    return pages


def extract_text_from_pdf(pdf_path: str | Path) -> str:
    text_chunks = []

    for page in extract_pages_from_pdf(pdf_path):
        text_chunks.append(f"\n\n===== PAGE {page.page_number} =====\n{page.text}")

    return "".join(text_chunks).strip()


def render_pdf_pages(
    pdf_path: str | Path,
    output_folder: str | Path,
    source_label: str,
    pages: Iterable[int] | None = None,
    dpi: int = 96,
) -> list[dict]:
    """Render PDF pages as client-viewable evidence images.

    Rendering the full page keeps the original photo labels and thermal readings
    together, which is safer than extracting hundreds of low-level PDF image
    fragments with no context.
    """
    pdf_path = Path(pdf_path)
    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    page_filter = set(pages) if pages is not None else None
    scale = dpi / 72
    matrix = fitz.Matrix(scale, scale)
    safe_source = source_label.lower().replace(" ", "_")
    evidence: list[VisualEvidence] = []

    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            page_number = page_index + 1

            if page_filter is not None and page_number not in page_filter:
                continue

            image_path = output_folder / f"{safe_source}_page_{page_number:02d}.png"
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            pixmap.save(image_path)

            evidence.append(
                VisualEvidence(
                    source=safe_source,
                    page_number=page_number,
                    path=str(image_path),
                    label=f"{source_label.title()} page {page_number}",
                    kind="page_render",
                )
            )

    return [asdict(item) for item in evidence]


def extract_visual_evidence(
    inspection_pdf: str | Path,
    thermal_pdf: str | Path,
    output_folder: str | Path,
) -> list[dict]:
    evidence: list[dict] = []
    evidence.extend(extract_labeled_inspection_images(inspection_pdf, output_folder))
    evidence.extend(extract_thermal_images(thermal_pdf, output_folder))
    return evidence


def extract_images_from_pdf(
    pdf_path: str | Path,
    output_folder: str | Path,
    source_label: str = "document",
) -> list[str]:
    """Backward-compatible wrapper used by the older pipeline."""
    evidence = extract_embedded_images(pdf_path, output_folder, source_label)
    return [item["path"] for item in evidence]


def extract_labeled_inspection_images(
    pdf_path: str | Path,
    output_folder: str | Path,
) -> list[dict]:
    """Extract embedded inspection photos and label them by nearby Photo N text.

    The inspection report contains real image objects on the observation pages.
    Mapping those objects to their visible ``Photo N`` captions is safer than
    using whole-page screenshots, because the final DDR can attach the exact
    source photo under the matching observation.
    """
    pdf_path = Path(pdf_path)
    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    evidence: list[VisualEvidence] = []
    seen_photo_refs: set[str] = set()

    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            page_number = page_index + 1
            image_blocks = _candidate_image_blocks(page)
            if not image_blocks:
                continue

            used_image_indexes: set[int] = set()
            for photo_ref, label_bbox in _photo_label_lines(page):
                if photo_ref in seen_photo_refs:
                    continue

                image_index = _nearest_captioned_image(
                    image_blocks=image_blocks,
                    label_bbox=label_bbox,
                    used_image_indexes=used_image_indexes,
                )
                if image_index is None:
                    continue

                image_block = image_blocks[image_index]
                used_image_indexes.add(image_index)
                seen_photo_refs.add(photo_ref)

                photo_number = int(re.search(r"\d+", photo_ref).group(0))
                image_path = _save_image_block(
                    image_block,
                    output_folder / f"inspection_photo_{photo_number:03d}.{image_block['ext']}",
                )
                evidence.append(
                    VisualEvidence(
                        source="inspection",
                        page_number=page_number,
                        path=str(image_path),
                        label=f"{photo_ref} (inspection page {page_number})",
                        photo_ref=photo_ref,
                        image_role="inspection_photo",
                        sort_index=photo_number,
                    )
                )

    return [asdict(item) for item in sorted(evidence, key=lambda item: item.sort_index)]


def extract_thermal_images(
    pdf_path: str | Path,
    output_folder: str | Path,
) -> list[dict]:
    """Extract the large visible and thermal images from each thermal page."""
    pdf_path = Path(pdf_path)
    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    evidence: list[VisualEvidence] = []

    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            page_number = page_index + 1
            image_blocks = [
                block
                for block in _candidate_image_blocks(page, min_display_area=10000)
                if block["ext"].lower() in {"jpg", "jpeg"}
            ]
            image_blocks.sort(key=lambda block: (_bbox(block)[1], _bbox(block)[0]))

            for role_index, image_block in enumerate(image_blocks[:2]):
                role = "thermal" if role_index == 0 else "visible"

                image_path = _save_image_block(
                    image_block,
                    output_folder / f"thermal_page_{page_number:02d}_{role}.{image_block['ext']}",
                )
                evidence.append(
                    VisualEvidence(
                        source="thermal",
                        page_number=page_number,
                        path=str(image_path),
                        label=f"Thermal report page {page_number} {role} image",
                        image_role=role,
                        sort_index=(page_number * 10) + role_index,
                    )
                )

    return [asdict(item) for item in evidence]


def extract_embedded_images(
    pdf_path: str | Path,
    output_folder: str | Path,
    source_label: str = "document",
) -> list[dict]:
    """Generic embedded-image extractor used as a fallback by old callers."""
    pdf_path = Path(pdf_path)
    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)
    safe_source = source_label.lower().replace(" ", "_")
    evidence: list[VisualEvidence] = []

    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            page_number = page_index + 1
            for image_index, image_block in enumerate(_candidate_image_blocks(page), start=1):
                image_path = _save_image_block(
                    image_block,
                    output_folder / f"{safe_source}_page_{page_number:02d}_image_{image_index:02d}.{image_block['ext']}",
                )
                evidence.append(
                    VisualEvidence(
                        source=safe_source,
                        page_number=page_number,
                        path=str(image_path),
                        label=f"{source_label.title()} page {page_number} image {image_index}",
                        sort_index=(page_number * 100) + image_index,
                    )
                )

    return [asdict(item) for item in evidence]


def _candidate_image_blocks(
    page: fitz.Page,
    min_display_area: float = 2500,
) -> list[dict]:
    blocks: list[dict] = []

    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 1:
            continue

        bbox = _bbox(block)
        display_area = max(0, bbox[2] - bbox[0]) * max(0, bbox[3] - bbox[1])
        if display_area < min_display_area:
            continue

        ext = str(block.get("ext", "")).lower()
        if ext == "png" and bbox[1] < 80:
            continue

        if not block.get("image"):
            continue

        blocks.append(block)

    return blocks


def _photo_label_lines(page: fitz.Page) -> list[tuple[str, tuple[float, float, float, float]]]:
    labels: list[tuple[str, tuple[float, float, float, float]]] = []

    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue

        for line in block.get("lines", []):
            line_text = " ".join(span.get("text", "") for span in line.get("spans", []))
            for match in re.finditer(r"\bPhoto\s+(\d+)\b", line_text, re.IGNORECASE):
                photo_ref = f"Photo {int(match.group(1))}"
                labels.append((photo_ref, tuple(line["bbox"])))

    labels.sort(key=lambda item: (_bbox_from_tuple(item[1])[1], _bbox_from_tuple(item[1])[0], _photo_number(item[0])))
    return labels


def _nearest_captioned_image(
    image_blocks: list[dict],
    label_bbox: tuple[float, float, float, float],
    used_image_indexes: set[int],
) -> int | None:
    label_x0, label_y0, label_x1, label_y1 = label_bbox
    label_center_x = (label_x0 + label_x1) / 2
    best_index: int | None = None
    best_score: float | None = None

    for index, image_block in enumerate(image_blocks):
        if index in used_image_indexes:
            continue

        image_x0, image_y0, image_x1, image_y1 = _bbox(image_block)
        image_center_x = (image_x0 + image_x1) / 2
        image_width = max(1, image_x1 - image_x0)
        horizontal_distance = abs(label_center_x - image_center_x)
        if horizontal_distance > max(45, image_width * 0.65):
            continue

        if image_y1 <= label_y0:
            vertical_gap = label_y0 - image_y1
            direction_penalty = 0
        elif image_y0 >= label_y1:
            vertical_gap = image_y0 - label_y1
            direction_penalty = 12
        else:
            vertical_gap = 0
            direction_penalty = 20

        if vertical_gap > 45:
            continue

        score = vertical_gap + direction_penalty + (horizontal_distance * 0.03)
        if best_score is None or score < best_score:
            best_index = index
            best_score = score

    return best_index


def _save_image_block(image_block: dict, image_path: Path) -> Path:
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(image_block["image"])
    return image_path


def _bbox(block: dict) -> tuple[float, float, float, float]:
    return _bbox_from_tuple(block.get("bbox", (0, 0, 0, 0)))


def _bbox_from_tuple(value: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    return (float(value[0]), float(value[1]), float(value[2]), float(value[3]))


def _photo_number(photo_ref: str) -> int:
    match = re.search(r"\d+", photo_ref)
    return int(match.group(0)) if match else 0
