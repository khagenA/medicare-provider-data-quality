# Medicare Provider Data Quality & Anomaly Analysis

An independent learning and portfolio project by **Khagendra Adhikari** ([GitHub](https://github.com/khagenA)). I use it to review data quality and aggregate utilization and payment patterns in a limited Maryland sample of CMS Medicare provider-service data.

## Objectives

I built the analysis to:

- Check the expected schema and basic numeric plausibility with a reusable pandas validator.
- Summarize service counts and per-service charge and payment measures.
- Screen distribution tails with aggregate IQR flags.
- Keep source rows and provider identifiers out of the notebook outputs and figures.

This project is not affiliated with CMS and is not an audit, compliance determination, fraud investigation, or assessment of care quality.

## Data source and reporting year

The analysis uses the 2024 [CMS Medicare Physician & Other Practitioners by Provider and Service dataset](https://data.cms.gov/provider-summary-by-type-of-service/medicare-physician-other-practitioners/medicare-physician-other-practitioners-by-provider-and-service/api-docs). Field definitions are available in the [CMS data dictionary](https://data.cms.gov/resources/medicare-physician-other-practitioners-by-provider-and-service-data-dictionary).

I focused on Maryland to keep this portfolio analysis scoped. The local 5,000-row sample uses five 1,000-row blocks at offsets 0, 45,000, 90,000, 135,000, and 180,000 after Maryland filtering and provider-identifier sorting. I chose these blocks to keep acquisition manageable and repeatable, not to make a representative sample. The sample is systematic and nonrandom. The downloader reports its retrieval date at runtime but does not save a manifest; the available file timestamp, November 18, 2026, is only a local proxy.

Raw CMS extracts are excluded from Git. Run the acquisition script to retrieve a fresh local analysis sample when needed; it refuses to overwrite an existing output and requests only the project's allowlisted fields. It also checks that the Maryland filtered row count matches the previously verified count. If CMS changes that count, reassess the offsets and sampling method deliberately; do not simply change the expected value to make retrieval proceed.

## Ethical and legal use

I use publicly available CMS data and cite CMS as the source. CMS says government works are generally public domain and attribution is appreciated, while some datasets may have additional terms; its data should not be presented as government endorsement. Check the [CMS data-use FAQ](https://data.cms.gov/sites/default/files/2026-09/7959b87b-b862-40c2-9d8c-a1b12ec6c0a0/API%20FAQ%201_7.pdf) and any dataset-specific terms before reuse. I excluded HCPCS/CPT codes and descriptions from the analysis extract and public artifacts. CPT is copyrighted by the AMA; reproducing or redistributing AMA CPT materials may require a separate license under the [AMA CPT licensing guidance](https://www.ama-assn.org/practice-management/cpt/cpt-licensing-frequently-asked-questions-faqs). This repository does not publish identifiers, row-level outlier results, or provider rankings. Unusual aggregate values are screening signals and do not establish misconduct.

## Project structure

```text
data/raw/                     Local CMS extracts (git-ignored)
notebooks/01_analysis.ipynb   Executable aggregate analysis
reports/findings.md           Methods and aggregate findings
reports/figures/              Aggregate PNG visualizations
src/medicare_quality/         Validator and sample acquisition scripts
tests/test_validation.py      Synthetic validator tests
requirements.txt              Python dependencies
```

## Environment and installation

The verified environment used **Python 3.13.12**, pandas 3.1.1, NumPy 2.5.5, Matplotlib 3.11.2, JupyterLab 4.6.6, ipykernel 7.4.0, and pytest 9.2.0. Python 3.11 or newer is recommended. `requirements.txt` stays unpinned; these versions record the environment used for this analysis, not a lockfile.

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### macOS or Linux

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If Python 3.13 is not available, use an installed Python 3.11+ interpreter by substituting its executable in the virtual-environment command.

## Acquire data and run the notebook

From the repository root, with the environment activated (also launch Jupyter from this directory so the notebook can locate the project and its data):

```bash
python src/medicare_quality/download_analysis_sample.py
jupyter lab notebooks/01_analysis.ipynb
```

In JupyterLab, choose **Run > Run All Cells**. The notebook reads `data/raw/cms_md_2024_analysis_5000.csv`, produces aggregate summaries and IQR counts, and writes three PNG figures under `reports/figures/`. Keep raw downloads local; `data/raw/` is ignored by Git.

## Methodology

I use the validator for schema and value checks, and keep its flags separate from distribution screening. CMS defines beneficiary counts and beneficiary-per-day service counts as counts, so noninteger values receive review flags. I allow fractional `Tot_Srvcs` because CMS says the service-counting metric varies by service type. Payment above the allowed amount is a plausibility prompt, not proof of invalid data. Projected duplicate rows are informational because procedure-code fields needed to confirm the service grain are excluded.

I use the IQR screen to identify unusual values for contextual review, not to label data errors. It uses finite positive observations for service volume and three per-service amount measures. It applies 1.5×IQR fences within provider-type groups with at least 30 observations; smaller groups use the overall positive-value fence for that measure. Zero-IQR comparison groups receive no IQR flags because the collapsed fence would otherwise flag every differing value. Flags count sampled provider-service rows, and one row may be flagged on multiple measures. They are not provider-level anomalies.

Average monetary amounts are per service and must not be summed. Provider-type weighted payment comparisons use `Tot_Srvcs` as weights and are sample-based approximations because service-count definitions can vary by service type.

## Verified findings

In this 5,000-row sample, the validator reported **0 errors, 0 review flags, and 3 informational projected duplicate rows**. The IQR screen flagged **580** service-volume rows, **349** submitted-charge rows, **283** allowed-amount rows, and **301** payment rows. Those **1,513 measure-level flags** overlap across **1,018 distinct sample rows (20.36%)**. That proportion is a sample-based statistical flag proportion only, not an error rate or population estimate. The full statistics and methods are in [reports/findings.md](reports/findings.md).

## Visualizations

All figures are aggregate and contain no provider identifiers or row-level results.

- [Service-volume distribution](reports/figures/service_volume_distribution.png)
- [Average Medicare payment distribution](reports/figures/average_medicare_payment_distribution.png)
- [Service-weighted average payment by provider type](reports/figures/service_weighted_payment_by_provider_type.png)

## Limitations

This is an incomplete, nonrandom sample. The extract does not support complete provider totals or population estimates. Procedure-code fields are excluded, so service-specific comparisons and confirmation of projected duplicates are limited. Service-count units can differ across services. Distinct beneficiary counts overlap across provider-service rows and must not be summed to estimate unique beneficiaries. IQR flags are descriptive prompts only; unusual values do not prove fraud, waste, abuse, noncompliance, or poor care.

## Tests

With the project environment activated, run:

```bash
python -m pytest -q
```

The tests use synthetic data and cover validation behavior without displaying source records.


## Publication and reproduction review

The verified snapshot has SHA-256 `01b91e89c0cc1a3ae2f6abb91189a9e38b0e106c2f9453077ee49279a53ef8b9`.
It contains 5,000 provider-service records and 567 distinct rendering NPIs. An NPI identifies a rendering provider and does not establish a count of individual people. Provider-service records summarize services and are not individual claims.

The original global payment benchmark used all 5,000 finite observations, linear quartiles, and strict 1.5-times-IQR fences. It flagged 279 high payments (5.58%) and zero low payments. Q1 was $22.33, Q3 $97.43, IQR $75.10, and rounded fences were -$90.31 and $210.07.

Provider-type screening uses positive finite values with nonmissing provider types. Missing types are excluded before estimating even the fallback fence. Groups with at least 30 eligible observations use their own fences. Smaller groups use the overall fence from that measure's eligible observations. Zero-IQR comparison groups are excluded without a second fallback. Strict inequalities leave values exactly on a fence unflagged. The global benchmark includes finite zero and negative values and applies no zero-IQR exclusion. These preserved definitions explain differences between methods, together with provider-type composition and sparse-group fallback.

Provider-type payment screening flags 301 rows. Four-measure screening produces 580 service, 349 charge, 283 allowed-amount, and 301 payment flags, totaling 1,513 events across 1,018 distinct rows. Events overlap. Eligible and actually screened denominators are reported by the notebook and release report.

### Reproduction

Use Python 3.14 and install with `python -m pip install -e ".[dev]"`. Run `python -m pytest -q`, `ruff check .`, and `ruff format --check .`. Exact tested versions are recorded in `requirements-tested.txt`.

The historical CSV stays local under `data/raw/cms_md_2024_analysis_5000.csv`. A fresh clone requires an authorized copy with the recorded checksum to reproduce historical findings. Run `python -m medicare_quality.download_analysis_sample` for a separate new retrieval. It writes `cms_md_2024_analysis_5000_retrieved.csv` and a manifest. Future records may differ and must be analyzed as a new snapshot. Execute `jupyter nbconvert --to notebook --execute notebooks/01_analysis.ipynb --output executed.ipynb --output-dir data/processed` from the repository root. Executed artifacts stay local.

The downloader retains the five original offsets and NPI ordering. NPI ties can span page boundaries. Deterministic ordering would require a documented unique source-grain key including excluded HCPCS fields or a frozen full-source ordering. Sorting the downloaded projection cannot recover omitted rows or resolve equal projected records. No tie-breaker has been introduced. The year-specific endpoint was verified against the CMS catalog on December 31, 2026. Historical retrieval time remains unknown. A local file timestamp cannot establish retrieval time.

Atomic writes use a same-directory temporary file, fsync, and an exclusive hard link. The filesystem must support hard links. Data and manifest are individually atomic, while a crash between publications can leave an orphan manifest requiring deliberate reconciliation. Existing targets are protected. The manifest records UTC completion time, requests, filtered source count, offsets, schema, and output checksum.

The four preserved Tableau CSVs and their reproducible script are documented in `tableau/README.md`. A Tableau workbook or dashboard has not been supplied. Release verification and remaining limitations are recorded in `reports/release_readiness.md`.

CMS supplies the underlying data. This independent project has no CMS endorsement. Third-party CPT content may require AMA permission for reuse. No software license has been added, and reuse of this repository requires owner consideration.
