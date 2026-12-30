"""Write mapped rows into a copy of the ROB template and verify preservation."""

from __future__ import annotations

from copy import copy
import logging
from pathlib import Path
from typing import Any
import io

from openpyxl import load_workbook

from engine.mapper import clean_value

LOGGER = logging.getLogger(__name__)

ROW_STYLE_SOURCE = {
    "site": "site",
    "srbts": "srbts",
    "lnbts": "lnbts",
    "lncel": "lncel",
    "nrbts": "lnbts",
    "nrcel": "lncel",
}


def _to_file_obj(source: Any) -> Any:
    if hasattr(source, "getvalue"):
        return io.BytesIO(source.getvalue())
    if isinstance(source, (bytes, bytearray)):
        return io.BytesIO(source)
    return source


def template_headers(template_source: Any) -> dict[str, list[str]]:
    workbook = load_workbook(_to_file_obj(template_source), data_only=False)
    result: dict[str, list[str]] = {}
    for worksheet in workbook.worksheets:
        result[worksheet.title] = [worksheet.cell(1, column).value for column in range(1, worksheet.max_column + 1)]
    return result


def _cell_signature(worksheet: Any, original_row_limit: int | None = None) -> tuple[Any, ...]:
    row_limit = original_row_limit or worksheet.max_row
    style_matrix = tuple(
        tuple(worksheet.cell(row, column).style_id for column in range(1, worksheet.max_column + 1))
        for row in range(1, min(row_limit, worksheet.max_row) + 1)
    )
    return (
        worksheet.freeze_panes,
        worksheet.sheet_state,
        tuple(str(item) for item in worksheet.merged_cells.ranges),
        tuple(
            (column, dimension.width, dimension.hidden, dimension.bestFit)
            for column, dimension in sorted(worksheet.column_dimensions.items())
        ),
        style_matrix,
        tuple(
            worksheet.row_dimensions[row].height
            for row in sorted(worksheet.row_dimensions)
            if row <= row_limit and worksheet.row_dimensions[row].height is not None
        ),
        worksheet.auto_filter.ref,
        len(worksheet.conditional_formatting),
        len(worksheet.data_validations.dataValidation),
        tuple(sorted(worksheet.tables.keys())),
        len(worksheet._charts),
        len(worksheet._images),
    )


def _formula_count(workbook: Any) -> int:
    return sum(
        1
        for worksheet in workbook.worksheets
        for row in worksheet.iter_rows()
        for cell in row
        if cell.data_type == "f"
    )


def _formula_signature(workbook: Any) -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (worksheet.title, cell.coordinate, str(cell.value))
        for worksheet in workbook.worksheets
        for row in worksheet.iter_rows()
        for cell in row
        if cell.data_type == "f"
    )


def _write_body(
    workbook: Any,
    worksheet: Any,
    rows: list[dict[str, Any]],
    template_row_count: int,
) -> None:
    if not rows:
        return
    style_source = workbook[ROW_STYLE_SOURCE[worksheet.title]]
    for record_index, record in enumerate(rows, start=2):
        if record_index > template_row_count:
            source_row = 2
            for column in range(1, worksheet.max_column + 1):
                target_cell = worksheet.cell(record_index, column)
                if source_row <= style_source.max_row:
                    source_cell = style_source.cell(source_row, min(column, style_source.max_column))
                    if source_cell.has_style:
                        target_cell._style = copy(source_cell._style)
                    if source_cell.number_format:
                        target_cell.number_format = source_cell.number_format
                    if source_cell.alignment:
                        target_cell.alignment = copy(source_cell.alignment)
            if style_source.row_dimensions[source_row].height is not None:
                worksheet.row_dimensions[record_index].height = style_source.row_dimensions[source_row].height
        for column in range(1, worksheet.max_column + 1):
            header = worksheet.cell(1, column).value
            value = clean_value(record.get(header))
            if value is not None:
                worksheet.cell(record_index, column).value = value


def generate_workbook(template_source: Any, mapped_rows: dict[str, list[dict[str, Any]]]) -> tuple[bytes, dict[str, Any]]:
    """Generate an .xlsx preserving the template's sheets, headers, and layout."""
    source = _to_file_obj(template_source)
    workbook = load_workbook(source, data_only=False)
    original_sheet_names = list(workbook.sheetnames)
    original_headers = {
        worksheet.title: [worksheet.cell(1, column).value for column in range(1, worksheet.max_column + 1)]
        for worksheet in workbook.worksheets
    }
    original_formula_count = _formula_count(workbook)
    original_formula_signature = _formula_signature(workbook)
    original_row_counts = {worksheet.title: worksheet.max_row for worksheet in workbook.worksheets}
    original_signatures = {
        worksheet.title: _cell_signature(worksheet, original_row_counts[worksheet.title])
        for worksheet in workbook.worksheets
    }

    for worksheet in workbook.worksheets:
        for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
            for cell in row:
                if cell.data_type != "f":
                    cell.value = None
        _write_body(
            workbook,
            worksheet,
            mapped_rows.get(worksheet.title, []),
            original_row_counts[worksheet.title],
        )

    output = io.BytesIO()
    workbook.save(output)
    output_bytes = output.getvalue()

    verification_book = load_workbook(io.BytesIO(output_bytes), data_only=False)
    if verification_book.sheetnames != original_sheet_names:
        raise ValueError("Output verification failed: template worksheet names changed.")
    for worksheet in verification_book.worksheets:
        headers = [worksheet.cell(1, column).value for column in range(1, worksheet.max_column + 1)]
        if headers != original_headers[worksheet.title]:
            raise ValueError(f"Output verification failed: headers changed on {worksheet.title}.")
        if _cell_signature(worksheet, original_row_counts[worksheet.title]) != original_signatures[worksheet.title]:
            raise ValueError(f"Output verification failed: template layout changed on {worksheet.title}.")
    if _formula_count(verification_book) != original_formula_count:
        raise ValueError("Output verification failed: formula count changed.")
    if _formula_signature(verification_book) != original_formula_signature:
        raise ValueError("Output verification failed: formula content changed.")

    sheet_counts = {
        name: sum(
            1
            for row in range(2, verification_book[name].max_row + 1)
            if any(verification_book[name].cell(row, column).value is not None for column in range(1, verification_book[name].max_column + 1))
        )
        for name in original_sheet_names
    }
    expected_counts = {name: len(mapped_rows.get(name, [])) for name in original_sheet_names}
    if sheet_counts != expected_counts:
        raise ValueError(f"Output verification failed: row counts differ: expected {expected_counts}, got {sheet_counts}.")
    for name in original_sheet_names:
        worksheet = verification_book[name]
        headers = original_headers[name]
        for row_number, expected_row in enumerate(mapped_rows.get(name, []), start=2):
            for column_number, header in enumerate(headers, start=1):
                expected_value = clean_value(expected_row.get(header))
                actual_value = clean_value(worksheet.cell(row_number, column_number).value)
                if expected_value != actual_value:
                    raise ValueError(
                        f"Output verification failed: {name}!{worksheet.cell(row_number, column_number).coordinate} "
                        f"does not match its mapped source value."
                    )
    LOGGER.info(
        "Workbook write verification: LNBTS records supplied=%d, written=%d, verified=%d.",
        len(mapped_rows.get("lnbts", [])),
        expected_counts.get("lnbts", 0),
        sheet_counts.get("lnbts", 0),
    )

    return output_bytes, {
        "verified": True,
        "sheet_names": original_sheet_names,
        "sheet_record_counts": sheet_counts,
        "formula_count": original_formula_count,
        "bytes": len(output_bytes),
    }
