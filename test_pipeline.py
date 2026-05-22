from __future__ import annotations

import argparse
from pathlib import Path

from modules.pipeline import DEFAULT_INSPECTION_PDF, DEFAULT_THERMAL_PDF, run_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a DDR report from inspection and thermal PDFs.")
    parser.add_argument("--inspection-pdf", type=Path, default=DEFAULT_INSPECTION_PDF)
    parser.add_argument("--thermal-pdf", type=Path, default=DEFAULT_THERMAL_PDF)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_pipeline(args.inspection_pdf, args.thermal_pdf)
