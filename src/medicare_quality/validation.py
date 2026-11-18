"""Read-only quality checks for the Maryland Medicare pilot schema.

The validator reports aggregate counts only. It never changes or drops source
rows, and it never returns provider-level identifiers or flags.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype


REQUIRED_COLUMNS = (
    "Rndrng_NPI",
    "Rndrng_Prvdr_State_Abrvtn",
    "Rndrng_Prvdr_Type",
    "Place_Of_Srvc",
    "Tot_Benes",
    "Tot_Srvcs",
    "Tot_Bene_Day_Srvcs",
    "Avg_Sbmtd_Chrg",
    "Avg_Mdcr_Alowd_Amt",
    "Avg_Mdcr_Pymt_Amt",
    "Avg_Mdcr_Stdzd_Amt",
    "sample_offset_block",
)
COUNT_COLUMNS = ("Tot_Benes", "Tot_Srvcs", "Tot_Bene_Day_Srvcs")
INTEGER_COUNT_COLUMNS = ("Tot_Benes", "Tot_Bene_Day_Srvcs")
MONETARY_COLUMNS = (
    "Avg_Sbmtd_Chrg",
    "Avg_Mdcr_Alowd_Amt",
    "Avg_Mdcr_Pymt_Amt",
    "Avg_Mdcr_Stdzd_Amt",
)
NUMERIC_COLUMNS = COUNT_COLUMNS + MONETARY_COLUMNS
NPI_PATTERN = re.compile(r"\d{10}\Z")


def _missing_mask(series: pd.Series) -> pd.Series:
    """Treat nulls and blank strings as missing without altering the series."""
    blank = series.map(lambda value: isinstance(value, str) and not value.strip())
    return series.isna() | blank.fillna(False).astype(bool)


def _issue(severity: str, count: int, note: str) -> dict[str, Any]:
    return {"severity": severity, "count": int(count), "note": note}


def validate_medicare_data(df: pd.DataFrame) -> dict[str, Any]:
    """Return aggregate quality flags for a Maryland Medicare sample.

    Counts are issue observations and may overlap across rules. Numeric
    comparisons are run only on columns whose pandas dtype is numeric. For
    nonnumeric numeric fields, parseability is assessed in a temporary series;
    values are never written back to ``df``. The input is never mutated.

    ``Tot_Benes`` is a distinct-beneficiary count at the provider-service grain
    and must not be summed across services to estimate unique provider
    beneficiaries. Averages are also service-row measures; weighting or direct
    comparisons across mixed services are limited because HCPCS is not present
    and service-count definitions can vary by code. The allowed amount includes
    Medicare payment plus beneficiary cost sharing and third-party payment;
    Medicare payment is the amount paid by Medicare after deductible and
    coinsurance. Source averages are per service, but ``Tot_Srvcs`` may not be
    directly comparable across HCPCS because service-count definitions vary.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df must be a pandas DataFrame")

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    rules: dict[str, dict[str, Any]] = {}

    rules["missing_required_columns"] = _issue(
        "error", len(missing_columns), "Required schema columns are absent."
    )

    if "Rndrng_NPI" in df.columns:
        npi_missing = _missing_mask(df["Rndrng_NPI"])
        invalid_npi_mask = ~npi_missing & ~df["Rndrng_NPI"].map(
            lambda value: isinstance(value, str) and NPI_PATTERN.fullmatch(value) is not None
        )
        rules["missing_provider_identifiers"] = _issue(
            "error", int(npi_missing.sum()), "NPI is missing or blank."
        )
        rules["malformed_provider_identifiers"] = _issue(
            "error",
            int(invalid_npi_mask.sum()),
            "NPI must be a 10-digit string identifier; values are not displayed.",
        )
    else:
        rules["missing_provider_identifiers"] = _issue(
            "error", 0, "NPI column is absent; see missing_required_columns."
        )
        rules["malformed_provider_identifiers"] = _issue(
            "error", 0, "NPI column is absent; see missing_required_columns."
        )

    if "Rndrng_Prvdr_State_Abrvtn" in df.columns:
        state = df["Rndrng_Prvdr_State_Abrvtn"]
        state_missing = _missing_mask(state)
        wrong_state = ~state_missing & state.astype("string").ne("MD").fillna(False)
        not_md_count = int(state_missing.sum() + wrong_state.sum())
    else:
        not_md_count = 0
    rules["state_not_md_or_missing"] = _issue(
        "error", not_md_count, "Provider state must be MD and nonmissing for this sample."
    )

    missingness: dict[str, int] = {}
    numeric_type_problems: dict[str, str] = {}
    parse_failures: dict[str, int] = {}
    numeric_values: dict[str, pd.Series] = {}
    numeric_ready: dict[str, bool] = {}

    for column in REQUIRED_COLUMNS:
        if column in df.columns:
            missingness[column] = int(_missing_mask(df[column]).sum())

    for column in NUMERIC_COLUMNS:
        if column not in df.columns:
            continue
        series = df[column]
        if not is_numeric_dtype(series.dtype):
            numeric_type_problems[column] = str(series.dtype)
        blank_or_null = _missing_mask(series)
        parsed = pd.to_numeric(series.mask(blank_or_null), errors="coerce")
        parse_failures[column] = int((~blank_or_null & parsed.isna()).sum())
        numeric_values[column] = parsed
        numeric_ready[column] = is_numeric_dtype(series.dtype)

    rules["nonnumeric_measure_dtypes"] = _issue(
        "error",
        len(numeric_type_problems),
        "Numeric measures must have numeric pandas dtypes before value comparisons.",
    )
    rules["numeric_parse_failures"] = _issue(
        "error",
        sum(parse_failures.values()),
        "Nonblank numeric values that cannot be parsed; comparisons are skipped for nonnumeric columns.",
    )
    rules["missing_numeric_values"] = _issue(
        "review",
        sum(missingness.get(column, 0) for column in NUMERIC_COLUMNS),
        "Missing numeric measure values; rows are retained.",
    )

    nonfinite_count = 0
    negative_counts = 0
    zero_counts = 0
    noninteger_counts = 0
    negative_amounts = 0
    for column in NUMERIC_COLUMNS:
        if not numeric_ready.get(column, False):
            continue
        parsed = numeric_values[column]
        array = parsed.to_numpy(dtype="float64", na_value=np.nan)
        finite = np.isfinite(array)
        nonfinite_count += int((parsed.notna().to_numpy() & ~finite).sum())
        if column in COUNT_COLUMNS:
            negative_counts += int((finite & (array < 0)).sum())
            zero_counts += int((finite & (array == 0)).sum())
        if column in INTEGER_COUNT_COLUMNS:
            noninteger_counts += int(
                (finite & (np.abs(array - np.rint(array)) > 1e-9)).sum()
            )
        elif column in MONETARY_COLUMNS:
            negative_amounts += int((finite & (array < 0)).sum())

    rules["nonfinite_numeric_values"] = _issue(
        "error", nonfinite_count, "Infinite numeric measure values; NaN is reported as missing."
    )
    rules["negative_count_values"] = _issue(
        "review", negative_counts, "Negative beneficiary or service counts require review."
    )
    rules["zero_count_values"] = _issue(
        "review", zero_counts, "Zero count values are flagged separately for review."
    )
    rules["noninteger_count_values"] = _issue(
        "review",
        noninteger_counts,
        "Noninteger beneficiary and beneficiary-per-day counts require review; fractional service units in Tot_Srvcs are permitted.",
    )
    rules["negative_monetary_averages"] = _issue(
        "review", negative_amounts, "Negative average monetary measures require review."
    )

    if numeric_ready.get("Avg_Mdcr_Pymt_Amt", False) and numeric_ready.get(
        "Avg_Mdcr_Alowd_Amt", False
    ):
        payment = numeric_values["Avg_Mdcr_Pymt_Amt"]
        allowed = numeric_values["Avg_Mdcr_Alowd_Amt"]
        payment_array = payment.to_numpy(dtype="float64", na_value=np.nan)
        allowed_array = allowed.to_numpy(dtype="float64", na_value=np.nan)
        comparable = np.isfinite(payment_array) & np.isfinite(allowed_array)
        payment_gt_allowed = int(
            (comparable & (payment_array > allowed_array)).sum()
        )
    else:
        payment_gt_allowed = 0
    rules["payment_above_allowed_amount"] = _issue(
        "review",
        payment_gt_allowed,
        "Plausibility flag only; payment and allowed amounts have different definitions and this is not a conclusive data error.",
    )

    projected_source_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column != "sample_offset_block" and column in df.columns
    ]
    required_source_columns = [
        column for column in REQUIRED_COLUMNS if column != "sample_offset_block"
    ]
    try:
        if len(projected_source_columns) != len(required_source_columns):
            projected_duplicates = 0
            duplicate_note = (
                "Duplicate check unavailable because required CMS projection columns are missing."
            )
        else:
            projected_duplicates = int(
                df.duplicated(subset=projected_source_columns, keep="first").sum()
            )
            duplicate_note = (
                "Informational projected full-row duplicates only; HCPCS fields are excluded, "
                "so these are not confirmed source duplicates."
            )
    except TypeError:
        projected_duplicates = 0
        duplicate_note = (
            "Duplicate check unavailable because one or more fields contain unhashable values."
        )
    rules["projected_full_row_duplicates"] = _issue(
        "info", projected_duplicates, duplicate_note
    )

    severity_counts = {
        severity: sum(rule["count"] for rule in rules.values() if rule["severity"] == severity)
        for severity in ("error", "review", "info")
    }
    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "missing_required_columns": missing_columns,
        "missingness_by_column": missingness,
        "numeric_type_problems": numeric_type_problems,
        "numeric_parse_failures_by_column": parse_failures,
        "rules": rules,
        "issue_counts_by_severity": severity_counts,
        "notes": [
            "NPI is treated only as a string identifier; no arithmetic is performed on it.",
            "No rows are deleted or automatically repaired.",
            "Tot_Benes is a distinct-beneficiary count at provider-service grain and must not be summed across services.",
            "Payment relationship flags are review prompts, not proof of invalid CMS data.",
            "Allowed amounts include beneficiary and third-party liability; Medicare payment reflects the amount paid by Medicare after deductible and coinsurance.",
            "Source averages are per service, but service-count definitions can vary by HCPCS, limiting weighted comparisons across mixed services.",
            "Without HCPCS, apparent duplicates and mixed-service comparisons are limited.",
            "Severity totals sum rule observations; one row or value may trigger multiple rules.",
        ],
    }
