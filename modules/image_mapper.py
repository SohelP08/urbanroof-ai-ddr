from __future__ import annotations

from typing import Any

from modules.observation_parser import Observation, ThermalReading


def attach_evidence_images(
    observations: list[Observation],
    thermal_readings: list[ThermalReading],
    visual_evidence: list[dict[str, Any]],
    inspection_text: str,
) -> None:
    evidence_by_page = _index_evidence_by_source_page(visual_evidence)
    evidence_by_photo = _index_evidence_by_photo_ref(visual_evidence)

    for reading in thermal_readings:
        thermal_image = _thermal_image_for_page(evidence_by_page, reading.page_number)
        if thermal_image:
            reading.visual_path = thermal_image["path"]

    for index, observation in enumerate(observations):
        if index < len(thermal_readings):
            observation.thermal_readings = [thermal_readings[index]]

        images: list[dict[str, Any]] = []

        for photo_ref in observation.photo_refs[:3]:
            _append_image(
                images,
                evidence_by_photo.get(photo_ref),
                f"Inspection {photo_ref}",
            )

        for reading in observation.thermal_readings[:1]:
            _append_image(
                images,
                _thermal_image_for_page(evidence_by_page, reading.page_number),
                f"Thermal page {reading.page_number}: {reading.thermal_image}",
            )

        observation.images = images


def _index_evidence_by_source_page(
    visual_evidence: list[dict[str, Any]],
) -> dict[tuple[str, int], list[dict[str, Any]]]:
    index: dict[tuple[str, int], list[dict[str, Any]]] = {}

    for item in visual_evidence:
        source = str(item.get("source", "")).lower()
        page_number = int(item.get("page_number", 0))
        if not source or not page_number:
            continue
        index.setdefault((source, page_number), []).append(item)

    return index


def _index_evidence_by_photo_ref(
    visual_evidence: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}

    for item in visual_evidence:
        photo_ref = str(item.get("photo_ref", "")).strip()
        if photo_ref and photo_ref not in index:
            index[photo_ref] = item

    return index


def _thermal_image_for_page(
    evidence_by_page: dict[tuple[str, int], list[dict[str, Any]]],
    page_number: int,
) -> dict[str, Any] | None:
    images = evidence_by_page.get(("thermal", page_number), [])
    if not images:
        return None

    for image in images:
        if str(image.get("image_role", "")).lower() == "thermal":
            return image

    return images[0]


def _append_image(images: list[dict[str, Any]], image: dict[str, Any] | None, label: str) -> None:
    if not image:
        return

    path = image.get("path")
    if not path:
        return

    if any(existing.get("path") == path for existing in images):
        return

    image_copy = dict(image)
    image_copy["label"] = label
    images.append(image_copy)
