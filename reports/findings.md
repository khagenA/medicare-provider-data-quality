# Medicare Provider Data Quality & Anomaly Analysis

## Executive summary

I analyzed a limited Maryland sample from the 2024 CMS Medicare Physician & Other Practitioners by Provider and Service data. It contains 5,000 rows and 567 distinct provider identifiers. I found no validator errors or review flags and three informational projected duplicate rows. The exploratory IQR screen flagged 1,513 measure-level events across 1,018 distinct sampled rows (20.36%). These are provider-service sample-row flags, not provider-level findings. The percentage is a sample-based statistical flag proportion, not an error rate, fraud rate, or statewide prevalence estimate. Unusual values do not prove fraud, waste, abuse, or noncompliance.

## Source, reporting year, and sample

I used the official [CMS Medicare Physician & Other Practitioners by Provider and Service dataset](https://data.cms.gov/provider-summary-by-type-of-service/medicare-physician-other-practitioners/medicare-physician-other-practitioners-by-provider/api-docs), reporting year **2024**, and checked field definitions against the [CMS data dictionary](https://data.cms.gov/resources/medicare-physician-other-practitioners-by-provider-and-service-data-dictionary).

I focused on Maryland to keep the project scoped. The selection script requests five blocks of 1,000 Maryland-filtered rows, sorted by provider identifier at offsets 0, 45,000, 90,000, 135,000, and 180,000. This systematic, nonrandom selection keeps acquisition manageable; it is not a representative sample. The local CSV timestamp is **November 18, 2026**. The downloader prints its retrieval date but does not store a manifest, so the file timestamp is only a local proxy, not a verified CMS retrieval timestamp. The downloader also checks that the filtered row count matches its previously verified value. If that count changes, the offsets and sampling method need deliberate reassessment; the expected count should not simply be replaced.

I excluded procedure-code fields because this project focuses on aggregate screening and does not need to redistribute them. The extract may contain only a subset of records for any provider, so provider-level totals are sample-observed only. CMS beneficiary counts are distinct-beneficiary counts at the relevant reporting grain; I do not sum them across rows to estimate unique beneficiaries.

## Data quality assessment

I ran the read-only validator for required fields, identifier formatting, Maryland state values, numeric dtypes and parsing, missing and nonfinite numeric values, negative and zero counts, noninteger beneficiary counts, negative monetary averages, payment-above-allowed plausibility, and projected full-row duplicates. I review noninteger beneficiary and beneficiary-per-day counts because those fields are counts. I allow fractional service units because CMS notes that the service-counting metric can vary by service type. Rule counts can overlap.

| Severity | Aggregate observations |
|---|---:|
| Error | 0 |
| Review | 0 |
| Informational projected duplicates | 3 |

All required columns were present. The validator reported no numeric dtype, parse, missing numeric value, nonfinite value, negative or zero count, noninteger beneficiary or beneficiary-per-day count, negative average, or payment-above-allowed flag. The three projected duplicates are informational only: the compared projection omits procedure-code fields, so I cannot confirm them as source duplicates.

## Descriptive statistics

All four measures had 5,000 numeric observations. Monetary amounts are USD per service. The statistics describe rows in this sample, not complete provider totals.

| Measure | Mean | Median | 25th pct. | 75th pct. | 90th pct. | 95th pct. | 99th pct. | Min | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Total services | 266.16 | 49.00 | 22.00 | 135.25 | 409.00 | 719.20 | 2,456.64 | 11.00 | 64,044.00 |
| Average submitted charge (USD/service) | 388.61 | 178.00 | 71.46 | 355.00 | 801.97 | 1,445.14 | 3,782.88 | 0.20 | 46,685.00 |
| Average Medicare allowed amount (USD/service) | 112.06 | 77.10 | 29.20 | 130.56 | 187.40 | 286.54 | 800.99 | 0.05 | 10,144.94 |
| Average Medicare payment (USD/service) | 87.82 | 57.45 | 22.33 | 97.43 | 150.47 | 232.29 | 638.26 | 0.04 | 8,082.96 |

CMS defines the allowed amount to include Medicare payment, beneficiary deductible and coinsurance, and third-party amounts; the Medicare payment measure is the amount Medicare paid after deductible and coinsurance. I treat payment above allowed as a plausibility review, not proof of invalid data. Payment adjustments, service-specific calculation details, and rounded averages matter when interpreting that comparison.

Average amounts are per service, so I do not sum these averages. The notebook's provider-type comparison computes a service-weighted sample approximation using `Tot_Srvcs`: the sum of each row's average Medicare payment multiplied by its service count, divided by the sum of those service counts. CMS notes that service-count metrics can vary by service type. With procedure-code fields excluded, this result is approximate and is not a directly comparable rate across all service types.

## Exploratory IQR findings

I screened finite, positive-valued observations for four measures: `Tot_Srvcs`, `Avg_Sbmtd_Chrg`, `Avg_Mdcr_Alowd_Amt`, and `Avg_Mdcr_Pymt_Amt`. For provider-type groups with at least 30 valid positive observations for a measure, I used that group's 25th and 75th percentiles and conventional 1.5×IQR fences. I chose 30 as a modest minimum for this exploratory grouping, not as a validated statistical threshold. Smaller groups use the overall positive-observation fence for that measure. Quantiles use pandas' default linear interpolation. A collapsed, zero-IQR fence produces no flags for that comparison group rather than treating every differing value as an outlier; no sufficiently large provider-type group had zero IQR for any of these measures in this sample.

Missing, infinite, zero, and negative observations are not included in this exploratory IQR screen. They remain subject to applicable data-quality checks. There were 32 provider-type groups meeting the 30-observation threshold for each measure. Groups below the threshold were evaluated with the stated overall fallback fence.

| Measure | IQR-flagged sample rows for measure |
|---|---:|
| Total services | 580 |
| Average submitted charge | 349 |
| Average Medicare allowed amount | 283 |
| Average Medicare payment | 301 |
| **Distinct sampled rows with one or more measure flags** | **1,018** |
| **Flag events across measures** | **1,513** |

Flag events overlap: one sampled row can be flagged on multiple measures. These are row-level provider-service observations in the extract, not provider-level anomalies. I do not identify individual rows or providers.

## Figures

- [Service-volume distribution](figures/service_volume_distribution.png)
- [Average Medicare payment distribution](figures/average_medicare_payment_distribution.png)
- [Service-weighted average payment by provider type](figures/service_weighted_payment_by_provider_type.png)

The first two histograms use logarithmic axes to make the skewed distributions easier to inspect. The payment histogram displays positive values only because its horizontal axis is logarithmic. The third figure includes the 12 most represented provider types among groups meeting the minimum sample-size threshold; bar values are sample-based, service-weighted average payment approximations in USD.

## Practical implications

I keep the two results separate: the validator checks schema and basic value plausibility, while IQR screening highlights distribution tails. The validator found no error or review observations in this sample; the IQR flags are prompts for contextual review, not data errors. Follow-up would require checking source definitions and extract completeness, then reviewing service context and authoritative records before drawing conclusions.

## Methodological and governance limitations

- The 5,000-row extract is a nonrandom systematic sample selected by offsets; it is not suitable for population estimates.
- The data are incomplete at provider level. Sample-observed amounts are not complete provider totals.
- Procedure-code fields are excluded, limiting service-specific comparison, duplicate confirmation, and interpretation of varying service units.
- Service counts can represent different units depending on service type. Service-weighted averages across mixed services are approximate.
- Distinct beneficiary counts overlap across service rows and are not summed to estimate unique people.
- IQR thresholds are descriptive statistical conventions, not clinical, billing, legal, or compliance thresholds.
- This project does not establish care quality, intent, fraud, waste, abuse, or noncompliance. Provider identifiers and row-level outlier results are not presented.
- The local file timestamp is not a persisted or independently verified download record.

## Conclusion and future improvements

I found that this sample passed the configured schema and value checks apart from three informational projected duplicates. The IQR screen identified long-tailed distributions and 1,018 distinct sample rows with at least one exploratory measure flag. These findings support aggregate screening and data-dictionary review, not provider-specific conclusions.

For a next version, I would save retrieval metadata separately from raw data, compare results with a broader CMS extract, and add synthetic tests for IQR edge cases such as missing values, small groups, and zero-IQR groups. Any service-specific analysis would need the relevant fields and should continue to report aggregate results only.

---

Prepared by **Khagendra Adhikari** · [GitHub profile](https://github.com/khagenA)
