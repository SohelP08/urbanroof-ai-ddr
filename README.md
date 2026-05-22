# UrbanRoof AI DDR Generator

UrbanRoof AI DDR Generator converts an Inspection Report PDF and a Thermal Report PDF into a structured Detailed Diagnostic Report (DDR). It extracts document text, collects supporting images, parses inspection observations and thermal readings, connects evidence to each finding, and exports the final report in TXT, HTML, PDF, and JSON formats.

The project is designed for grounded reporting. If information is missing in the source PDFs, the generated DDR marks it as `Not Available` instead of inventing details.

---

## Key Features

- Extracts text from inspection and thermal PDFs with PyMuPDF.
- Cleans common PDF text encoding artifacts.
- Extracts labelled inspection photos using nearby `Photo N` captions.
- Extracts thermal and visible images from thermal report pages.
- Parses customer/property details, impacted areas, checklist values, observations, photo references, and thermal readings.
- Deduplicates repeated inspection findings.
- Maps inspection and thermal evidence images to area-wise observations.
- Generates a structured evidence model for downstream use.
- Creates client-ready TXT, HTML, PDF, and JSON outputs.
- Provides a Streamlit web interface for sample files and user-uploaded PDFs.
- Supports deterministic report generation without requiring an API key.
- Includes an optional OpenRouter-compatible LLM layer for rewriting grounded report text.

---

## Project Workflow

```text
Inspection PDF
    |
    |--> Text extraction
    |--> Inspection photo extraction and Photo N mapping
    |
    +--------------------+
                         |
                         v
                Observation parsing
                         |
                         v
Thermal PDF              |
    |                    |
    |--> Text extraction |
    |--> Thermal image extraction
    |                    |
    +--------------------+
                         |
                         v
                Evidence image mapping
                         |
                         v
                DDR evidence model
                         |
                         v
          TXT + HTML + PDF + JSON outputs
```

---

## Tech Stack

- Python
- PyMuPDF (`pymupdf`)
- Pillow
- ReportLab
- Markdown
- Streamlit
- OpenAI SDK with OpenRouter base URL
- python-dotenv
- JSON
- HTML/CSS

---

## Installation

### 1. Clone the repository

```bash
git clone <your_repo_url>
cd urbanroof-ai-ddr
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the virtual environment

Windows:

```bash
venv\Scripts\activate
```

Linux/Mac:

```bash
source venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Environment Variables

Create a `.env` file in the project root if you want to use the optional LLM rewrite layer.

```env
OPENROUTER_API_KEY=your_api_key_here
DDR_MODEL=openai/gpt-oss-20b:free
```

Notes:

- `OPENROUTER_API_KEY` is optional for the default deterministic pipeline.
- `DDR_MODEL` is optional. If it is not set, the code uses `openai/gpt-oss-20b:free`.
- The deterministic report pipeline works without external API calls.

---

## Input Files

By default, the command-line pipeline uses:

```text
data/input/Sample Report.pdf
data/input/Thermal Images.pdf
```

The Streamlit app can use these sample PDFs or accept uploaded PDFs. Uploaded files are saved under:

```text
data/uploads/
```

---

## Run the Pipeline

Generate the DDR using the default sample PDFs:

```bash
python test_pipeline.py
```

Generate the DDR using custom PDFs:

```bash
python test_pipeline.py --inspection-pdf "path/to/inspection.pdf" --thermal-pdf "path/to/thermal.pdf"
```

The script calls `modules.pipeline.run_pipeline()`, which performs extraction, parsing, evidence mapping, DDR generation, and output export.

---

## Run the Streamlit App

Start the web interface:

```bash
streamlit run app.py
```

The app supports:

- Using the sample Inspection Report and Thermal Report.
- Uploading custom inspection and thermal PDFs.
- Generating the DDR from the browser.
- Previewing the HTML report.
- Downloading the PDF, HTML, TXT, and JSON outputs.
- Viewing the generated DDR text.

---

## Generated Outputs

After a successful run, the pipeline writes:

```text
data/output/final_ddr.txt
data/output/final_ddr.html
data/output/final_ddr.pdf
data/output/final_ddr_data.json
data/extracted_text/inspection_text.txt
data/extracted_text/thermal_text.txt
data/extracted_images/run_<timestamp>_<id>/
```

Output details:

- `final_ddr.txt`: Markdown-style DDR text.
- `final_ddr.html`: Styled client-facing HTML report with embedded images.
- `final_ddr.pdf`: Downloadable PDF report with cover page, sections, tables, and evidence images.
- `final_ddr_data.json`: Structured report data for debugging, review, or integration.
- `inspection_text.txt`: Extracted text from the inspection PDF.
- `thermal_text.txt`: Extracted text from the thermal PDF.
- `run_<timestamp>_<id>/`: Extracted inspection and thermal evidence images for that run.

The main report files in `data/output/` are overwritten on each run. Extracted images are stored in a new run-specific folder.

---

## Project Structure

```text
urbanroof-ai-ddr/
|
|-- app.py
|-- test_pipeline.py
|-- requirements.txt
|-- README.md
|
|-- modules/
|   |-- pipeline.py
|   |-- pdf_extractor.py
|   |-- observation_parser.py
|   |-- image_mapper.py
|   |-- ddr_generator.py
|   |-- html_report.py
|   |-- pdf_report.py
|   |-- gemini_engine.py
|   |-- report_generator.py
|   |-- utils.py
|
|-- data/
|   |-- input/
|   |-- uploads/
|   |-- assets/
|   |-- extracted_text/
|   |-- extracted_images/
|   |-- output/
```

---

## Module Responsibilities

### `app.py`

Provides the Streamlit web interface. It lets users choose sample PDFs or upload custom PDFs, runs the DDR pipeline, previews the HTML report, and exposes download buttons for generated files.

### `test_pipeline.py`

Provides a command-line entry point for running the complete pipeline. It supports default sample PDFs and optional custom PDF paths through command-line arguments.

### `modules/pipeline.py`

Orchestrates the complete workflow:

1. Validates that both input PDFs exist.
2. Creates required output folders.
3. Extracts inspection and thermal text.
4. Extracts visual evidence images.
5. Builds the DDR evidence model.
6. Writes TXT, HTML, PDF, and JSON outputs.
7. Returns output paths for the app and CLI.

### `modules/pdf_extractor.py`

Handles PDF extraction:

- Reads text page by page.
- Adds page markers such as `===== PAGE 1 =====`.
- Cleans common PDF extraction artifacts.
- Extracts inspection images and maps them to nearby `Photo N` labels.
- Extracts thermal and visible image pairs from thermal report pages.
- Provides fallback embedded image extraction utilities.

### `modules/observation_parser.py`

Parses structured information from extracted text:

- Property and customer details.
- Impacted areas.
- Checklist findings.
- Summary table observations.
- Positive/negative side descriptions.
- Photo references.
- Thermal readings such as image name, hotspot, coldspot, date, device, and serial number.

Missing values are normalized to:

```text
Not Available
```

### `modules/image_mapper.py`

Connects extracted image evidence to parsed findings:

- Indexes images by source page.
- Indexes inspection photos by `Photo N` reference.
- Attaches matching inspection photos to observations.
- Attaches thermal images to thermal readings.
- Prevents duplicate image assignment inside the same observation.

### `modules/ddr_generator.py`

Builds the final report model:

- Property issue summary.
- Area-wise observations.
- Thermal support.
- Image references.
- Probable root causes.
- Severity assessment.
- Recommended actions.
- Additional notes.
- Missing or unclear information.
- Conflict checking between source documents.

It also renders the structured model into Markdown-style text and serializes it to JSON.

### `modules/html_report.py`

Generates a self-contained HTML report:

- Uses the UrbanRoof logo from `data/assets/logo.png` when available.
- Embeds evidence images as base64 data URLs.
- Builds report sections, metadata blocks, observations, tables, image grids, and missing-information notes.
- Includes a Markdown backup comment inside the generated HTML.

### `modules/pdf_report.py`

Generates the client-ready PDF report using ReportLab:

- Cover page.
- Disclaimer.
- Table of contents.
- General information.
- Property issue summary.
- Area-wise observations.
- Evidence images.
- Root cause analysis.
- Severity table.
- Recommended actions.
- Additional notes.
- Missing information.
- Header/footer branding.

### `modules/gemini_engine.py`

Provides the optional OpenRouter-compatible chat completion layer. It reads `OPENROUTER_API_KEY` from `.env` and uses the OpenAI SDK with:

```text
https://openrouter.ai/api/v1
```

The deterministic pipeline does not require this module to call an API.

### `modules/utils.py`

Contains small shared utility functions, such as saving text files.

---

## DDR Report Sections

Generated reports include:

1. General Information
2. Property Issue Summary
3. Area-wise Observations
4. Probable Root Cause
5. Severity Assessment
6. Recommended Actions
7. Additional Notes
8. Missing or Unclear Information

The TXT output uses Markdown-style headings and tables. The HTML and PDF outputs use the same structured report data but render it in client-friendly formats.

---

## Reliability and Safety Choices

This project is intentionally designed to reduce hallucinated or unsupported reporting.

Implemented safeguards:

- Uses source PDF text and extracted evidence as the ground truth.
- Marks missing values as `Not Available`.
- Does not invent unavailable customer, contact, location, crack dimension, or moisture meter data.
- Merges duplicate findings before final report generation.
- Keeps inspection evidence, thermal evidence, and image references traceable.
- Uses deterministic fallback reporting by default.
- Restricts the optional LLM layer to rewriting already-grounded report text.
- Adds missing-information notes for unsupported measurements and unclear source details.
- Includes conflict checking for empty or unreadable source documents.

---

## Limitations

- OCR is not implemented for scanned or image-only PDFs.
- Thermal room/area labels may be unavailable if the source PDF does not contain them as extractable text.
- Image mapping depends on visible `Photo N` captions and nearby PDF image placement.
- Thermal readings are parsed from text; the project does not perform independent thermal image analysis.
- The DDR does not replace destructive testing, moisture meter verification, plumbing testing, structural calculations, or qualified site judgement.
- The current parser is tuned for the provided inspection and thermal report style.

---

## Troubleshooting

### `FileNotFoundError` for input PDFs

Make sure these files exist when using the default command:

```text
data/input/Sample Report.pdf
data/input/Thermal Images.pdf
```

Or pass custom paths:

```bash
python test_pipeline.py --inspection-pdf "path/to/inspection.pdf" --thermal-pdf "path/to/thermal.pdf"
```

### Streamlit app does not generate a report

Check that both PDFs are selected. The app disables report generation until both the inspection PDF and thermal PDF are available.

### Images do not appear in the final report

Possible causes:

- The PDF does not contain extractable embedded images.
- `Photo N` captions are missing or too far from the image.
- The thermal PDF image format does not match the expected visible/thermal image structure.

### API key error

The default pipeline does not need an API key. If you call the optional LLM layer, set:

```env
OPENROUTER_API_KEY=your_api_key_here
```

---

## Future Improvements

- OCR support for scanned PDFs.
- Layout-aware table extraction.
- More flexible report-template support.
- Interactive correction UI for area labels and image mapping.
- Moisture meter data integration.
- Better thermal-to-room correlation.
- Visual defect classification.
- AI-assisted image relevance scoring.
- Automated regression tests with sample PDFs.

---

## Loom Video Outline

1. Show the input Inspection Report PDF and Thermal Report PDF.
2. Run `python test_pipeline.py`.
3. Show generated files in `data/output/`.
4. Open the generated HTML report.
5. Open the generated PDF report.
6. Explain text extraction from both PDFs.
7. Explain inspection photo and thermal image extraction.
8. Explain observation parsing and duplicate merging.
9. Explain evidence mapping by photo references and thermal pages.
10. Explain DDR generation sections.
11. Demonstrate `Not Available` handling for missing data.
12. Show the Streamlit app workflow.
13. Discuss limitations and future improvements.

---

## Author

Sohel Patel
