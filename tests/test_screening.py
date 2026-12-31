import numpy as np
import pandas as pd

from medicare_quality.screening import global_iqr, provider_type_iqr


def test_global_strict_boundaries_and_missing():
    result = global_iqr(pd.Series([-3, 0, 1, 2, 5, np.nan, np.inf]))
    assert result["eligible"] == 5
    assert result["lower"] == -3
    assert result["upper"] == 5
    assert not result["low_mask"].any()
    assert not result["high_mask"].any()


def test_sparse_fallback_missing_groups_and_overlapping_events():
    values = [1, 2, 3, 4] * 10 + [100, 0, -1, np.nan, np.inf, 10000]
    frame = pd.DataFrame(
        {"Rndrng_Prvdr_Type": ["A"] * 40 + ["B"] * 5 + [None], "x": values, "y": values}
    )
    before = frame.copy(deep=True)
    result = provider_type_iqr(frame, ["x", "y"])
    assert result["events"] == 2
    assert result["distinct_rows"] == 1
    summary = result["summary"]["x"]
    assert summary["eligible"] == 41
    assert summary["fallback_rows"] == 1
    assert summary["group_rows"] == 40
    assert summary["screened_rows"] == 41
    pd.testing.assert_frame_equal(frame, before)


def test_zero_iqr_large_group_is_excluded_without_fallback():
    frame = pd.DataFrame(
        {"Rndrng_Prvdr_Type": ["A"] * 31 + ["B"] * 40, "x": [1] * 30 + [100] + [1, 2, 3, 4] * 10}
    )
    result = provider_type_iqr(frame, ["x"])
    assert result["summary"]["x"]["zero_iqr_excluded_rows"] == 31
    assert result["events"] == 0


def test_zero_iqr_fallback_and_empty_input():
    frame = pd.DataFrame({"Rndrng_Prvdr_Type": ["A"] * 4, "x": [1, 1, 1, 1]})
    assert provider_type_iqr(frame, ["x"])["summary"]["x"]["zero_iqr_excluded_rows"] == 4
    assert provider_type_iqr(frame.iloc[:0], ["x"])["events"] == 0
