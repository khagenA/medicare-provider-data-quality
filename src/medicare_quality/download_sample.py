"""Download and validate a 100-row Maryland CMS 2024 pilot sample.

The CMS endpoint is the 2024 Medicare Physician & Other Practitioners - by
Provider and Service dataset. Only the explicitly allowed fields below are
requested; HCPCS_Cd and HCPCS_Desc are intentionally excluded.
"""

from __future__ import annotations

import json
import sys
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd


ENDPOINT = (
    "https://data.cms.gov/data-api/v1/dataset/"
    "92396110-2aed-4d63-a6a2-5d6207d46a29/data"
)
ALLOWED_FIELDS = [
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
]
NUMERIC_FIELDS = [
    "Tot_Benes",
    "Tot_Srvcs",
    "Tot_Bene_Day_Srvcs",
    "Avg_Sbmtd_Chrg",
    "Avg_Mdcr_Alowd_Amt",
    "Avg_Mdcr_Pymt_Amt",
    "Avg_Mdcr_Stdzd_Amt",
]
MAX_RECORDS = 100
OUTPUT_PATH = Path(__file__).resolve().parents[2] / "data" / "raw" / "cms_md_2024_pilot.csv"


def build_request_url() -> str:
    """Build the exact CMS request using documented query parameters."""
    query = urlencode(
        [
            ("column", ",".join(ALLOWED_FIELDS)),
            ("filter[Rndrng_Prvdr_State_Abrvtn]", "MD"),
            ("size", str(MAX_RECORDS)),
            ("offset", "0"),
        ]
    )
    return f"{ENDPOINT}?{query}"


def main() -> int:
    if OUTPUT_PATH.exists():
        print(f"Refusing to overwrite existing output: {OUTPUT_PATH}", file=sys.stderr)
        return 1

    request_url = build_request_url()
    print(f"Request URL: {request_url}")
    request = Request(request_url, headers={"Accept": "application/json"})

    try:
        with urlopen(request, timeout=30) as response:
            payload_bytes = response.read()
    except HTTPError as exc:
        print(f"CMS HTTP error: {exc.code} {exc.reason}", file=sys.stderr)
        return 1
    except (URLError, TimeoutError, HTTPException) as exc:
        print(f"CMS request error: {exc}", file=sys.stderr)
        return 1

    try:
        payload = json.loads(payload_bytes)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        print(f"Invalid JSON response: {exc}", file=sys.stderr)
        return 1

    if not isinstance(payload, list):
        print(
            f"Unexpected response format: expected a JSON list, got {type(payload).__name__}",
            file=sys.stderr,
        )
        return 1
    if len(payload) > MAX_RECORDS:
        print(
            f"Response exceeded requested limit: {len(payload)} > {MAX_RECORDS}",
            file=sys.stderr,
        )
        return 1
    if any(not isinstance(row, dict) for row in payload):
        print("Unexpected response format: every list item must be a JSON object", file=sys.stderr)
        return 1

    returned_fields = set().union(*(row.keys() for row in payload)) if payload else set()
    unexpected_fields = sorted(returned_fields - set(ALLOWED_FIELDS))
    missing_fields = [field for field in ALLOWED_FIELDS if field not in returned_fields]
    if unexpected_fields:
        print(f"Unexpected response fields: {unexpected_fields}", file=sys.stderr)
        return 1
    if "Rndrng_Prvdr_State_Abrvtn" not in returned_fields:
        print("Required state field is missing; cannot validate MD filter", file=sys.stderr)
        return 1

    df = pd.DataFrame(payload)
    for field in ALLOWED_FIELDS:
        if field not in df.columns:
            df[field] = pd.NA
    df = df[ALLOWED_FIELDS]

    # CMS API responses use strings for all values. Normalize blanks but keep
    # identifiers as strings so leading zeroes and identifier formatting stay intact.
    df = df.replace(r"^\s*$", pd.NA, regex=True)
    if "Rndrng_NPI" in df.columns:
        df["Rndrng_NPI"] = df["Rndrng_NPI"].astype("string")

    state_values = df["Rndrng_Prvdr_State_Abrvtn"].astype("string")
    if not state_values.eq("MD").all():
        bad_count = int((~state_values.eq("MD")).sum())
        print(f"State validation failed: {bad_count} rows are not MD", file=sys.stderr)
        return 1

    numeric_results: dict[str, dict[str, int]] = {}
    for field in NUMERIC_FIELDS:
        raw = df[field].copy()
        nonblank = raw.notna()
        converted = pd.to_numeric(raw, errors="coerce")
        failures = int((nonblank & converted.isna()).sum())
        missing = int(converted.isna().sum())
        numeric_results[field] = {
            "converted": int(converted.notna().sum()),
            "parse_failures": failures,
            "missing_after_conversion": missing,
        }
        df[field] = converted

    missingness = {field: int(df[field].isna().sum()) for field in df.columns}
    distinct_npis = int(df["Rndrng_NPI"].nunique(dropna=True))

    # Exclusive creation protects against overwriting a file created after the
    # initial existence check.
    try:
        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with OUTPUT_PATH.open("x", encoding="utf-8", newline="") as output_file:
            df.to_csv(output_file, index=False)
    except FileExistsError:
        print(f"Refusing to overwrite existing output: {OUTPUT_PATH}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Could not save pilot CSV: {exc}", file=sys.stderr)
        return 1

    print(f"Rows retrieved and saved: {len(df)}")
    print(f"Distinct NPI count: {distinct_npis}")
    print(f"Columns returned by CMS: {sorted(returned_fields)}")
    print(f"Unexpected columns: {unexpected_fields}")
    print(f"Missing allowlisted columns: {missing_fields}")
    print(f"Numeric conversion results: {json.dumps(numeric_results, sort_keys=True)}")
    print(f"Missing values by column: {json.dumps(missingness, sort_keys=True)}")
    print(f"Saved: {OUTPUT_PATH}")
    print(
        "Sample limitation: this is the first ordered API page, not a random or "
        "representative sample, and it may contain few distinct providers."
    )
    print(
        "Grain limitation: excluding HCPCS prevents exact provider-service grain "
        "duplicate detection."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
