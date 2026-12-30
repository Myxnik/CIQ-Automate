"""Input readers for CSV, XLSX, and XLSB files."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import io

import pandas as pd


def _as_source(source: Any) -> Any:
    if hasattr(source, "getvalue"):
        return io.BytesIO(source.getvalue())
    if isinstance(source, (bytes, bytearray)):
        return io.BytesIO(source)
    if isinstance(source, str):
        return Path(source)
    return source


def source_name(source: Any) -> str:
    if hasattr(source, "name"):
        return str(source.name)
    if isinstance(source, (str, Path)):
        return Path(source).name
    return "uploaded file"


def read_input_file(source: Any) -> pd.DataFrame:
    """Read the first sheet of an input workbook or a CSV."""
    name = source_name(source)
    suffix = Path(name).suffix.lower()
    normalized_source = _as_source(source)

    if suffix == ".csv":
        data = source.getvalue() if hasattr(source, "getvalue") else source
        if isinstance(data, (bytes, bytearray)):
            for encoding in ("utf-8-sig", "cp1252", "latin-1"):
                try:
                    return pd.read_csv(io.BytesIO(data), dtype=object, encoding=encoding)
                except UnicodeDecodeError:
                    continue
            raise ValueError("The CSV encoding could not be read.")
        for encoding in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                return pd.read_csv(data, dtype=object, encoding=encoding)
            except UnicodeDecodeError:
                continue
        raise ValueError("The CSV encoding could not be read.")

    if suffix == ".xlsb":
        return pd.read_excel(normalized_source, sheet_name=0, header=0, dtype=object, engine="pyxlsb")
    if suffix in (".xlsx", ".xlsm"):
        return pd.read_excel(normalized_source, sheet_name=0, header=0, dtype=object)
    raise ValueError("Supported input files are CSV, XLSX, XLSM, and XLSB.")


def read_excel_sheet(
    source: Any,
    sheet_name: str,
    *,
    header: int = 0,
    engine: str | None = None,
) -> pd.DataFrame:
    """Read one named reference sheet. Inputs may be paths or Streamlit uploads."""
    normalized_source = _as_source(source)
    kwargs: dict[str, Any] = {
        "sheet_name": sheet_name,
        "header": header,
        "dtype": object,
    }
    if engine:
        kwargs["engine"] = engine
    elif Path(source_name(source)).suffix.lower() == ".xlsb":
        kwargs["engine"] = "pyxlsb"
    return pd.read_excel(normalized_source, **kwargs)
