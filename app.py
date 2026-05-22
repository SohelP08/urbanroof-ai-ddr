from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from modules.pipeline import DEFAULT_INSPECTION_PDF, DEFAULT_THERMAL_PDF, run_pipeline


UPLOAD_DIR = Path("data/uploads")
LOGO_PATH = Path("data/assets/logo.png")


def _save_upload(uploaded_file, filename: str) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / filename
    path.write_bytes(uploaded_file.getbuffer())
    return path


def _download_file(path: Path, label: str, file_name: str, mime: str) -> None:
    st.download_button(
        label,
        path.read_bytes(),
        file_name=file_name,
        mime=mime,
        use_container_width=True,
    )


st.set_page_config(
    page_title="UrbanRoof DDR Generator",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else None,
    layout="wide",
)

st.markdown(
    """
    <style>
        .block-container { padding-top: 1.8rem; }
        [data-testid="stSidebar"] { background: #f4f7fb; }
        .stButton > button, .stDownloadButton > button {
            border-radius: 4px;
            font-weight: 700;
        }
        .stButton > button[kind="primary"] {
            background: #d3382f;
            border-color: #d3382f;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

top_left, top_right = st.columns([0.68, 0.32], vertical_alignment="center")
with top_left:
    st.title("UrbanRoof DDR Generator")
    st.caption("Detailed Diagnostic Report from inspection and thermal PDFs")
with top_right:
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), width=220)

with st.sidebar:
    st.header("Input Documents")
    source = st.radio(
        "Source",
        ["Use sample files", "Upload custom files"],
        horizontal=False,
    )

    inspection_pdf = DEFAULT_INSPECTION_PDF
    thermal_pdf = DEFAULT_THERMAL_PDF

    if source == "Use sample files":
        st.success("Sample Inspection Report and Thermal Report selected.")
        with st.expander("Sample files", expanded=True):
            st.write(f"Inspection: `{DEFAULT_INSPECTION_PDF.name}`")
            st.write(f"Thermal: `{DEFAULT_THERMAL_PDF.name}`")
            if DEFAULT_INSPECTION_PDF.exists():
                _download_file(
                    DEFAULT_INSPECTION_PDF,
                    "Download sample inspection PDF",
                    DEFAULT_INSPECTION_PDF.name,
                    "application/pdf",
                )
            if DEFAULT_THERMAL_PDF.exists():
                _download_file(
                    DEFAULT_THERMAL_PDF,
                    "Download sample thermal PDF",
                    DEFAULT_THERMAL_PDF.name,
                    "application/pdf",
                )
    else:
        inspection_upload = st.file_uploader("Inspection Report PDF", type=["pdf"])
        thermal_upload = st.file_uploader("Thermal Report PDF", type=["pdf"])

        if inspection_upload is not None:
            inspection_pdf = _save_upload(inspection_upload, "inspection_report.pdf")
        if thermal_upload is not None:
            thermal_pdf = _save_upload(thermal_upload, "thermal_report.pdf")

    ready = inspection_pdf.exists() and thermal_pdf.exists()
    if not ready:
        st.warning("Both PDFs are required.")

    st.divider()
    generate = st.button(
        "Generate DDR Report",
        type="primary",
        disabled=not ready,
        use_container_width=True,
    )


if "outputs" not in st.session_state:
    st.session_state.outputs = None

if generate:
    with st.status("Generating DDR report...", expanded=True) as status:
        st.write("Extracting text and rendering evidence images.")
        st.session_state.outputs = run_pipeline(inspection_pdf, thermal_pdf)
        st.write("Creating HTML, PDF, text, and evidence JSON outputs.")
        status.update(label="DDR report generated.", state="complete")


outputs = st.session_state.outputs

if not outputs:
    st.info("Choose sample files or upload PDFs, then generate the DDR report.")
else:
    html_path = outputs["html_report"]
    pdf_path = outputs["pdf_report"]
    txt_path = outputs["txt_report"]
    json_path = outputs["json_report"]

    preview_tab, download_tab, data_tab = st.tabs(["Report Preview", "Downloads", "Evidence Data"])

    with preview_tab:
        components.html(html_path.read_text(encoding="utf-8"), height=980, scrolling=True)

    with download_tab:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            _download_file(pdf_path, "Download PDF", "final_ddr.pdf", "application/pdf")
        with col2:
            _download_file(html_path, "Download HTML", "final_ddr.html", "text/html")
        with col3:
            _download_file(txt_path, "Download Text", "final_ddr.txt", "text/plain")
        with col4:
            _download_file(json_path, "Download JSON", "final_ddr_data.json", "application/json")

    with data_tab:
        st.subheader("Generated Report Text")
        st.text_area("DDR text", txt_path.read_text(encoding="utf-8"), height=620, label_visibility="collapsed")
