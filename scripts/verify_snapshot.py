"""Check snapshot identity before parsing and reproducing historical results."""

from pathlib import Path
from io import BytesIO
import json
import sys

import pandas as pd
from medicare_quality.snapshot import EXPECTED_SHA256, read_verified_snapshot
from medicare_quality.screening import provider_type_iqr, global_iqr
from medicare_quality.validation import validate_medicare_data

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
from tableau.prepare_tableau_data import compute_exports


def verify_snapshot(path):
    content = read_verified_snapshot(path)
    df = pd.read_csv(BytesIO(content), dtype={"Rndrng_NPI": "string"})
    r = provider_type_iqr(df)
    g = global_iqr(df.Avg_Mdcr_Pymt_Amt)
    assert [s["flags"] for s in r["summary"].values()] == [580, 349, 283, 301]
    assert r["events"] == 1513 and r["distinct_rows"] == 1018
    assert int(g["high_mask"].sum()) == 279
    assert validate_medicare_data(df)["issue_counts_by_severity"] == {
        "error": 0,
        "review": 0,
        "info": 3,
    }
    exports = compute_exports(df)
    for name, frame in exports.items():
        pd.testing.assert_frame_equal(
            frame,
            pd.read_csv(PROJECT_ROOT / "tableau" / "exports" / name),
            check_dtype=False,
            rtol=1e-12,
        )
    return {
        "sha256": EXPECTED_SHA256,
        "screening": r["summary"],
        "events": r["events"],
        "distinct_rows": r["distinct_rows"],
        "global_high": int(g["high_mask"].sum()),
        "exports_verified": list(exports),
    }


def main(path=None):
    if path is None:
        path = PROJECT_ROOT / "data" / "raw" / "cms_md_2024_analysis_5000.csv"
    try:
        result = verify_snapshot(path)
    except (OSError, ValueError, AssertionError) as exc:
        print(f"Historical verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
