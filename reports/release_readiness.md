# Release readiness review

Prepared December 31, 2026 for the private definitive repository, branch `portfolio-readiness-review`, based on commit `11a3607`.

The requested comparative audit was not present as a standalone local artifact. This review used both repositories' existing findings, notebooks, downloader definitions, verified aggregate exports, and the requirements supplied in the publication request as the baseline.

## Reproduced findings

Historical analysis SHA-256 is `01b91e89c0cc1a3ae2f6abb91189a9e38b0e106c2f9453077ee49279a53ef8b9`, identical in both repositories. The source CSV remains excluded from version control.

| Result | Verified value |
|---|---:|
| Provider-service records | 5,000 |
| Distinct rendering NPIs | 567 |
| Validator error observations | 0 |
| Validator review observations | 0 |
| Projected duplicate observations | 3 |
| Global payment high / low flags | 279 / 0 |
| Global payment eligible denominator | 5,000 |
| Provider-type services flags | 580 |
| Provider-type submitted charge flags | 349 |
| Provider-type allowed amount flags | 283 |
| Provider-type payment flags | 301 |
| Events / distinct rows | 1,513 / 1,018 |

For each of the four provider-type measures, eligible and screened denominators are both 5,000. There are 4,477 observations in 32 groups meeting the 30-observation threshold, plus 523 observations using the global fallback. Zero-IQR exclusions and missing-group exclusions are both zero in the snapshot. Missing groups are excluded before fallback estimation in general. See the findings report for interpretation and statistical definitions.

All four preserved Tableau CSVs match recomputed values, including quartiles, fences, medians, and distribution totals. Their copied bytes are preserved. These exports use the original global benchmark. The original figures and reusable validator are retained. Formatting changes to the validator and its existing tests support the configured Ruff checks.

## Verification

- Clean environment creation and editable installation of `.[dev]` succeeded using CPython 3.14.3 on Windows. Exact resolved dependencies are in `requirements-tested.txt`. Windows-only dependencies in that record require platform adjustment elsewhere. CI resolves the declared project dependencies on Linux.
- `python -m pytest -q` passed all 39 synthetic tests in the fresh clone. Coverage includes sparse fallback, missing and nonfinite values, strict boundaries, zero-IQR groups, overlapping events, malformed stats and blocks, transport failure, manifest generation, publication failure, exclusive atomic output handling, and snapshot identity regression cases.
- `ruff check .` and `ruff format --check .` both passed.
- `python scripts/verify_snapshot.py` passed historical screening, validator, checksum, and four-export comparisons in the clean environment.
- The initial notebook verification used a local copy with figure destinations redirected. The reproduction workflow now registers an explicit environment kernel before batch execution to avoid selecting an unrelated existing kernel.
- GitHub API confirmed repository privacy. CMS catalog metadata confirmed reporting year 2024 and the fixed endpoint `335e5f35-eca6-482d-87b3-f99883e213e3`. No fresh CMS extract was acquired for historical verification.

## Changed components

Changes cover README and findings documentation, notebook screening reuse, both acquisition endpoints, atomic file writing, reusable statistical functions, synthetic acquisition and screening tests, installable packaging, Ruff configuration, synthetic-data GitHub Actions, dependency environment recording, snapshot verification script, and the four Tableau aggregate exports with their preparation script and documentation. The older repository's local README and Tableau work are preserved in place.

## Remaining limitations

Historical retrieval time cannot be reconstructed. The manifest applies to new analysis-sample retrievals only. The pilot downloader receives the corrected endpoint and atomic writing but retains its lightweight pilot workflow without an analysis retrieval manifest.

Atomic publication requires same-filesystem hard-link support. CSV and manifest publication are individually atomic. A process crash between them may leave an orphan manifest, which intentionally blocks a retry pending reconciliation. The preserved Tableau script validates all tables before export but writes its new output directory sequentially. Interrupted export directories require inspection and a separate new destination for retry.

NPI ties remain unresolved at source page boundaries. A new deterministic sampling design would require separately authorized design changes and source-grain keys. The historical sample is systematic and nonrandom and cannot support statewide prevalence or complete provider totals. HCPCS-specific screening remains outside this phase.

The minimum 11-record rule on distribution and screening exports is a project precaution. It provides no formal disclosure guarantee, especially under differencing or linkage. Rare provider-type counts and existing provider-type figures should receive owner review before wider distribution. No workbook or dashboard has been supplied.

No software license has been added. CMS attribution and third-party content reuse caveats remain. Outlier flags provide descriptive screening and cannot establish fraud, improper billing, regulatory noncompliance, or care quality. The pull request requires owner review and remains unmerged. Hosted CI results are recorded in the pull request checks.

## Reproducibility corrections

The README now gives one package installation workflow using `python -m pip install -e ".[dev]"` inside a Python 3.14 environment. The findings report refers to that workflow. The historical notebook requires an authorized file at `data/raw/cms_md_2024_analysis_5000.csv`. New acquisitions use the `_retrieved.csv` filename with a corresponding manifest. Historical retrieval time remains unknown and NPI tie ordering remains unresolved. Statements about absent manifests now explicitly describe the original historical retrieval.

`src/medicare_quality/snapshot.py` contains the fixed, previously established SHA-256 constant. Both historical verification entry points use it. The snapshot script validates file bytes before parsing, then parses the same bytes to avoid a file-change race. A missing, unreadable, or mismatched file produces a clear error and a nonzero exit status. Automated tests use synthetic files and override the trusted checksum only within test scope. Regression cases cover a matching checksum, altered values, reordered rows with identical values, changed line endings, missing files, unreadable files, and rejection before CSV parsing or statistical processing.

The historical checksum, statistical definitions, thresholds, 279 global flags, 301 provider-type payment flags, 1,513 events across 1,018 distinct rows, and four Tableau aggregate exports remain unchanged.

### Final verification of the corrections

A fresh local clone of the correction commit was created without raw data, and a new Python 3.14.3 virtual environment was created with `python -m venv .venv`. Editable installation of the clone with the `dev` extra succeeded, and `python -m pip check` found no broken requirements. The environment resolved pandas 3.1.2 and NumPy 2.6.0. The earlier Windows dependency record remains labeled as the previous tested environment in the README.

An authorized local copy of the historical CSV was placed at the documented historical filename in the verification clone. `python scripts/verify_snapshot.py` passed the fixed SHA-256 check, reproduced all historical screening and validator results, and reconciled all four Tableau exports. `python -m pytest -q` passed 39 tests, and Ruff linting and formatting checks passed. A first custom pytest invocation used a nonexistent nested temporary parent, so the documented standard pytest command was run successfully afterward.

The documented `ipykernel install --sys-prefix` command registered the `medicare-quality` kernel inside the new environment. The documented nbconvert command executed the original notebook in the clone using that kernel, completed all eight code cells with no cell errors, and wrote only the clone's figures and ignored executed notebook. Windows emitted selector-thread, profile-permission, local kernel transport, and history-database permission warnings. These did not prevent notebook completion. The primary repository's historical CSV and committed notebook and figures were preserved.

New CMS network acquisition was not repeated during this correction. Its package entry point and safeguards are covered by synthetic downloader tests, and the acquisition filename and manifest behavior are documented independently from historical reproduction. Hosted CI results for the updated branch are available in PR #1 checks.
