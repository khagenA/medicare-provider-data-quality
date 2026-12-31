from pathlib import Path
import json
import hashlib
import sys

sys.path.insert(0, "src")
sys.path.insert(0, str(Path.cwd()))
import pandas as pd
from medicare_quality.screening import provider_type_iqr, global_iqr
from medicare_quality.validation import validate_medicare_data
from tableau.prepare_tableau_data import compute_exports

p = Path("data/raw/cms_md_2024_analysis_5000.csv")
df = pd.read_csv(p, dtype={"Rndrng_NPI": "string"})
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
        frame, pd.read_csv(Path("tableau/exports") / name), check_dtype=False, rtol=1e-12
    )
print(
    json.dumps(
        {
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "screening": r["summary"],
            "events": r["events"],
            "distinct_rows": r["distinct_rows"],
            "global_high": int(g["high_mask"].sum()),
            "exports_verified": list(exports),
        },
        indent=2,
    )
)
