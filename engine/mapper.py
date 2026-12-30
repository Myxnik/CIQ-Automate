"""Evidence-based transformation from input rows and references to ROB rows."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable
import logging
import math
import re
import unicodedata

import pandas as pd

from engine.config import (
    E2E_DIRECT_MAP,
    E2E_IPV6_MAP,
    E2E_OAM_IPV4_MAP,
    FIVE_G_MAP,
    FOUR_G_MAP,
    INPUT_ALIASES,
    LNBTS_MASTER_MAP,
    SITE_DETAILS_MAP,
    TWO_G_MAP,
)
from engine.reference_loader import ReferenceData

LOGGER = logging.getLogger(__name__)


@dataclass
class MappingIssue:
    severity: str
    code: str
    site_code: str
    message: str
    field: str = ""


@dataclass
class MappingResult:
    rows: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    issues: list[MappingIssue] = field(default_factory=list)
    normalized_input: pd.DataFrame = field(default_factory=pd.DataFrame)
    input_count: int = 0
    processed_count: int = 0
    matched_har_count: int = 0
    matched_e2e_count: int = 0
    debug_messages: list[str] = field(default_factory=list)


def is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def clean_value(value: Any) -> Any:
    if is_blank(value):
        return None
    if isinstance(value, str):
        value = value.strip()
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    return value


def norm_key(value: Any) -> str:
    if is_blank(value):
        return ""
    return str(value).strip().upper()


def normalize_flag(value: Any) -> str:
    """Normalize a Y/N flag while removing invisible format characters."""
    if is_blank(value):
        return ""
    text = "".join(
        character
        for character in str(value)
        if unicodedata.category(character) != "Cf"
    )
    return text.strip().upper()


def _norm_header(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def normalize_input_columns(frame: pd.DataFrame) -> pd.DataFrame:
    header_lookup = {_norm_header(column): column for column in frame.columns}
    selected: dict[str, str] = {}
    missing: list[str] = []
    for target, aliases in INPUT_ALIASES.items():
        matches = [header_lookup.get(_norm_header(alias)) for alias in aliases]
        matches = [match for match in matches if match is not None]
        if not matches:
            missing.append(target)
        else:
            selected[target] = matches[0]
    if missing:
        raise ValueError("Input file is missing required columns: " + ", ".join(missing))
    raw_4g_values = frame[selected["4G"]].tolist()
    normalized = frame[[selected[name] for name in INPUT_ALIASES]].copy()
    normalized.columns = list(INPUT_ALIASES)
    for column in normalized.columns:
        normalized[column] = normalized[column].map(clean_value)
    normalized["_source_row"] = range(2, len(normalized) + 2)
    normalized["_raw_4G"] = raw_4g_values
    return normalized


def _rows_for_key(frame: pd.DataFrame, columns: Iterable[str], values: Iterable[Any]) -> pd.DataFrame:
    if frame.empty:
        return frame.iloc[0:0]
    wanted = {norm_key(value) for value in values if not is_blank(value)}
    if not wanted:
        return frame.iloc[0:0]
    mask = False
    for column in columns:
        if column in frame.columns:
            mask = mask | frame[column].map(norm_key).isin(wanted)
    return frame.loc[mask]


def _unique_value(
    records: Iterable[dict[str, Any]],
    source_columns: str | Iterable[str],
) -> tuple[Any, list[Any]]:
    columns = [source_columns] if isinstance(source_columns, str) else list(source_columns)
    values: list[Any] = []
    for record in records:
        for column in columns:
            value = clean_value(record.get(column))
            if not is_blank(value) and not any(value == existing for existing in values):
                values.append(value)
    if len(values) == 1:
        return values[0], []
    if len(values) > 1:
        return None, values
    return None, []


def _most_complete_site_detail(frame: pd.DataFrame) -> dict[str, Any] | None:
    if frame.empty:
        return None
    id_columns = ["MRBTS ID", "NRBTS ID", "LNBTS ID"]
    records = frame.to_dict("records")

    def score(item: tuple[int, dict[str, Any]]) -> tuple[int, int, int]:
        index, record = item
        network_ids = sum(not is_blank(record.get(column)) for column in id_columns)
        populated_fields = sum(not is_blank(value) for value in record.values())
        # Source order is the documented final tie-break: earlier row wins.
        return network_ids, populated_fields, -index

    return max(enumerate(records), key=score)[1]


def _merged_lnbts_mrbts_identifier(record: dict[str, Any]) -> str | None:
    lnbts_id = clean_value(record.get("_LNBTS_ID_TEXT"))
    if is_blank(lnbts_id):
        lnbts_id = clean_value(record.get("LNBTS ID"))
    if is_blank(lnbts_id):
        return None
    merging_id = clean_value(record.get("_MERGING_MRBTS_ID_TEXT"))
    if is_blank(merging_id):
        merging_id = clean_value(record.get("Merging MRBTS ID"))
    lnbts_text = str(lnbts_id).strip()
    merging_text = str(merging_id).strip() if not is_blank(merging_id) else ""
    return f"{lnbts_text}/{merging_text}" if merging_text else lnbts_text


def _map_fields(
    target: dict[str, Any],
    source_records: Iterable[dict[str, Any]],
    field_map: dict[str, str],
    site_code: str,
    issues: list[MappingIssue],
    source_label: str,
) -> None:
    records = list(source_records)
    for target_field, source_field in field_map.items():
        value, conflicts = _unique_value(records, source_field)
        target[target_field] = value
        if conflicts:
            issues.append(
                MappingIssue(
                    "warning",
                    "AMBIGUOUS_REFERENCE_VALUE",
                    site_code,
                    f"{source_label} has conflicting values for {target_field}; the output field was left blank.",
                    target_field,
                )
            )


def _map_e2e_fields(
    target: dict[str, Any],
    records: list[dict[str, Any]],
    field_map: dict[str, str | list[str]],
    site_code: str,
    issues: list[MappingIssue],
    *,
    ipv6_enabled: bool = True,
    enabled_targets: set[str] | None = None,
) -> None:
    for target_field, sources in field_map.items():
        if enabled_targets is not None and target_field not in enabled_targets:
            continue
        if not ipv6_enabled:
            continue
        value, conflicts = _unique_value(records, sources)
        target[target_field] = value
        if conflicts:
            issues.append(
                MappingIssue(
                    "warning",
                    "AMBIGUOUS_E2E_VALUE",
                    site_code,
                    f"E2E rows contain conflicting values for {target_field}; the output field was left blank.",
                    target_field,
                )
            )


def _new_row(headers: list[str], site_code: str) -> dict[str, Any]:
    row = {header: None for header in headers}
    if "site_code" in row:
        row["site_code"] = site_code
    return row


def build_mapping(
    input_frame: pd.DataFrame,
    references: ReferenceData,
    template_headers: dict[str, list[str]],
) -> MappingResult:
    """Build output rows. Technology flags gate their corresponding payload rows."""
    normalized = normalize_input_columns(input_frame)
    result = MappingResult(
        rows={sheet_name: [] for sheet_name in template_headers},
        normalized_input=normalized,
        input_count=len(normalized),
    )

    duplicate_mask = normalized["site_code"].map(norm_key).duplicated(keep=False)
    duplicate_sites = set(normalized.loc[duplicate_mask, "site_code"].map(norm_key))
    for site in sorted(duplicate_sites):
        result.issues.append(
            MappingIssue(
                "error",
                "DUPLICATE_INPUT_SITE",
                site,
                "The input contains this site_code more than once; duplicate rows were not generated.",
                "site_code",
            )
        )

    details_frame = references.site_details
    four_g_frame = references.four_g
    five_g_frame = references.five_g
    two_g_frame = references.two_g
    e2e_frame = references.e2e
    result.debug_messages.append(
        f"HAR 4G cell reference rows loaded: {len(four_g_frame)}; unique site keys: "
        f"{four_g_frame['Site ID'].map(norm_key).nunique() if 'Site ID' in four_g_frame else 0}."
    )
    LOGGER.info(result.debug_messages[-1])
    lnbts_master_matches = 0
    lnbts_found_cells = 0
    lnbts_eligible_sites = 0

    for _, input_row in normalized.iterrows():
        site_code = clean_value(input_row.get("site_code"))
        key = norm_key(site_code)
        if not key or key in duplicate_sites:
            continue

        flags: dict[str, bool] = {}
        valid_flags = True
        for field_name in ("2G", "4G", "5G", "Mplane IPV6"):
            raw_flag = input_row.get("_raw_4G") if field_name == "4G" else input_row.get(field_name)
            flag = normalize_flag(input_row.get(field_name))
            if flag not in {"Y", "N"}:
                valid_flags = False
                result.issues.append(
                    MappingIssue(
                        "error",
                        "INVALID_FLAG",
                        site_code,
                        f"{field_name} must be Y or N.",
                        field_name,
                    )
                )
            flags[field_name] = flag == "Y"
            if field_name == "4G":
                flag_trace = (
                    f"4G flag trace {site_code}: source=input column '4G'; raw={raw_flag!r}; "
                    f"normalized={flag!r}; eligible={flag == 'Y'}."
                )
                result.debug_messages.append(flag_trace)
                LOGGER.info(flag_trace)
        if not valid_flags:
            continue

        site_row = _new_row(template_headers["site"], site_code)
        for field in ("circle_name", "project"):
            site_row[field] = clean_value(input_row.get(field))
        result.rows["site"].append(site_row)

        detail_matches = _rows_for_key(details_frame, ["Site ID"], [site_code])
        detail_records = detail_matches.to_dict("records")
        best_detail = _most_complete_site_detail(detail_matches)
        if detail_records:
            result.matched_har_count += 1
            if len(detail_records) > 1:
                network_ids = sum(
                    not is_blank(best_detail.get(column))
                    for column in ("MRBTS ID", "NRBTS ID", "LNBTS ID")
                )
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "DUPLICATE_HAR_SITE_DETAIL",
                        site_code,
                        f"{len(detail_records)} HAR Site Details rows matched. Selected the row with the most network IDs ({network_ids}/3); ties use populated-field count, then earlier source row.",
                        "Site Details",
                    )
                )
            if is_blank(best_detail.get("MRBTS ID")):
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "MISSING_MRBTS_ID",
                        site_code,
                        "The selected HAR Site Details row has no MRBTS ID; srbts_id remains blank.",
                        "MRBTS ID",
                    )
                )
        else:
            result.issues.append(
                MappingIssue(
                    "warning",
                    "UNMATCHED_HAR_SITE",
                    site_code,
                    "No HAR Site Details row matched this site_code; only input-backed site fields can be generated.",
                    "site_code",
                )
            )

        srbts_row = _new_row(template_headers["srbts"], site_code)
        if best_detail:
            _map_fields(srbts_row, [best_detail], SITE_DETAILS_MAP, site_code, result.issues, "Selected HAR Site Details row")
            srbts_row["mrbts_id_to_merge"] = _merged_lnbts_mrbts_identifier(best_detail)
            if is_blank(best_detail.get("LNBTS ID")):
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "MISSING_LNBTS_ID_FOR_SRBT_COLUMN_F",
                        site_code,
                        "SRBTS column F requires the same HAR Site Details row's LNBTS ID; no ID was available.",
                        "mrbts_id_to_merge",
                    )
                )

        nss_id = best_detail.get("NSS ID") if best_detail else None
        e2e_matches = _rows_for_key(e2e_frame, ["SITE_ID", "NSS_ID"], [site_code, nss_id])
        e2e_records = e2e_matches.to_dict("records")
        if e2e_records:
            result.matched_e2e_count += 1
            e2e_source_fields: list[str] = []
            for sources in [*E2E_DIRECT_MAP.values(), *E2E_OAM_IPV4_MAP.values(), *E2E_IPV6_MAP.values()]:
                e2e_source_fields.extend(sources if isinstance(sources, list) else [sources])
            if not any(not is_blank(record.get(field_name)) for record in e2e_records for field_name in e2e_source_fields):
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "EMPTY_E2E_REFERENCE",
                        site_code,
                        "E2E matched by key, but the mapped IP planning fields are blank.",
                        "IP planning",
                    )
                )
            if len(e2e_records) > 1:
                result.issues.append(
                    MappingIssue(
                        "info",
                        "MULTIPLE_E2E_ROWS",
                        site_code,
                        f"{len(e2e_records)} E2E rows matched; each mapped field is populated only when the source values agree.",
                        "SITE_ID/NSS_ID",
                    )
                )
        else:
            result.issues.append(
                MappingIssue(
                    "warning",
                    "UNMATCHED_E2E_SITE",
                    site_code,
                    "No E2E ATOM Report row matched by SITE_ID or HAR NSS ID; E2E planning fields will remain blank.",
                    "SITE_ID/NSS_ID",
                )
            )

        # The 2G source can be keyed by either Site ID or NSS ID. The HAR Data Check
        # formulas use both keys, so the same evidence-supported lookup is applied here.
        if flags["2G"]:
            two_g_matches = _rows_for_key(two_g_frame, ["Site ID", "NSS ID"], [site_code, nss_id])
            two_g_records = two_g_matches.to_dict("records")
            if two_g_records:
                _map_fields(srbts_row, two_g_records, TWO_G_MAP, site_code, result.issues, "HAR 2G Data")
            else:
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "MISSING_2G_REFERENCE",
                        site_code,
                        "The input requests 2G, but no matching HAR 2G Data row was found.",
                        "2G",
                    )
                )
            _map_e2e_fields(
                srbts_row,
                e2e_records,
                {field: source for field, source in E2E_DIRECT_MAP.items() if field.startswith("srbts_")},
                site_code,
                result.issues,
                enabled_targets={field for field in E2E_DIRECT_MAP if field in srbts_row},
            )
        _map_e2e_fields(
            srbts_row,
            e2e_records,
            E2E_OAM_IPV4_MAP,
            site_code,
            result.issues,
            enabled_targets=set(E2E_OAM_IPV4_MAP) & set(srbts_row),
        )
        if flags["Mplane IPV6"]:
            if best_detail and not is_blank(best_detail.get("NTP 1 IPV6")):
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "UNMAPPED_NTP_IPV6",
                        site_code,
                        "HAR provides NTP 1 IPV6, but the ROB template has no separate NTP IPv6 field. The value was not substituted into srbts_ntp_1.",
                        "NTP 1 IPV6",
                    )
                )
            _map_e2e_fields(
                srbts_row,
                e2e_records,
                E2E_IPV6_MAP,
                site_code,
                result.issues,
                enabled_targets=set(E2E_IPV6_MAP) & set(srbts_row),
            )
        result.rows["srbts"].append(srbts_row)

        four_g_matches = _rows_for_key(four_g_frame, ["Site ID"], [site_code])
        lnbts_found_cells += len(four_g_matches)
        if best_detail and not is_blank(best_detail.get("LNBTS ID")):
            lnbts_master_matches += 1
        if flags["4G"]:
            lnbts_row_written = False
            if best_detail and not is_blank(best_detail.get("LNBTS ID")):
                lnbts_eligible_sites += 1
                lnbts_row = _new_row(template_headers["lnbts"], site_code)
                _map_fields(
                    lnbts_row,
                    [best_detail],
                    LNBTS_MASTER_MAP,
                    site_code,
                    result.issues,
                    "Selected HAR Site Details columns A/E/G/J",
                )
                if "lnbts_tce_ip" in lnbts_row:
                    lnbts_row["lnbts_tce_ip"] = clean_value(best_detail.get("TCEIP"))
                result.rows["lnbts"].append(lnbts_row)
                lnbts_row_written = True
            else:
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "MISSING_LNBTS_MASTER_RECORD",
                        site_code,
                        "The input requests 4G, but HAR Site Details has no usable LNBTS ID in column G.",
                        "4G",
                    )
                )
            if four_g_matches.empty:
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "MISSING_4G_CELL_REFERENCE",
                        site_code,
                        "4G=Y and the HAR LNBTS node is available, but no HAR 4G cell rows matched; the LNBTS row is still generated.",
                        "4G",
                    )
                )
            lncel_eligible = flags["4G"] and not flags["5G"]
            if lncel_eligible:
                for source_record in four_g_matches.to_dict("records"):
                    cell_row = _new_row(template_headers["lncel"], site_code)
                    _map_fields(cell_row, [source_record], FOUR_G_MAP, site_code, result.issues, "HAR 4G cell")
                    result.rows["lncel"].append(cell_row)
            elif flags["4G"] and flags["5G"] and not four_g_matches.empty:
                result.issues.append(
                    MappingIssue(
                        "info",
                        "LNCEL_EXCLUDED_BY_5G_FLAG",
                        site_code,
                        f"4G=Y and 5G=Y; {len(four_g_matches)} HAR 4G cell rows were found, but LNCEL requires 4G=Y and 5G=N.",
                        "4G/5G",
                    )
                )
            detail = (
                f"LNBTS trace {site_code}: 4G raw={input_row.get('_raw_4G')!r}; HAR Site Details LNBTS ID="
                f"{best_detail.get('LNBTS ID') if best_detail else None!r}; HAR 4G cell matches={len(four_g_matches)}; "
                f"LNBTS row written={'yes' if lnbts_row_written else 'no'}; "
                f"LNCEL eligible={lncel_eligible}; LNCEL rows written={len([row for row in result.rows['lncel'] if norm_key(row.get('site_code')) == key])}; "
                "E2E not used for LNBTS."
            )
        else:
            detail = (
                f"LNBTS trace {site_code}: 4G raw={input_row.get('_raw_4G')!r}; normalized=N; "
                f"HAR 4G cell matches={len(four_g_matches)}; "
                "excluded by the confirmed 4G flag rule; LNBTS row written=no."
            )
        result.debug_messages.append(detail)
        LOGGER.info(detail)
        if not flags["4G"] and not four_g_matches.empty:
            result.issues.append(
                MappingIssue(
                    "info",
                    "FOUR_G_EXCLUDED_BY_FLAG",
                    site_code,
                    f"Found {len(four_g_matches)} HAR 4G cell rows for this site, but input 4G=N; LNBTS and 4G cell rows were not generated.",
                    "4G",
                )
            )

        if flags["5G"]:
            five_g_matches = _rows_for_key(five_g_frame, ["Site ID"], [site_code])
            if five_g_matches.empty:
                result.issues.append(
                    MappingIssue(
                        "warning",
                        "MISSING_5G_REFERENCE",
                        site_code,
                        "The input requests 5G, but no matching HAR 5G cell rows were found.",
                        "5G",
                    )
                )
            else:
                five_g_source_records = five_g_matches.to_dict("records")
                nrbts_row = _new_row(template_headers["nrbts"], site_code)
                if best_detail:
                    _map_fields(nrbts_row, [best_detail], SITE_DETAILS_MAP, site_code, result.issues, "Selected HAR Site Details row")
                if is_blank(nrbts_row.get("gnodebid")):
                    fallback_id, fallback_conflicts = _unique_value(five_g_source_records, "NRBTS ID")
                    nrbts_row["gnodebid"] = fallback_id
                    if fallback_conflicts:
                        result.issues.append(
                            MappingIssue(
                                "warning",
                                "AMBIGUOUS_NRBTS_ID",
                                site_code,
                                "Matching 5G cell rows contain different NRBTS IDs; nrbts.gnodebid was left blank.",
                                "NRBTS ID",
                            )
                        )
                if is_blank(nrbts_row.get("gnodebid")):
                    result.issues.append(
                        MappingIssue(
                            "warning",
                            "MISSING_NRBTS_ID",
                            site_code,
                            "5G cell data matched, but no usable NRBTS ID was available from Site Details or 5G cell rows.",
                            "NRBTS ID",
                        )
                    )
                if flags["Mplane IPV6"]:
                    _map_e2e_fields(
                        nrbts_row,
                        e2e_records,
                        E2E_IPV6_MAP,
                        site_code,
                        result.issues,
                        enabled_targets=set(E2E_IPV6_MAP) & set(nrbts_row),
                    )
                result.rows["nrbts"].append(nrbts_row)

                for source_record in five_g_matches.to_dict("records"):
                    cell_row = _new_row(template_headers["nrcel"], site_code)
                    _map_fields(cell_row, [source_record], FIVE_G_MAP, site_code, result.issues, "HAR 5G cell")
                    result.rows["nrcel"].append(cell_row)

        result.processed_count += 1

    summary = (
        f"LNBTS summary: HAR Site Details LNBTS records found={lnbts_master_matches}, "
        f"HAR 4G cell records matched={lnbts_found_cells}, sites eligible after 4G flag and master-ID check="
        f"{lnbts_eligible_sites}, LNBTS records written={len(result.rows['lnbts'])}; E2E excluded from LNBTS mapping."
    )
    result.debug_messages.append(summary)
    LOGGER.info(summary)
    return result
