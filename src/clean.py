"""
raw CMS CSVs  ->  one tidy analysis table: one row per (hospital, HRRP measure).

    python src/clean.py

Outputs:
    data/processed/hospital_measure.parquet   (primary, for pandas / DuckDB)
    data/processed/hospital_measure.csv       (for loading into SQL Server / SQLite)

Design notes
------------
* CMS suppresses discharge / readmission counts below a privacy threshold
  ("Too Few to Report", "N/A"). Those become NaN — kept, not imputed. ERR and the
  predicted/expected rates are still published for many of those rows.
* ERR is already risk-adjusted by CMS. Downstream breakdowns describe residual
  variation across hospital characteristics, not raw differences.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")

MEASURE_TO_CONDITION = {
    "READM-30-AMI-HRRP": "Acute MI",
    "READM-30-HF-HRRP": "Heart Failure",
    "READM-30-PN-HRRP": "Pneumonia",
    "READM-30-COPD-HRRP": "COPD",
    "READM-30-CABG-HRRP": "CABG",
    "READM-30-HIP-KNEE-HRRP": "Elective Hip/Knee",
}

# collapse CMS's 12 ownership strings into the buckets analysts actually report on
OWNERSHIP_GROUP = {
    "Voluntary non-profit - Private": "Non-profit",
    "Voluntary non-profit - Other": "Non-profit",
    "Voluntary non-profit - Church": "Non-profit",
    "Proprietary": "For-profit",
    "Physician": "For-profit",
    "Government - Hospital District or Authority": "Government (state/local)",
    "Government - Local": "Government (state/local)",
    "Government - State": "Government (state/local)",
    "Government - Federal": "Federal / other",
    "Veterans Health Administration": "Federal / other",
    "Department of Defense": "Federal / other",
    "Tribal": "Federal / other",
}

_MISSING = {"", "N/A", "Not Available", "Too Few to Report", "Not Applicable", "*"}


def _num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype(str).str.replace(",", "", regex=False).where(lambda s: ~s.isin(_MISSING)),
        errors="coerce",
    )


def load_hrrp() -> pd.DataFrame:
    df = pd.read_csv(RAW / "hrrp.csv", dtype=str)
    df.columns = [c.strip() for c in df.columns]

    out = pd.DataFrame(
        {
            "facility_id": df["Facility ID"].str.strip(),
            "facility_name": df["Facility Name"].str.strip(),
            "state": df["State"].str.strip(),
            "measure_name": df["Measure Name"].str.strip(),
            "condition": df["Measure Name"].str.strip().map(MEASURE_TO_CONDITION),
            "n_discharges": _num(df["Number of Discharges"]),
            "n_readmissions": _num(df["Number of Readmissions"]),
            "err": _num(df["Excess Readmission Ratio"]),
            "predicted_rate": _num(df["Predicted Readmission Rate"]),
            "expected_rate": _num(df["Expected Readmission Rate"]),
            "footnote": df["Footnote"].str.strip(),
            "period_start": pd.to_datetime(df["Start Date"], errors="coerce"),
            "period_end": pd.to_datetime(df["End Date"], errors="coerce"),
        }
    )

    out["worse_than_expected"] = pd.array(out["err"] > 1.0, dtype="boolean")
    out.loc[out["err"].isna(), "worse_than_expected"] = pd.NA

    # readmissions that would not have happened at an average hospital (O − E),
    # on the predicted vs expected scale, using published counts where available
    out["predicted_readmissions"] = out["predicted_rate"] / 100 * out["n_discharges"]
    out["expected_readmissions"] = out["expected_rate"] / 100 * out["n_discharges"]
    out["excess_readmissions"] = out["predicted_readmissions"] - out["expected_readmissions"]
    return out


def load_hospital_info() -> pd.DataFrame:
    df = pd.read_csv(RAW / "hospital_general_info.csv", dtype=str)
    df.columns = [c.strip() for c in df.columns]

    rating = pd.to_numeric(
        df["Hospital overall rating"].where(~df["Hospital overall rating"].isin(_MISSING)),
        errors="coerce",
    )
    return pd.DataFrame(
        {
            "facility_id": df["Facility ID"].str.strip(),
            "county": df["County/Parish"].str.strip(),
            "hospital_type": df["Hospital Type"].str.strip(),
            "ownership": df["Hospital Ownership"].str.strip(),
            "ownership_group": df["Hospital Ownership"].str.strip().map(OWNERSHIP_GROUP),
            "emergency_services": df["Emergency Services"].str.strip().eq("Yes"),
            "overall_rating": rating,
            "readm_measures_worse": pd.to_numeric(
                df["Count of READM Measures Worse"], errors="coerce"
            ),
        }
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    hrrp = load_hrrp()
    info = load_hospital_info()
    df = hrrp.merge(info, on="facility_id", how="left")

    df["rating_band"] = pd.cut(
        df["overall_rating"],
        bins=[0, 2, 3, 5],
        labels=["1-2 stars", "3 stars", "4-5 stars"],
    )

    n_hosp = df["facility_id"].nunique()
    n_err = df["err"].notna().sum()
    print(f"{len(df):,} hospital-measure rows | {n_hosp:,} hospitals | {n_err:,} with an ERR")
    print(f"unmatched to hospital info: {df['hospital_type'].isna().sum():,} rows")

    df.to_parquet(OUT / "hospital_measure.parquet", index=False)
    df.to_csv(OUT / "hospital_measure.csv", index=False)
    print(f"wrote {OUT/'hospital_measure.parquet'} and .csv")
    print("Next: python src/analysis.py")


if __name__ == "__main__":
    main()
