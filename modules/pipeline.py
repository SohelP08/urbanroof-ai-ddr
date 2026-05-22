from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

from modules.ddr_generator import (
    build_ddr_report,
    render_ddr_markdown,
    serialise_report_data,
)
from modules.html_report import generate_html_report
from modules.pdf_extractor import extract_text_from_pdf, extract_visual_evidence
from modules.pdf_report import generate_pdf_report
from modules.utils import save_text_to_file


DEFAULT_INSPECTION_PDF = Path("data/input/Sample Report.pdf")
DEFAULT_THERMAL_PDF = Path("data/input/Thermal Images.pdf")
TEXT_DIR = Path("data/extracted_text")
EXTRACTED_IMAGE_DIR = Path("data/extracted_images")
OUTPUT_DIR = Path("data/output")


def run_pipeline(
    inspection_pdf: Path = DEFAULT_INSPECTION_PDF,
    thermal_pdf: Path = DEFAULT_THERMAL_PDF,
) -> dict[str, Path | str]:
    _ensure_inputs_exist(inspection_pdf, thermal_pdf)
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    EXTRACTED_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    run_id = _new_run_id()
    run_image_dir = EXTRACTED_IMAGE_DIR / run_id

    print("Extracting inspection report text...")
    inspection_text = extract_text_from_pdf(inspection_pdf)
    inspection_text_path = TEXT_DIR / "inspection_text.txt"
    save_text_to_file(inspection_text, inspection_text_path)

    print("Extracting thermal report text...")
    thermal_text = extract_text_from_pdf(thermal_pdf)
    thermal_text_path = TEXT_DIR / "thermal_text.txt"
    save_text_to_file(thermal_text, thermal_text_path)

    print("Extracting embedded source images...")
    visual_evidence = extract_visual_evidence(
        inspection_pdf=inspection_pdf,
        thermal_pdf=thermal_pdf,
        output_folder=run_image_dir,
    )

    print("Building structured DDR evidence model...")
    report_data = build_ddr_report(
        inspection_text=inspection_text,
        thermal_text=thermal_text,
        visual_evidence=visual_evidence,
    )

    print("Writing final DDR outputs...")
    txt_output_path = OUTPUT_DIR / "final_ddr.txt"
    html_output_path = OUTPUT_DIR / "final_ddr.html"
    pdf_output_path = OUTPUT_DIR / "final_ddr.pdf"
    json_output_path = OUTPUT_DIR / "final_ddr_data.json"

    save_text_to_file(render_ddr_markdown(report_data), txt_output_path)
    generate_html_report(report_data, html_output_path)
    generate_pdf_report(report_data, pdf_output_path)
    json_output_path.write_text(
        json.dumps(serialise_report_data(report_data), indent=2),
        encoding="utf-8",
    )

    print("DDR pipeline completed successfully.")
    print(f"Text report: {txt_output_path}")
    print(f"HTML report: {html_output_path}")
    print(f"PDF report: {pdf_output_path}")
    print(f"Evidence JSON: {json_output_path}")

    return {
        "inspection_text": inspection_text_path,
        "thermal_text": thermal_text_path,
        "txt_report": txt_output_path,
        "html_report": html_output_path,
        "pdf_report": pdf_output_path,
        "json_report": json_output_path,
        "evidence_dir": run_image_dir,
        "run_id": run_id,
    }


def _ensure_inputs_exist(inspection_pdf: Path, thermal_pdf: Path) -> None:
    missing = [str(path) for path in [inspection_pdf, thermal_pdf] if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing required input file(s): " + ", ".join(missing))


def _new_run_id() -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    suffix = uuid4().hex[:8]
    return f"run_{timestamp}_{suffix}"
