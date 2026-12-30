"""Load and normalize the HAR, E2E, and ROB reference workbooks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import io
import re

import pandas as pd
from openpyxl import load_workbook

from engine.reader import read_excel_sheet, source_name


HAR_SHEETS = {
    "site_details": "Site Details",
    "four_g": "4G cell",
    "five_g": "5G cell",
    "two_g": "2G Data",
}
E2E_SHEET = "ATOM Report_Overall"


@dataclass
class ReferenceData:
    site_details: pd.DataFrame
    four_g: pd.DataFrame
    five_g: pd.DataFrame
    two_g: pd.DataFrame
    e2e: pd.DataFrame
    har_name: str
    e2e_name: str


def _clean_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result.columns = [str(column).strip() if column is not None else "" for column in result.columns]
    result = result.loc[:, [column for column in result.columns if column and not column.startswith("Unnamed:")]]
    for column in result.columns:
        result[column] = result[column].map(_clean_scalar)
    return result


def _clean_scalar(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        return value.strip()
    return value


def _text_identifier(cell: Any) -> str | None:
    value = cell.value
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, (int, float)) and float(value).is_integer():
        text = str(int(value))
        number_format = str(cell.number_format or "")
        zero_format = re.fullmatch(r"0+", number_format)
        if zero_format:
            text = text.zfill(len(number_format))
        return text
    return str(value).strip() or None


def _read_site_identifier_text(source: Any) -> tuple[list[str | None], list[str | None]]:
    if hasattr(source, "getvalue"):
        workbook_source: Any = io.BytesIO(source.getvalue())
    elif isinstance(source, (bytes, bytearray)):
        workbook_source = io.BytesIO(source)
    else:
        workbook_source = source
    workbook = load_workbook(workbook_source, read_only=True, data_only=True)
    worksheet = workbook["Site Details"]
    lnbts_ids: list[str | None] = []
    merging_ids: list[str | None] = []
    for row in worksheet.iter_rows(min_row=2, min_col=7, max_col=17):
        lnbts_ids.append(_text_identifier(row[0]))
        merging_ids.append(_text_identifier(row[10]))
    workbook.close()
    return lnbts_ids, merging_ids


def load_references(har_source: Any, e2e_source: Any) -> ReferenceData:
    """Load all source sheets used by the mapper."""
    site_details = _clean_frame(read_excel_sheet(har_source, HAR_SHEETS["site_details"]))
    lnbts_ids_text, merging_ids_text = _read_site_identifier_text(har_source)
    site_details["_LNBTS_ID_TEXT"] = lnbts_ids_text[: len(site_details)]
    site_details["_MERGING_MRBTS_ID_TEXT"] = merging_ids_text[: len(site_details)]
    four_g = _clean_frame(read_excel_sheet(har_source, HAR_SHEETS["four_g"]))
    five_g = _clean_frame(read_excel_sheet(har_source, HAR_SHEETS["five_g"]))
    two_g = _clean_frame(read_excel_sheet(har_source, HAR_SHEETS["two_g"]))
    e2e_engine = "pyxlsb" if source_name(e2e_source).lower().endswith(".xlsb") else None
    e2e = _clean_frame(read_excel_sheet(e2e_source, E2E_SHEET, header=1, engine=e2e_engine))
    return ReferenceData(
        site_details=site_details,
        four_g=four_g,
        five_g=five_g,
        two_g=two_g,
        e2e=e2e,
        har_name=getattr(har_source, "name", str(har_source)),
        e2e_name=getattr(e2e_source, "name", str(e2e_source)),
    )
