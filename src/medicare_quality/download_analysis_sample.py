"""Retrieve a limited, systematically selected 2024 Maryland CMS sample."""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
import hashlib

from medicare_quality.atomic import write_new
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd


ENDPOINT = "https://data.cms.gov/data-api/v1/dataset/335e5f35-eca6-482d-87b3-f99883e213e3/data"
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
EXPECTED_MD_ROWS = 228_520
BLOCK_SIZE = 1_000
OFFSETS = (0, 45_000, 90_000, 135_000, 180_000)
TIMEOUT_SECONDS = 60
OUTPUT_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "raw" / "cms_md_2024_analysis_5000_retrieved.csv"
)


def request_url(base_url: str, params: list[tuple[str, str]]) -> str:
    return f"{base_url}?{urlencode(params)}"


def fetch_json(url: str) -> object:
    request = Request(url, headers={"Accept": "application/json"})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read())


def stop(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def main() -> int:
    retrieval_date = date.today().isoformat()
    if OUTPUT_PATH.exists() or OUTPUT_PATH.with_suffix(".manifest.json").exists():
        return stop(f"Refusing to overwrite existing output: {OUTPUT_PATH}")

    state_field = "Rndrng_Prvdr_State_Abrvtn"
    stats_url = request_url(f"{ENDPOINT}/stats", [(f"filter[{state_field}]", "MD")])
    print(f"Source endpoint: {ENDPOINT}")
    print(f"Filtered stats request: {stats_url}")
    print(f"Retrieval date: {retrieval_date}")

    try:
        stats = fetch_json(stats_url)
    except HTTPError as exc:
        return stop(f"CMS stats HTTP error: {exc.code} {exc.reason}")
    except (URLError, TimeoutError, HTTPException, json.JSONDecodeError, UnicodeDecodeError) as exc:
        return stop(f"CMS stats request/JSON error: {exc}")

    if not isinstance(stats, dict) or "found_rows" not in stats:
        return stop("CMS stats response is missing the expected found_rows value")
    try:
        found_rows = int(stats["found_rows"])
    except (TypeError, ValueError):
        return stop(f"CMS returned an invalid found_rows value: {stats['found_rows']!r}")

    max_required = max(OFFSETS) + BLOCK_SIZE
    print(f"Maryland filtered found_rows: {found_rows}")
    print(f"Maryland rows expected from prior verification: {EXPECTED_MD_ROWS}")
    if found_rows != EXPECTED_MD_ROWS:
        return stop(
            "Maryland filtered row count changed from the verified value; "
            "stopping without retrieving data blocks."
        )
    if found_rows < max_required:
        return stop(
            f"Maryland rows ({found_rows}) are insufficient for the planned "
            f"offsets ending at {max_required - 1}; stopping."
        )

    requests = []
    blocks: list[pd.DataFrame] = []
    block_conversion: dict[int, dict[str, dict[str, int]]] = {}
    for offset in OFFSETS:
        params = [
            ("column", ",".join(ALLOWED_FIELDS)),
            (f"filter[{state_field}]", "MD"),
            ("sort", "Rndrng_NPI"),
            ("size", str(BLOCK_SIZE)),
            ("offset", str(offset)),
        ]
        requests.append(params)
        url = request_url(ENDPOINT, params)
        print(f"Data request offset {offset}: {url}")
        try:
            payload = fetch_json(url)
        except HTTPError as exc:
            return stop(f"CMS HTTP error at offset {offset}: {exc.code} {exc.reason}")
        except (
            URLError,
            TimeoutError,
            HTTPException,
            json.JSONDecodeError,
            UnicodeDecodeError,
        ) as exc:
            return stop(f"CMS request/JSON error at offset {offset}: {exc}")

        if not isinstance(payload, list):
            return stop(f"Offset {offset}: expected a JSON list response")
        if len(payload) != BLOCK_SIZE:
            return stop(f"Offset {offset}: expected {BLOCK_SIZE} records, received {len(payload)}")
        if any(not isinstance(row, dict) for row in payload):
            return stop(f"Offset {offset}: response contains a non-object list item")

        for row_number, row in enumerate(payload):
            row_fields = set(row)
            unexpected = row_fields - set(ALLOWED_FIELDS)
            missing = set(ALLOWED_FIELDS) - row_fields
            if unexpected or missing:
                return stop(
                    f"Offset {offset}, row {row_number}: field validation failed; "
                    f"unexpected={sorted(unexpected)}, missing={sorted(missing)}"
                )
            if row[state_field] != "MD":
                return stop(f"Offset {offset}, row {row_number}: returned state is not MD")

        df = pd.DataFrame(payload, columns=ALLOWED_FIELDS)
        df = df.replace(r"^\s*$", pd.NA, regex=True)
        df["Rndrng_NPI"] = df["Rndrng_NPI"].astype("string")

        conversions: dict[str, dict[str, int]] = {}
        for field in NUMERIC_FIELDS:
            raw = df[field].copy()
            nonblank = raw.notna()
            converted = pd.to_numeric(raw, errors="coerce")
            conversions[field] = {
                "converted": int(converted.notna().sum()),
                "parse_failures": int((nonblank & converted.isna()).sum()),
                "missing_after_conversion": int(converted.isna().sum()),
            }
            if conversions[field]["parse_failures"]:
                return stop(f"Numeric parse failure at offset {offset}, field {field}")
            df[field] = converted

        df["sample_offset_block"] = offset
        blocks.append(df)
        block_conversion[offset] = conversions

    combined = pd.concat(blocks, ignore_index=True)
    if len(combined) != 5_000:
        return stop(f"Combined sample should have 5000 records, got {len(combined)}")
    if combined["sample_offset_block"].nunique() != len(OFFSETS):
        return stop("Sample offset provenance validation failed")
    if combined["sample_offset_block"].value_counts().to_dict() != {
        offset: BLOCK_SIZE for offset in OFFSETS
    }:
        return stop("One or more offset blocks changed size during combination")
    if not combined[state_field].eq("MD").all():
        return stop("Combined sample contains a non-Maryland state value")

    source_duplicate_count = int(combined.duplicated(subset=ALLOWED_FIELDS).sum())
    output_duplicate_count = int(combined.duplicated().sum())
    distinct_npis = int(combined["Rndrng_NPI"].nunique(dropna=True))
    provider_type_counts = combined["Rndrng_Prvdr_Type"].value_counts(dropna=False)
    missingness = {field: int(combined[field].isna().sum()) for field in combined.columns}

    try:
        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        content = combined.to_csv(index=False).encode("utf-8")
        manifest = {
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "reporting_year": 2024,
            "endpoint": ENDPOINT,
            "source_filtered_rows": found_rows,
            "selected_rows": len(combined),
            "offsets": list(OFFSETS),
            "requests": requests,
            "stats_request": stats_url,
            "schema": {c: str(combined[c].dtype) for c in combined},
            "sha256": hashlib.sha256(content).hexdigest(),
            "provenance": "new retrieval; historical snapshot equivalence unverified",
            "sort": "Rndrng_NPI; tie order unspecified",
        }
        manifest_path = OUTPUT_PATH.with_suffix(".manifest.json")
        # Publish metadata first. A crash may leave an orphan manifest, which
        # blocks retries until deliberately reconciled. No partial CSV is visible.
        write_new(manifest_path, json.dumps(manifest, indent=2).encode())
        try:
            write_new(OUTPUT_PATH, content)
        except BaseException:
            manifest_path.unlink()
            raise
    except FileExistsError:
        return stop(f"Refusing to overwrite existing output: {OUTPUT_PATH}")
    except OSError as exc:
        return stop(f"Could not save analysis sample: {exc}")

    print(f"Rows saved: {len(combined)}")
    print(f"Distinct provider NPI count: {distinct_npis}")
    print(f"Provider type counts: {provider_type_counts.to_dict()}")
    print(f"Missingness by column: {json.dumps(missingness, sort_keys=True)}")
    print(f"Numeric parsing by offset: {json.dumps(block_conversion, sort_keys=True)}")
    print(f"Full-row duplicates across CMS fields: {source_duplicate_count}")
    print(f"Full-row duplicates including sample_offset_block: {output_duplicate_count}")
    print(f"Saved: {OUTPUT_PATH}")
    print(
        "Method: five size-1000 Maryland-filtered blocks sorted by NPI ascending "
        f"at offsets {list(OFFSETS)}."
    )
    print(
        "Limitations: this is a nonrandom, systematically selected exploratory "
        "sample; NPI sort ties may make a subsequent retrieval differ."
    )
    print(
        "Provider-level totals from these rows are sample-limited and do not "
        "represent complete Medicare provider totals."
    )
    print(
        "HCPCS fields are excluded, so provider-service grain duplicate detection "
        "and code-specific comparisons are unavailable."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (HTTPError, URLError, TimeoutError, HTTPException) as exc:
        raise SystemExit(stop(f"CMS request failed: {exc}"))
