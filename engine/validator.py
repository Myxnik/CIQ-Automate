"""Validation and user-readable processing summaries."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from engine.config import PENDING_RULES
from engine.mapper import MappingIssue, MappingResult, is_blank, norm_key


@dataclass
class ValidationReport:
    issues: list[MappingIssue] = field(default_factory=list)
    total_records: int = 0
    processed_records: int = 0
    failed_records: int = 0
    generated_sheets: list[str] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(issue.severity == "error" for issue in self.issues)

    @property
    def warning_count(self) -> int:
        return sum(issue.severity == "warning" for issue in self.issues)

    @property
    def info_count(self) -> int:
        return sum(issue.severity == "info" for issue in self.issues)

    @property
    def can_generate(self) -> bool:
        return self.error_count == 0 and self.processed_records > 0

    def to_frame(self) -> pd.DataFrame:
        if not self.issues:
            return pd.DataFrame(columns=["severity", "site_code", "field", "message"])
        return pd.DataFrame(
            [
                {
                    "severity": issue.severity.upper(),
                    "site_code": issue.site_code,
                    "field": issue.field,
                    "message": issue.message,
                }
                for issue in self.issues
            ]
        )


def validate_mapping(mapping: MappingResult, generated_sheets: list[str]) -> ValidationReport:
    """Run input and mapping checks without modifying the mapped rows."""
    issues = list(mapping.issues)
    frame = mapping.normalized_input
    total = mapping.input_count

    if total == 0:
        issues.append(
            MappingIssue(
                "error",
                "EMPTY_INPUT",
                "",
                "The input file contains no data rows.",
                "input",
            )
        )

    for _, row in frame.iterrows():
        site = row.get("site_code")
        if is_blank(site):
            issues.append(MappingIssue("error", "MISSING_SITE_CODE", "", "site_code is required.", "site_code"))
        if is_blank(row.get("circle_name")):
            issues.append(
                MappingIssue(
                    "error",
                    "MISSING_CIRCLE",
                    str(site or ""),
                    "circle_name is required.",
                    "circle_name",
                )
            )

    cell_identity = {
        "lncel": "lncel_name",
        "nrcel": "nrcel_name",
    }
    for sheet_name, identity_field in cell_identity.items():
        seen: set[tuple[str, str]] = set()
        duplicate_keys: set[tuple[str, str]] = set()
        for record in mapping.rows.get(sheet_name, []):
            key = (norm_key(record.get("site_code")), norm_key(record.get(identity_field)))
            if key[0] and key[1]:
                if key in seen:
                    duplicate_keys.add(key)
                seen.add(key)
        for site_key, cell_name in sorted(duplicate_keys):
            issues.append(
                MappingIssue(
                    "warning",
                    "DUPLICATE_REFERENCE_CELL",
                    site_key,
                    f"Duplicate {sheet_name} reference rows share cell name {cell_name}.",
                    identity_field,
                )
            )

    error_sites = {
        norm_key(issue.site_code)
        for issue in issues
        if issue.severity == "error" and issue.site_code
    }
    mapped_site_keys = {
        norm_key(row.get("site_code"))
        for rows in mapping.rows.values()
        for row in rows
        if not is_blank(row.get("site_code"))
    }
    processed = max(0, mapping.processed_count - len(error_sites & mapped_site_keys))
    failed = max(0, total - processed)

    if processed:
        normalized = mapping.normalized_input
        has_any_technology = any(
            str(row.get(field, "")).strip().upper() == "Y"
            for _, row in normalized.iterrows()
            for field in ("2G", "4G", "5G")
        )
        has_mplane_ipv6 = any(
            str(row.get("Mplane IPV6", "")).strip().upper() == "Y"
            for _, row in normalized.iterrows()
        )
        applicable_pending = [PENDING_RULES[0]]
        if has_any_technology:
            applicable_pending.append(PENDING_RULES[1])
        if mapping.matched_e2e_count:
            applicable_pending.append(PENDING_RULES[2])
        if has_mplane_ipv6:
            applicable_pending.append(PENDING_RULES[3])
        for pending in applicable_pending:
            issues.append(
                MappingIssue(
                    "warning",
                    "PENDING_MAPPING_RULE",
                    "",
                    f"{pending['field']}: {pending['reason']}",
                    pending["field"],
                )
            )

    return ValidationReport(
        issues=issues,
        total_records=total,
        processed_records=processed,
        failed_records=max(failed, total - processed),
        generated_sheets=generated_sheets,
    )
