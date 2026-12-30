from __future__ import annotations

from pathlib import Path
from typing import Any
from datetime import datetime
import logging

import pandas as pd
import streamlit as st

from engine.config import PENDING_RULES, TEMPLATE_SHEET_NAMES
from engine.generator import generate_workbook, template_headers
from engine.mapper import build_mapping
from engine.reader import read_input_file
from engine.reference_loader import load_references
from engine.validator import validate_mapping

DISPLAY_NAME = "CIQ Automate"

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
DEFAULT_TEMPLATE = ASSETS / "ROB_rDCM_CIQ_V2.26_L9.xlsx"
DEFAULT_HAR = ASSETS / "HAR_RF+2G Master_Input Sheet_V1_Lohit.xlsx"
DEFAULT_E2E = ASSETS / "E2E Summary_ATOM Report_30082026_10AM.xlsb"
DEFAULT_SAMPLE = ASSETS / "sample_input.csv"

st.set_page_config(page_title=DISPLAY_NAME, layout="wide")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

st.markdown(
    """
    <style>
      :root { color-scheme: light; }
      .stApp { background: #f4f5f6; color: #202428; }
      [data-testid="stHeader"] { background: #f4f5f6; }
      [data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid #d9dcdf; }
      .block-container { padding-top: 1.15rem; padding-bottom: 2.25rem; max-width: 1380px; }
      .ciq-header { padding: 4px 0 18px; border-bottom: 1px solid #d9dcdf; margin-bottom: 18px; }
      .ciq-eyebrow { color: #6b7279; font-size: .72rem; font-weight: 650; letter-spacing: .09em; text-transform: uppercase; }
      .ciq-header h1 { color: #202428; font-size: 1.8rem; font-weight: 650; margin: 5px 0 2px; }
      .ciq-header p { color: #626970; font-size: .93rem; margin: 0; }
      .ciq-brand { color: #202428; font-size: 1.16rem; font-weight: 700; }
      .ciq-brand-note { color: #747b82; font-size: .79rem; margin-top: 3px; }
      div[data-testid="stMetric"] { background: #fff; border: 1px solid #d9dcdf; padding: 11px 13px; }
      div[data-testid="stMetricLabel"] { color: #626970; }
      div[data-testid="stMetricValue"] { color: #202428; }
      .stButton button, .stDownloadButton button { border-radius: 4px; font-weight: 600; }
      .stButton button[kind="primary"], .stDownloadButton button {
        background: #343a40; border-color: #343a40; color: #fff;
      }
      .stTabs [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid #d9dcdf; }
      .stTabs [data-baseweb="tab"] { color: #626970; }
      .stTabs [aria-selected="true"] { color: #202428 !important; border-bottom-color: #343a40 !important; }
      code { color: #343a40 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _load_selected(upload: Any, default: Path) -> Any:
    return upload if upload is not None else default


def _download_filename(input_frame: pd.DataFrame, generated_on: str) -> tuple[str | None, str | None]:
    circle_column = next(
        (column for column in input_frame.columns if str(column).strip().casefold() == "circle_name"),
        None,
    )
    if circle_column is None:
        return None, "The input file has no circle_name column."

    circle_values = []
    for value in input_frame[circle_column].tolist():
        if pd.isna(value):
            continue
        raw_value = str(value)
        if raw_value != "":
            circle_values.append(raw_value)
    unique_values = list(dict.fromkeys(circle_values))
    if not unique_values:
        return None, "circle_name is blank for all input records."
    if len(unique_values) != 1:
        return None, "The input contains multiple circle_name values; one output filename cannot represent them."
    return f"{unique_values[0]}_rDCM_CIQ_{generated_on}.xlsx", None


def _run(input_source: Any, har_source: Any, e2e_source: Any, template_source: Any) -> dict[str, Any]:
    input_frame = read_input_file(input_source)
    references = load_references(har_source, e2e_source)
    headers = template_headers(template_source)
    if list(headers) != TEMPLATE_SHEET_NAMES:
        raise ValueError(
            "The selected ROB template must contain these six sheets in order: "
            + ", ".join(TEMPLATE_SHEET_NAMES)
        )
    mapping = build_mapping(input_frame, references, headers)
    report = validate_mapping(mapping, TEMPLATE_SHEET_NAMES)
    output_bytes = None
    output_check = None
    if report.can_generate:
        output_bytes, output_check = generate_workbook(template_source, mapping.rows)
    generated_on = datetime.now().strftime("%d%m%y") if output_bytes else None
    output_filename, filename_issue = (
        _download_filename(input_frame, generated_on)
        if generated_on
        else (None, "A workbook was not generated.")
    )
    return {
        "mapping": mapping,
        "report": report,
        "output_bytes": output_bytes,
        "output_check": output_check,
        "input_name": getattr(input_source, "name", str(input_source)),
        "har_name": getattr(har_source, "name", str(har_source)),
        "e2e_name": getattr(e2e_source, "name", str(e2e_source)),
        "template_name": getattr(template_source, "name", str(template_source)),
        "generated_on": generated_on,
        "output_filename": output_filename,
        "filename_issue": filename_issue,
    }


if "rob_run" not in st.session_state:
    st.session_state.rob_run = None

st.markdown(
    """
    <div class="ciq-header">
      <div class="ciq-eyebrow">Local workbook utility</div>
      <h1>CIQ Automate</h1>
      <p>Prepare, validate, and export site configuration workbooks.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown(
        '<div class="ciq-brand">CIQ Automate</div><div class="ciq-brand-note">Local workbook utility</div>',
        unsafe_allow_html=True,
    )
    st.divider()
    st.caption("Workflow")
    st.markdown("1. Select input files  \n2. Validate records  \n3. Download workbook")

build_tab, validation_tab, output_tab, rules_tab = st.tabs(
    ["Upload & Process", "Validation Report", "Generated Output", "Mapping Rules"]
)

last_run = st.session_state.rob_run

with build_tab:
    st.markdown("### 1 · Choose input")
    use_sample = st.checkbox("Use bundled sample_input.csv when no input file is uploaded", value=True)
    input_upload = st.file_uploader(
        "Input CSV or Excel file",
        type=["csv", "xlsx", "xlsm", "xlsb"],
        key="input_upload",
        help="The first worksheet is read for XLSX/XLSB input files.",
    )

    st.markdown("### 2 · Reference files")
    st.caption("The included reference files are selected by default. Upload a replacement to override one.")
    ref_cols = st.columns(3)
    with ref_cols[0]:
        har_upload = st.file_uploader(
            "RF+2G master workbook",
            type=["xlsx", "xlsm"],
            key="har_upload",
        )
    with ref_cols[1]:
        e2e_upload = st.file_uploader(
            "E2E ATOM report",
            type=["xlsb", "xlsx"],
            key="e2e_upload",
        )
    with ref_cols[2]:
        template_upload = st.file_uploader(
            "Output template",
            type=["xlsx"],
            key="template_upload",
        )

    run_clicked = st.button("Validate and process", type="primary", use_container_width=False)
    if run_clicked:
        input_source = input_upload
        if input_source is None and use_sample:
            input_source = DEFAULT_SAMPLE
        if input_source is None:
            st.error("Choose an input file or enable the bundled sample.")
        else:
            try:
                with st.spinner("Reading workbooks, applying mappings, and checking the ROB template…"):
                    run_result = _run(
                        input_source,
                        _load_selected(har_upload, DEFAULT_HAR),
                        _load_selected(e2e_upload, DEFAULT_E2E),
                        _load_selected(template_upload, DEFAULT_TEMPLATE),
                    )
                st.session_state.rob_run = run_result
                last_run = run_result
                if run_result["report"].error_count:
                    st.error("Processing finished with errors. Review the Validation Report tab.")
                elif run_result["output_check"]:
                    st.success("Processing completed. The generated workbook passed output verification.")
                else:
                    st.warning("Processing completed, but no workbook was generated. Review the report.")
                st.rerun()
            except Exception as exc:
                st.session_state.rob_run = None
                last_run = None
                st.error(f"Processing could not complete: {exc}")

with validation_tab:
    st.markdown("### Validation report")
    if not last_run:
        st.info("Run validation from Upload & Process to see record-level findings here.")
    else:
        report = last_run["report"]
        metrics = st.columns(4)
        metrics[0].metric("Total input", report.total_records)
        metrics[1].metric("Processed", report.processed_records)
        metrics[2].metric("Failed", report.failed_records)
        metrics[3].metric("Warnings", report.warning_count)
        if report.issues:
            st.dataframe(report.to_frame(), use_container_width=True, hide_index=True)
        else:
            st.success("No validation issues were found.")
        if last_run["output_check"]:
            st.caption(
                "Output verification: all six sheet names and headers match the selected template; "
                "formatting/layout signatures and formula count are preserved."
            )
        st.markdown("#### Output row counts")
        st.dataframe(
            {
                "Sheet": list(last_run["mapping"].rows),
                "Generated rows": [len(rows) for rows in last_run["mapping"].rows.values()],
            },
            use_container_width=True,
            hide_index=True,
        )
        with st.expander("LNBTS debug trace"):
            for line in last_run["mapping"].debug_messages:
                st.code(line)

with output_tab:
    st.markdown("### Generated workbook")
    if not last_run or not last_run["output_bytes"]:
        st.info("A workbook will appear here after validation completes with no errors.")
    else:
        output_check = last_run["output_check"]
        st.success("The Spreadsheet is ready to save.")
        st.write(
            f"Verified sheets: {', '.join(output_check['sheet_names'])} · "
            f"File size: {output_check['bytes'] / 1024:.0f} KB"
        )
        st.dataframe(
            {
                "Sheet": list(output_check["sheet_record_counts"]),
                "Records": list(output_check["sheet_record_counts"].values()),
            },
            use_container_width=True,
            hide_index=True,
        )
        if last_run["output_filename"]:
            st.download_button(
                "Download Spreadsheet",
                data=last_run["output_bytes"],
                file_name=last_run["output_filename"],
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
            )
        else:
            st.button("Download Spreadsheet", disabled=True)
            st.warning(last_run["filename_issue"])

with rules_tab:
    st.markdown("### Confirmed behavior")
    st.markdown(
        """
        - A Y in 2G, 4G, or 5G includes the corresponding mapped data. N omits it.
        - Mplane IPV6=Y enables mapped IPv6 fields; N leaves those fields blank.
        - If HAR has duplicate Site Details rows, the row with the most populated MRBTS/NRBTS/LNBTS IDs is selected. Ties use the total populated field count, then earlier source row.
        - Input site_code, circle_name, and project map directly to the template site sheet. A blank project is allowed.
        - 4G and 5G cell fields map from same-named HAR cell attributes. 2G data is keyed by Site ID or NSS ID, matching the HAR Data Check formulas.
        - E2E data joins by SITE_ID or the selected HAR NSS ID. Conflicting values across matched E2E rows are left blank and reported.
        """
    )
    st.markdown("### Pending template fields")
    for rule in PENDING_RULES:
        st.markdown(f"**{rule['field']}**  \n{rule['reason']}")
    st.caption("The mapper leaves these fields blank and reports them. It does not derive values from example rows.")
