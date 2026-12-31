"""Historical IQR definitions. Masks are positional and remain local to callers."""

import numpy as np
import pandas as pd

MEASURES = ("Tot_Srvcs", "Avg_Sbmtd_Chrg", "Avg_Mdcr_Alowd_Amt", "Avg_Mdcr_Pymt_Amt")


def global_iqr(values):
    """Screen finite observations with linear quantiles and strict fences."""
    numeric = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float, na_value=np.nan)
    eligible = np.isfinite(numeric)
    q1, q3 = np.quantile(numeric[eligible], [0.25, 0.75]) if eligible.any() else (np.nan, np.nan)
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {
        "eligible": int(eligible.sum()),
        "q1": float(q1),
        "q3": float(q3),
        "iqr": float(iqr),
        "lower": float(low),
        "upper": float(high),
        "low_mask": eligible & (numeric < low),
        "high_mask": eligible & (numeric > high),
    }


def provider_type_iqr(frame, measures=MEASURES, min_group_rows=30):
    """Positive finite values with nonmissing types, sparse-group global fallback.

    Missing group labels are excluded before estimating the fallback, matching
    the original notebook's dropna. Zero-IQR comparison groups are excluded.
    """
    if min_group_rows < 1:
        raise ValueError("min_group_rows must be positive")
    masks, summaries = {}, {}
    for measure in measures:
        work = frame[["Rndrng_Prvdr_Type", measure]].copy().reset_index(drop=True)
        work[measure] = pd.to_numeric(work[measure], errors="coerce")
        work = work.replace([np.inf, -np.inf], np.nan).dropna()
        work = work[work[measure] > 0]
        fallback = global_iqr(work[measure])
        flags = np.zeros(len(frame), dtype=bool)
        counts = dict(
            eligible=len(work),
            group_rows=0,
            fallback_rows=0,
            zero_iqr_excluded_rows=0,
            screened_rows=0,
            eligible_groups=0,
        )
        for _, group in work.groupby("Rndrng_Prvdr_Type", sort=False):
            large = len(group) >= min_group_rows
            counts["group_rows" if large else "fallback_rows"] += len(group)
            counts["eligible_groups"] += int(large)
            fence = global_iqr(group[measure]) if large else fallback
            if not np.isfinite(fence["iqr"]) or fence["iqr"] <= 0:
                counts["zero_iqr_excluded_rows"] += len(group)
                continue
            counts["screened_rows"] += len(group)
            flags[group.index] = (group[measure] < fence["lower"]) | (
                group[measure] > fence["upper"]
            )
        counts["flags"] = int(flags.sum())
        masks[measure], summaries[measure] = flags, counts
    any_flags = (
        np.logical_or.reduce(list(masks.values())) if masks else np.zeros(len(frame), dtype=bool)
    )
    return {
        "masks": masks,
        "summary": summaries,
        "events": sum(int(m.sum()) for m in masks.values()),
        "distinct_rows": int(any_flags.sum()),
    }
