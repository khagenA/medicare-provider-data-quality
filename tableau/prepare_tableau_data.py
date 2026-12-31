"""Create validated, aggregate-only CSVs for Tableau import."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_PATH = PROJECT_ROOT / "data" / "raw" / "cms_md_2024_analysis_5000.csv"
EXPORT_DIR = Path(__file__).resolve().parent / "exports"
EXPECTED_SHA256 = "01b91e89c0cc1a3ae2f6abb91189a9e38b0e106c2f9453077ee49279a53ef8b9"
EXPECTED_ROWS = 5_000
MINIMUM_BAND_COUNT = 11

SOURCE_COLUMNS = [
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
]

# Match the notebook's numeric conversion and negative-value checks.
NUMERIC_COLUMNS = [
    "Tot_Benes",
    "Tot_Srvcs",
    "Tot_Bene_Day_Srvcs",
    "Avg_Sbmtd_Chrg",
    "Avg_Mdcr_Alowd_Amt",
    "Avg_Mdcr_Pymt_Amt",
    "Avg_Mdcr_Stdzd_Amt",
]
CHECKED_NEGATIVE_COLUMNS = NUMERIC_COLUMNS[:-1]

# Fixed left-inclusive, right-exclusive intervals. The final interval has no
# upper bound. These wide upper-tail bands keep all published cells >= 11.
PAYMENT_BANDS = [
    ("0 to <10", 0.0, 10.0),
    ("10 to <25", 10.0, 25.0),
    ("25 to <50", 25.0, 50.0),
    ("50 to <100", 50.0, 100.0),
    ("100 to <250", 100.0, 250.0),
    ("250 to <500", 250.0, 500.0),
    ("500 to <1,000", 500.0, 1_000.0),
    ("1,000+", 1_000.0, None),
]
SERVICE_BANDS = [
    ("0 to <25", 0.0, 25.0),
    ("25 to <50", 25.0, 50.0),
    ("50 to <100", 50.0, 100.0),
    ("100 to <250", 100.0, 250.0),
    ("250 to <500", 250.0, 500.0),
    ("500 to <1,000", 500.0, 1_000.0),
    ("1,000 to <2,500", 1_000.0, 2_500.0),
    ("2,500 to <5,000", 2_500.0, 5_000.0),
    ("5,000 to <10,000", 5_000.0, 10_000.0),
    ("10,000+", 10_000.0, None),
]

FORBIDDEN_SOURCE_COLUMNS = {
    "Rndrng_NPI",
    "Rndrng_Prvdr_Type",
    "Place_Of_Srvc",
    "Tot_Benes",
    "Tot_Bene_Day_Srvcs",
    "Avg_Sbmtd_Chrg",
    "Avg_Mdcr_Alowd_Amt",
    "Avg_Mdcr_Pymt_Amt",
    "Avg_Mdcr_Stdzd_Amt",
    "sample_offset_block",
    "HCPCS_Cd",
    "HCPCS_Desc",
    "CPT_Cd",
    "CPT_Desc",
}


def require(condition: bool, message: str) -> None:
    """Raise a useful validation error instead of emitting questionable data."""
    if not condition:
        raise ValueError(message)


def validate_baseline(actual: dict[str, float | int]) -> None:
    """Compare computed metrics to the verified notebook baseline."""
    expected = {
        "sample_record_count": 5_000,
        "distinct_npi_count": 567,
        "missing_value_count": 0,
        "negative_value_count": 0,
        "projected_duplicate_count": 3,
        "low_flag_count": 0,
        "high_flag_count": 279,
    }
    for name, value in expected.items():
        require(actual[name] == value, f"Baseline mismatch for {name}: {actual[name]} != {value}")

    rounded = {
        "median_total_services": 49.00,
        "median_average_payment": 57.45,
        "payment_q1": 22.33,
        "payment_q3": 97.43,
        "payment_iqr": 75.10,
        "payment_lower_fence": -90.31,
        "payment_upper_fence": 210.07,
        "flag_rate_pct": 5.58,
    }
    for name, expected_value in rounded.items():
        require(
            round(float(actual[name]), 2) == expected_value,
            f"Baseline mismatch for {name}: {actual[name]} (expected {expected_value:.2f} when rounded)",
        )


def make_distribution(
    values: pd.Series, bands: list[tuple[str, float, float | None]], value_name: str
) -> pd.DataFrame:
    """Count each value in exactly one fixed interval and protect small cells."""
    numeric = pd.to_numeric(values, errors="coerce")
    require(numeric.notna().all(), f"{value_name} contains missing or nonnumeric values")
    array = numeric.to_numpy(dtype=float)
    require(np.isfinite(array).all(), f"{value_name} contains non-finite values")
    require((array >= 0).all(), f"{value_name} contains negative values")

    membership = np.zeros(len(array), dtype=np.int8)
    rows: list[dict[str, object]] = []
    for order, (label, lower, upper) in enumerate(bands, start=1):
        mask = array >= lower
        if upper is not None:
            mask &= array < upper
        membership += mask
        count = int(mask.sum())
        require(
            count >= MINIMUM_BAND_COUNT,
            f"{value_name} band {label!r} has only {count} records; merge it before export",
        )
        rows.append(
            {
                "payment_band" if value_name == "payment" else "service_band": label,
                "band_order": order,
                "lower_bound": lower,
                "upper_bound": upper,
                "record_count": count,
            }
        )
    require(
        (membership == 1).all(), f"{value_name} bands are not mutually exclusive and exhaustive"
    )
    result = pd.DataFrame(rows)
    require(
        int(result["record_count"].sum()) == len(values), f"{value_name} band total is incorrect"
    )
    return result


def compute_exports(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compute sample-level summary tables without returning row-level data."""
    payment = df["Avg_Mdcr_Pymt_Amt"]
    finite_payment = payment[payment.notna() & np.isfinite(payment)]
    require(not finite_payment.empty, "No finite payment observations are available")

    q1 = float(finite_payment.quantile(0.25))
    q3 = float(finite_payment.quantile(0.75))
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    low_flags = finite_payment < lower_fence
    high_flags = finite_payment > upper_fence
    low_count = int(low_flags.sum())
    high_count = int(high_flags.sum())
    total_flag_count = low_count + high_count

    negative_value_count = int(df[CHECKED_NEGATIVE_COLUMNS].lt(0).sum().sum())
    metrics: dict[str, float | int] = {
        "sample_record_count": len(df),
        "distinct_npi_count": int(df["Rndrng_NPI"].nunique(dropna=True)),
        "missing_value_count": int(df.isna().sum().sum()),
        "negative_value_count": negative_value_count,
        "projected_duplicate_count": int(df.duplicated().sum()),
        "median_total_services": float(df["Tot_Srvcs"].median()),
        "median_average_payment": float(payment.median()),
        "payment_q1": q1,
        "payment_q3": q3,
        "payment_iqr": iqr,
        "payment_lower_fence": lower_fence,
        "payment_upper_fence": upper_fence,
        "low_flag_count": low_count,
        "high_flag_count": high_count,
        "total_flag_count": total_flag_count,
        "flag_rate_pct": total_flag_count / len(df) * 100 if len(df) else 0.0,
    }
    validate_baseline(metrics)

    overview = pd.DataFrame(
        [
            {
                "reporting_year": 2024,
                "geography": "Maryland",
                "sample_method": (
                    "Nonrandom five-block sample: 1,000 Maryland rows per block, "
                    "sorted by rendering NPI at offsets 0, 45,000, 90,000, 135,000, and 180,000"
                ),
                **metrics,
            }
        ]
    )
    payment_distribution = make_distribution(payment, PAYMENT_BANDS, "payment")
    service_distribution = make_distribution(df["Tot_Srvcs"], SERVICE_BANDS, "services")

    screening_rows = [
        {
            "screening_status": "Not flagged",
            "sort_order": 1,
            "record_count": len(df) - total_flag_count,
            "percentage": (len(df) - total_flag_count) / len(df) * 100,
        }
    ]
    if low_count:
        screening_rows.append(
            {
                "screening_status": "Low IQR flag",
                "sort_order": 2,
                "record_count": low_count,
                "percentage": low_count / len(df) * 100,
            }
        )
    screening_rows.append(
        {
            "screening_status": "High IQR flag",
            "sort_order": 3 if low_count else 2,
            "record_count": high_count,
            "percentage": high_count / len(df) * 100,
        }
    )
    screening = pd.DataFrame(screening_rows)

    require(
        int(overview.loc[0, "total_flag_count"]) == low_count + high_count,
        "Overview flag totals do not reconcile",
    )
    require(
        int(screening["record_count"].sum()) == len(df),
        "Screening counts do not sum to the input row count",
    )
    require(
        np.isclose(screening["percentage"].sum(), 100.0, atol=1e-12),
        "Screening percentages do not sum to 100",
    )

    outputs = {
        "overview.csv": overview,
        "payment_distribution.csv": payment_distribution,
        "service_distribution.csv": service_distribution,
        "iqr_screening.csv": screening,
    }
    source_identifiers = set(df["Rndrng_NPI"].dropna().astype(str))
    for filename, frame in outputs.items():
        forbidden = FORBIDDEN_SOURCE_COLUMNS.intersection(frame.columns)
        require(not forbidden, f"Forbidden source columns in {filename}: {sorted(forbidden)}")
        require("Rndrng_Prvdr_State_Abrvtn" not in frame.columns, f"Raw state field in {filename}")
        if "record_count" in frame.columns:
            require(
                (frame["record_count"] >= MINIMUM_BAND_COUNT).all(),
                f"A published aggregate cell in {filename} contains fewer than {MINIMUM_BAND_COUNT} records",
            )
        serialized = frame.to_csv(index=False)
        identifier_like_values = set(re.findall(r"(?<!\d)\d{10}(?!\d)", serialized))
        require(
            not identifier_like_values.intersection(source_identifiers),
            f"A source NPI value was found in {filename}",
        )
        require(
            not re.search(r"(?i)HCPCS|CPT", serialized),
            f"Restricted code terminology was found in {filename}",
        )
        require(
            not re.search(
                r"(?i)[A-Z]:\\Users\\|/home/[^/\s]+|api[_-]?key|password|secret|token", serialized
            ),
            f"A path or secret-like value was found in {filename}",
        )
    return outputs


def main() -> None:
    require(INPUT_PATH.is_file(), f"Expected input CSV is missing: {INPUT_PATH}")
    digest = hashlib.sha256(INPUT_PATH.read_bytes()).hexdigest()
    require(digest == EXPECTED_SHA256, f"Input CSV SHA-256 mismatch: {digest}")

    if EXPORT_DIR.exists():
        raise FileExistsError(f"Refusing to overwrite existing export directory: {EXPORT_DIR}")

    df = pd.read_csv(INPUT_PATH, dtype={"Rndrng_NPI": "string"})
    require(
        list(df.columns) == SOURCE_COLUMNS,
        "Input schema differs from the verified 12-column baseline",
    )
    require(
        df.shape == (EXPECTED_ROWS, len(SOURCE_COLUMNS)), f"Unexpected input dimensions: {df.shape}"
    )
    require(
        df["Rndrng_Prvdr_State_Abrvtn"].eq("MD").all(),
        "All input rows must be Maryland observations",
    )

    for column in NUMERIC_COLUMNS:
        converted = pd.to_numeric(df[column], errors="coerce")
        require(
            (df[column].notna() & converted.isna()).sum() == 0,
            f"Numeric conversion failed for {column}",
        )
        require(converted.notna().all(), f"Missing values in numeric field {column}")
        require(
            np.isfinite(converted.to_numpy(dtype=float)).all(), f"Non-finite values in {column}"
        )
        df[column] = converted

    outputs = compute_exports(df)
    # Recheck immediately before creating outputs to detect unexpected input changes.
    require(
        hashlib.sha256(INPUT_PATH.read_bytes()).hexdigest() == EXPECTED_SHA256,
        "Input CSV changed during processing",
    )
    EXPORT_DIR.mkdir(parents=True, exist_ok=False)
    for filename, frame in outputs.items():
        frame.to_csv(EXPORT_DIR / filename, index=False)
    print(f"Created {len(outputs)} aggregate CSV files in {EXPORT_DIR}")
    for filename, frame in outputs.items():
        print(f"{filename}: {len(frame)} rows, {len(frame.columns)} columns")


if __name__ == "__main__":
    main()
