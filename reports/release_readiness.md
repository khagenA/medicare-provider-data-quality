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
- `python -m pytest -q -p no:cacheprovider --basetemp=data/processed/pytest-release` passed all 32 synthetic tests. Coverage includes sparse fallback, missing and nonfinite values, strict boundaries, zero-IQR groups, overlapping events, malformed stats and blocks, transport failure, manifest generation, publication failure, and exclusive atomic output handling.
- `ruff check .` and `ruff format --check .` are required before submission.
- `python scripts/verify_snapshot.py` passed historical screening, validator, checksum, and four-export comparisons in the clean environment.
- Notebook execution completed through nbconvert using a local verification copy with only figure destinations redirected into ignored `data/processed/verification_figures`. The executed notebook remains local. Windows emitted selector-thread, profile-permission, and local kernel transport warnings. All code cells completed.
- GitHub API confirmed repository privacy. CMS catalog metadata confirmed reporting year 2024 and the fixed endpoint `335e5f35-eca6-482d-87b3-f99883e213e3`. No fresh CMS extract was acquired for historical verification.

## Changed components

Changes cover README and findings documentation, notebook screening reuse, both acquisition endpoints, atomic file writing, reusable statistical functions, synthetic acquisition and screening tests, installable packaging, Ruff configuration, synthetic-data GitHub Actions, dependency environment recording, snapshot verification script, and the four Tableau aggregate exports with their preparation script and documentation. The older repository's local README and Tableau work are preserved in place.

## Remaining limitations

Historical retrieval time cannot be reconstructed. The manifest applies to new analysis-sample retrievals only. The pilot downloader receives the corrected endpoint and atomic writing but retains its lightweight pilot workflow without an analysis retrieval manifest.

Atomic publication requires same-filesystem hard-link support. CSV and manifest publication are individually atomic. A process crash between them may leave an orphan manifest, which intentionally blocks a retry pending reconciliation. The preserved Tableau script validates all tables before export but writes its new output directory sequentially. Interrupted export directories require inspection and a separate new destination for retry.

NPI ties remain unresolved at source page boundaries. A new deterministic sampling design would require separately authorized design changes and source-grain keys. The historical sample is systematic and nonrandom and cannot support statewide prevalence or complete provider totals. HCPCS-specific screening remains outside this phase.

The minimum 11-record rule on distribution and screening exports is a project precaution. It provides no formal disclosure guarantee, especially under differencing or linkage. Rare provider-type counts and existing provider-type figures should receive owner review before wider distribution. No workbook or dashboard has been supplied.

No software license has been added. CMS attribution and third-party content reuse caveats remain. Outlier flags provide descriptive screening and cannot establish fraud, improper billing, regulatory noncompliance, or care quality. The pull request requires owner review and remains unmerged. Hosted CI results are recorded in the pull request checks.
