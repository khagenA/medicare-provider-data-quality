import copy
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medicare_quality.validation import validate_medicare_data


def valid_frame() -> pd.DataFrame:
    """Return synthetic validator input; identifiers below are test fixtures only."""
    return pd.DataFrame(
        {
            "Rndrng_NPI": pd.Series(["1234567890", "0987654321"], dtype="string"),
            "Rndrng_Prvdr_State_Abrvtn": ["MD", "MD"],
            "Rndrng_Prvdr_Type": ["Internal Medicine", "Cardiology"],
            "Place_Of_Srvc": ["F", "O"],
            "Tot_Benes": [12, 18],
            "Tot_Srvcs": [15.0, 20.0],
            "Tot_Bene_Day_Srvcs": [14, 19],
            "Avg_Sbmtd_Chrg": [100.0, 200.0],
            "Avg_Mdcr_Alowd_Amt": [80.0, 160.0],
            "Avg_Mdcr_Pymt_Amt": [60.0, 120.0],
            "Avg_Mdcr_Stdzd_Amt": [61.0, 121.0],
            "sample_offset_block": [0, 0],
        }
    )


def count(result, rule):
    return result["rules"][rule]["count"]


def test_valid_data_has_no_error_or_review_flags():
    result = validate_medicare_data(valid_frame())
    assert result["row_count"] == 2
    assert result["issue_counts_by_severity"] == {"error": 0, "review": 0, "info": 0}


def test_missing_required_column_is_reported():
    df = valid_frame().drop(columns="Rndrng_Prvdr_Type")
    result = validate_medicare_data(df)
    assert result["missing_required_columns"] == ["Rndrng_Prvdr_Type"]
    assert count(result, "missing_required_columns") == 1


def test_missing_npi_is_reported_without_exposing_value():
    df = valid_frame()
    df.loc[0, "Rndrng_NPI"] = pd.NA
    result = validate_medicare_data(df)
    assert count(result, "missing_provider_identifiers") == 1
    assert "1234567890" not in repr(result)


def test_malformed_npi_is_reported():
    df = valid_frame()
    df.loc[0, "Rndrng_NPI"] = "12345x7890"
    result = validate_medicare_data(df)
    assert count(result, "malformed_provider_identifiers") == 1


def test_wrong_state_is_reported():
    df = valid_frame()
    df.loc[1, "Rndrng_Prvdr_State_Abrvtn"] = "VA"
    result = validate_medicare_data(df)
    assert count(result, "state_not_md_or_missing") == 1


def test_negative_count_is_reported():
    df = valid_frame()
    df.loc[0, "Tot_Benes"] = -1
    result = validate_medicare_data(df)
    assert count(result, "negative_count_values") == 1


def test_noninteger_count_is_a_separate_review_flag():
    df = valid_frame()
    df["Tot_Bene_Day_Srvcs"] = df["Tot_Bene_Day_Srvcs"].astype("float64")
    df.loc[0, "Tot_Bene_Day_Srvcs"] = 2.5
    result = validate_medicare_data(df)
    assert count(result, "noninteger_count_values") == 1
    assert result["rules"]["noninteger_count_values"]["severity"] == "review"


def test_noninteger_beneficiary_count_is_reviewed():
    df = valid_frame()
    df["Tot_Benes"] = df["Tot_Benes"].astype("float64")
    df.loc[0, "Tot_Benes"] = 2.5
    result = validate_medicare_data(df)
    assert count(result, "noninteger_count_values") == 1
    assert result["rules"]["noninteger_count_values"]["severity"] == "review"


def test_fractional_service_units_are_allowed():
    df = valid_frame()
    df.loc[0, "Tot_Srvcs"] = 15.5
    result = validate_medicare_data(df)
    assert count(result, "noninteger_count_values") == 0
    assert result["rules"]["negative_count_values"]["count"] == 0
    assert result["rules"]["zero_count_values"]["count"] == 0


def test_negative_amount_is_reported():
    df = valid_frame()
    df.loc[0, "Avg_Sbmtd_Chrg"] = -0.5
    result = validate_medicare_data(df)
    assert count(result, "negative_monetary_averages") == 1


def test_missing_numeric_value_is_reported():
    df = valid_frame()
    df.loc[0, "Avg_Sbmtd_Chrg"] = float("nan")
    result = validate_medicare_data(df)
    assert result["missingness_by_column"]["Avg_Sbmtd_Chrg"] == 1
    assert count(result, "missing_numeric_values") == 1


def test_nonfinite_numeric_measure_is_reported():
    df = valid_frame()
    df.loc[0, "Avg_Mdcr_Pymt_Amt"] = float("inf")
    result = validate_medicare_data(df)
    assert count(result, "nonfinite_numeric_values") == 1


def test_invalid_numeric_type_and_parse_failure_are_reported():
    df = valid_frame()
    df["Tot_Srvcs"] = pd.Series(["15", "not-a-number"], dtype="object")
    result = validate_medicare_data(df)
    assert result["numeric_type_problems"]["Tot_Srvcs"] == "object"
    assert result["numeric_parse_failures_by_column"]["Tot_Srvcs"] == 1
    assert count(result, "nonnumeric_measure_dtypes") == 1
    assert count(result, "numeric_parse_failures") == 1


def test_payment_above_allowed_amount_is_review_only():
    df = valid_frame()
    df.loc[0, "Avg_Mdcr_Pymt_Amt"] = 90.0
    result = validate_medicare_data(df)
    assert count(result, "payment_above_allowed_amount") == 1
    assert result["rules"]["payment_above_allowed_amount"]["severity"] == "review"


def test_projected_duplicates_are_informational_not_confirmed_errors():
    duplicate = valid_frame().iloc[[0]].copy()
    duplicate["sample_offset_block"] = 45_000
    df = pd.concat([valid_frame(), duplicate], ignore_index=True)
    result = validate_medicare_data(df)
    assert count(result, "projected_full_row_duplicates") == 1
    assert result["rules"]["projected_full_row_duplicates"]["severity"] == "info"
    assert (
        "not confirmed source duplicates"
        in result["rules"]["projected_full_row_duplicates"]["note"]
    )
    assert result["issue_counts_by_severity"]["error"] == 0


def test_input_dataframe_remains_unchanged():
    df = valid_frame()
    before = copy.deepcopy(df)
    validate_medicare_data(df)
    pd.testing.assert_frame_equal(df, before)
