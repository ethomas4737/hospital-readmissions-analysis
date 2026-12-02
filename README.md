# Hospital Readmissions: Who Gets Penalized, and Why

**Tools:** Python (pandas, statsmodels, matplotlib/seaborn) · SQL (T-SQL / DuckDB) · Jupyter · public CMS data via API

An analysis of the **CMS Hospital Readmissions Reduction Program (HRRP)** — which hospitals
are penalized for excess 30-day readmissions, how the penalty is structured, what hospital
characteristics predict worse performance, and what it would take for a given hospital to
climb back above the payment-neutral line.

> **Analyst framing:** this repo is written the way a hospital quality or decision-support
> department would scope the work — an executive summary, a reproducible pipeline, SQL that
> mirrors what you'd run against an Epic Clarity / Caboodle warehouse, and a simulation the
> service-line leaders would actually ask for.

**Skills demonstrated**

- **Data engineering:** automated download from the CMS Provider Data Catalog API, cleaning raw files into a tidy hospital-by-measure table
- **SQL:** warehouse-style T-SQL with CTEs, window functions and observed-to-expected (O/E) logic
- **Statistics:** grouped comparisons and a linear model of readmission performance on hospital characteristics
- **Business framing:** a "what would it take" simulation that turns ratios into readmissions avoided and dollars
- **BI modelling:** a star schema and DAX measure layer for a Power BI report built on the same data
- **Communication:** executive summary, clear charts, stated assumptions and caveats

---

## Executive summary

*Findings from the FY 2026 program files (`src/download_data.py` pulls the current version;
re-run the notebook to refresh these numbers).*

- Across **11,720** scored hospital-measures, **48%** came in worse than expected
  (ERR > 1.0). Because ERR is centered near 1.0 by design, the story is *which* hospitals
  and *by how much*, not the headline share — **83%** of hospitals are worse than expected
  on at least one of the six conditions.
- Spread across conditions is narrow: **CABG** (49.9%) and **acute MI** (49.7%) have the
  largest share of hospitals over the line; pneumonia (46.8%) the smallest.
- **CMS star rating is the characteristic that holds up.** 1–2 star hospitals have a median
  ERR of **1.022** and are worse-than-expected **63%** of the time; 4–5 star hospitals sit
  at **0.981** / **37%**. The for-profit vs non-profit gap (median 1.007 vs 0.994) largely
  collapses once star rating is in the model.
- A linear model on ownership + rating + condition + hospital type explains only
  **R² ≈ 0.06** of ERR variation — CMS's risk adjustment already removes most of the
  systematic signal, so the residual is overwhelmingly hospital-specific.
- **Escape-the-penalty simulation:** for the **2,028** penalized hospitals with usable
  counts, the median hospital would need to avoid **~4** readmissions to reach O/E parity on
  its flagged measures — a modeled **~$61K** in attached Medicare payments (at an assumed
  $15,200/readmission). The largest single-hospital exposure exceeds **$3M**.

### Key charts

**Share of hospitals worse than expected, by condition**

![Share of hospitals worse than expected by condition](reports/figures/01_pct_worse_by_condition.png)

**Excess Readmission Ratio by hospital ownership**

![ERR by ownership](reports/figures/02_err_by_ownership.png)

**Readmissions a penalized hospital would need to avoid, by condition**

![Readmissions to avoid by condition](reports/figures/05_readmissions_to_avoid_by_condition.png)

### Power BI dashboard

The same data feeds a three-page Power BI report — a national overview, performance by
hospital characteristic, and a per-hospital "escape the penalty" view.

- [`src/export_powerbi.py`](src/export_powerbi.py) — reshapes the tidy table into a star
  schema (one fact table, two dimensions) under `data/powerbi/`
- [`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md) — the full build: data model, DAX
  measures, and the page-by-page visual spec

---

## The metric, in one paragraph

HRRP compares a hospital's **predicted** 30-day readmission rate (what actually happened,
risk-adjusted) to its **expected** rate (what would happen if an average hospital treated
the same patients). The ratio is the **Excess Readmission Ratio (ERR)**:

```
ERR = predicted readmission rate / expected readmission rate
```

- `ERR = 1.00` → performing exactly as expected for your patient mix
- `ERR > 1.00` → more readmissions than expected → contributes to a payment penalty
- `ERR < 1.00` → fewer readmissions than expected

CMS blends the ERRs across six conditions (AMI, HF, pneumonia, COPD, CABG, elective
hip/knee) into a single **payment adjustment factor**, capped at a 3% reduction of base
operating DRG payments for the fiscal year. The blended factor and the realized dollar
penalty are published in a **separate supplemental file** on cms.gov; this project works
from the public measure-level ERRs and treats `ERR > 1.0` as the penalty signal, then
approximates dollars in the simulation step.

---

## Data sources

All public, all from the CMS Provider Data Catalog. `src/download_data.py` resolves the
current file version through the metastore API (the raw CSV URLs carry a version hash that
changes each refresh) and saves to `data/raw/`.

| File | Dataset ID | What it gives us |
|---|---|---|
| Hospital Readmissions Reduction Program | `9n3s-kdb3` | Measure-level ERR, predicted/expected rates, discharge & readmission counts |
| Hospital General Information | `xubh-q36u` | Ownership, hospital type, CMS overall star rating, geography |
| Unplanned Hospital Visits – Hospital | `632h-zaca` | Readmission rates + excess days in acute care (context / cross-check) |

**Optional enrichment (not automated):** hospital bed count, teaching status, and
Disproportionate Share (safety-net) percentage are *not* in Care Compare. Pull them from the
CMS **Provider of Services** file or **HCRIS** cost reports if you want to extend the
characteristic analysis. Noted as a stretch goal in the notebook.

---

## Repo layout

```
hospital-readmissions-analysis/
├── README.md
├── requirements.txt
├── Makefile                      # `make all` runs download -> clean -> analysis
├── data/
│   ├── raw/                      # downloaded CMS CSVs (gitignored)
│   ├── processed/                # tidy analysis tables (gitignored)
│   └── powerbi/                  # star-schema CSVs for Power BI (gitignored)
├── src/
│   ├── download_data.py          # pull the 3 CMS files
│   ├── clean.py                  # raw -> tidy: one row per hospital-measure
│   ├── analysis.py               # ERR summaries, characteristic breakdowns, penalty sim
│   └── export_powerbi.py         # tidy table -> star schema for Power BI
├── sql/
│   ├── 01_schema.sql             # table DDL (T-SQL flavored)
│   ├── 02_penalty_summary.sql    # % of hospitals penalized, by measure & state
│   ├── 03_oe_by_characteristics.sql   # ERR by ownership / type / star rating
│   └── 04_escape_the_penalty.sql # readmissions-to-avoid simulation
├── notebooks/
│   └── 01_readmissions_analysis.ipynb   # the narrative analysis + figures
├── powerbi/
│   └── BUILD_GUIDE.md            # step-by-step Power BI build (model, DAX, visuals)
└── reports/
    └── figures/                  # exported charts for the README / dashboard
```

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python src/download_data.py        # -> data/raw/*.csv
python src/clean.py                # -> data/processed/hospital_measure.parquet
python src/analysis.py             # -> console summary + reports/figures/*.png
python src/export_powerbi.py       # -> data/powerbi/*.csv (for the dashboard)

jupyter lab notebooks/01_readmissions_analysis.ipynb
```

Or run all three steps with `make all`.

## SQL

The `sql/` scripts are the same analysis expressed in T-SQL against the schema in
`01_schema.sql`. They're written to read like warehouse queries (CTEs, window functions,
`O/E` ratio logic) so a reviewer can see the SQL fluency without running anything. Load the
processed CSVs into any SQL Server / SQLite / DuckDB instance to execute them.

## Key terms used here

**ERR** Excess Readmission Ratio · **O/E** observed-to-expected ratio · **LOS / GMLOS**
length of stay / geometric mean LOS · **DRG** diagnosis-related group · **CMI** case mix
index · **DSH** disproportionate share · **HRRP** Hospital Readmissions Reduction Program ·
**HWR** hospital-wide readmission

## Caveats

- Measure-level ERR ≠ the realized penalty. The blended payment adjustment factor lives in
  the CMS supplemental file; dollar figures here are modeled, with assumptions stated.
- HRRP ERRs are already risk-adjusted by CMS. Characteristic breakdowns describe *residual*
  variation, not unadjusted differences.
- Hospitals below the minimum case volume for a measure are excluded by CMS (shown as a
  footnote / null ERR); they're dropped, not imputed.
- One program year. Trend analysis needs the archived prior-year files.

## License

Code in this repo is MIT (see `LICENSE`). The underlying data is from the CMS Provider Data
Catalog and is in the U.S. public domain; it is downloaded at runtime, not redistributed here.
