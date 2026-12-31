# Tableau aggregate exports

The four CSVs in `exports/` were copied byte-for-byte from the older repository's verified local Tableau preparation work. They describe the global 279-flag benchmark. No Tableau workbook or dashboard is supplied.

Run `python tableau/prepare_tableau_data.py` with the verified historical CSV available locally. The script checks its checksum and baseline metrics and refuses to overwrite an existing export directory. To reproduce into a separate directory, import the module, set `EXPORT_DIR` to a new path, and call `main()`. The release verification compares recomputed DataFrames against all four preserved CSVs.

`overview.csv` contains sample-level summaries, `payment_distribution.csv` and `service_distribution.csv` contain fixed left-inclusive bands, and `iqr_screening.csv` contains global screening counts. Percentages use a 0 to 100 scale. Each record belongs to exactly one distribution band. These results describe a systematic nonrandom Maryland sample.

Published distribution and screening cells contain at least 11 sample records. The script fails for smaller cells and requires deliberate band merging. This is a project disclosure precaution, not a beneficiary privacy guarantee or formal disclosure standard. Record counts differ from distinct beneficiaries. Marginal counts and overview totals can support differencing, and rare provider types in other figures merit review before broader publication. No provider identifiers or row-level exports are included. CMS attribution and third-party reuse caveats in the root documentation apply.
