"""
Reshape the tidy analysis table into a Power BI-ready star schema.

    python src/export_powerbi.py

Reads:
    data/processed/hospital_measure.parquet   (run src/clean.py first)

Writes to data/powerbi/:
    dim_hospital.csv      one row per hospital   (the "who")
    dim_condition.csv     one row per condition  (the "what")
    fact_readmissions.csv one row per hospital-measure (the numbers)
    hrrp_powerbi.xlsx     the same three tables as three sheets

The .xlsx exists for the browser build: Power BI's web "Get data" takes one
workbook and reads each sheet as a table, which is one upload instead of three.
Power BI Desktop is happy with either. Skipped with a note if openpyxl is missing.

Why a star schema rather than one flat file
-------------------------------------------
Power BI's engine is built for one central fact table surrounded by small
dimension tables joined on a key. Filters flow one-way from the dimensions into
the fact table, so a slicer on `dim_hospital[rating_band]` automatically filters
every measure. One wide flat table also works, but it repeats hospital
attributes on every row, makes relationships ambiguous, and is the single most
common reason a beginner's dashboard gets slow or returns odd totals.

Sort-order columns (`condition_sort`, `rating_band_sort`) exist because Power BI
sorts text alphabetically by default. In the build guide you set each label
column to "Sort by column" its matching sort column, so "1-2 stars" lands before
"4-5 stars" instead of after "3 stars".
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

IN = Path("data/processed/hospital_measure.parquet")
OUT = Path("data/powerbi")

# Same assumption as src/analysis.py — keep the two in step if you change it.
AVG_READMISSION_PAYMENT = 15_200

CONDITION_ORDER = [
    "Acute MI",
    "Heart Failure",
    "Pneumonia",
    "COPD",
    "CABG",
    "Elective Hip/Knee",
]

RATING_BAND_ORDER = ["1-2 stars", "3 stars", "4-5 stars"]


def load() -> pd.DataFrame:
    if not IN.exists():
        raise SystemExit("Run `python src/clean.py` first — no data/processed/hospital_measure.parquet.")
    return pd.read_parquet(IN)


def build_dim_hospital(df: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "facility_id",
        "facility_name",
        "state",
        "county",
        "hospital_type",
        "ownership",
        "ownership_group",
        "emergency_services",
        "overall_rating",
        "rating_band",
    ]
    dim = df[cols].drop_duplicates(subset="facility_id").copy()

    # Power BI maps blank text to (Blank); explicit labels read better in a slicer.
    dim["rating_band"] = dim["rating_band"].astype("object").fillna("Not rated")
    dim["ownership_group"] = dim["ownership_group"].fillna("Unknown")
    dim["hospital_type"] = dim["hospital_type"].fillna("Unknown")

    order = {band: i for i, band in enumerate(RATING_BAND_ORDER, start=1)}
    dim["rating_band_sort"] = dim["rating_band"].map(order).fillna(99).astype(int)

    return dim.sort_values("facility_id").reset_index(drop=True)


def build_dim_condition(df: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["condition", "measure_name"]]
        .dropna(subset=["condition"])
        .drop_duplicates()
        .copy()
    )
    order = {c: i for i, c in enumerate(CONDITION_ORDER, start=1)}
    dim["condition_sort"] = dim["condition"].map(order).fillna(99).astype(int)
    return dim.sort_values("condition_sort").reset_index(drop=True)


def build_fact(df: pd.DataFrame) -> pd.DataFrame:
    fact = df[
        [
            "facility_id",
            "condition",
            "measure_name",
            "n_discharges",
            "n_readmissions",
            "err",
            "predicted_rate",
            "expected_rate",
            "predicted_readmissions",
            "expected_readmissions",
            "excess_readmissions",
            "period_start",
            "period_end",
            "footnote",
        ]
    ].copy()

    # 1 / 0 / blank rather than True / False / NA: Power BI reads this as a whole
    # number it can SUM, which makes the "% worse than expected" measure trivial.
    fact["is_worse_than_expected"] = np.where(
        fact["err"].isna(), np.nan, (fact["err"] > 1.0).astype(float)
    )
    fact["is_scored"] = fact["err"].notna().astype(int)

    # Same definition as the escape-the-penalty simulation in src/analysis.py:
    # whole readmissions a hospital would need to avoid to reach O/E parity.
    fact["readmissions_to_avoid"] = (
        np.ceil(fact["excess_readmissions"]).clip(lower=0).where(fact["err"] > 1.0)
    )
    fact["modeled_dollars"] = fact["readmissions_to_avoid"] * AVG_READMISSION_PAYMENT

    return fact.reset_index(drop=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = load()

    dim_hospital = build_dim_hospital(df)
    dim_condition = build_dim_condition(df)
    fact = build_fact(df)

    dim_hospital.to_csv(OUT / "dim_hospital.csv", index=False)
    dim_condition.to_csv(OUT / "dim_condition.csv", index=False)
    fact.to_csv(OUT / "fact_readmissions.csv", index=False)

    try:
        with pd.ExcelWriter(OUT / "hrrp_powerbi.xlsx", engine="openpyxl") as xl:
            fact.to_excel(xl, sheet_name="fact_readmissions", index=False)
            dim_hospital.to_excel(xl, sheet_name="dim_hospital", index=False)
            dim_condition.to_excel(xl, sheet_name="dim_condition", index=False)
        wrote_xlsx = True
    except ImportError:
        wrote_xlsx = False

    print(f"dim_hospital.csv       {len(dim_hospital):>7,} rows")
    print(f"dim_condition.csv      {len(dim_condition):>7,} rows")
    print(f"fact_readmissions.csv  {len(fact):>7,} rows "
          f"({int(fact['is_scored'].sum()):,} scored)")
    print("hrrp_powerbi.xlsx      " + ("all three, as sheets" if wrote_xlsx
          else "SKIPPED - pip install openpyxl"))
    print(f"\nwrote {OUT}/ — next: follow powerbi/BUILD_GUIDE.md")


if __name__ == "__main__":
    main()
