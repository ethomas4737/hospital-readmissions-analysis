"""
Analysis + figures for the HRRP readmissions project.

    python src/analysis.py

Produces console tables and PNGs in reports/figures/:
    1. Share of hospitals worse-than-expected, overall and by condition
    2. ERR distribution by ownership group, hospital type, star-rating band
    3. State-level worse-than-expected share
    4. OLS: how much residual ERR variation tracks hospital characteristics
    5. "Escape the penalty" simulation — readmissions to avoid + modeled dollars

Everything keys off data/processed/hospital_measure.parquet (run src/clean.py first).
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

FIG = Path("reports/figures")

# --- simulation assumption, stated up front so it can be argued with -------------
# Average Medicare payment for a 30-day readmission stay. Swap for your market's
# figure (MedPAC has cited ~$15K; your finance team's cost-per-case is better).
AVG_READMISSION_PAYMENT = 15_200


def load() -> pd.DataFrame:
    path = Path("data/processed/hospital_measure.parquet")
    if not path.exists():
        raise SystemExit("Run `python src/clean.py` first.")
    return pd.read_parquet(path)


def section(title: str) -> None:
    print(f"\n{'='*72}\n{title}\n{'='*72}")


# --------------------------------------------------------------------------------
def penalized_share(df: pd.DataFrame) -> None:
    section("1. Share of hospital-measures worse than expected (ERR > 1.0)")
    scored = df[df["err"].notna()]

    overall = scored["worse_than_expected"].mean()
    print(f"Overall: {overall:.1%} of {len(scored):,} scored hospital-measures\n")

    by_cond = (
        scored.groupby("condition")
        .agg(n=("err", "size"), pct_worse=("worse_than_expected", "mean"), median_err=("err", "median"))
        .sort_values("pct_worse", ascending=False)
    )
    print(by_cond.to_string(formatters={"pct_worse": "{:.1%}".format, "median_err": "{:.3f}".format}))

    # any-measure view: a hospital is "penalized" if ERR > 1 on >= 1 measure
    hosp = scored.groupby("facility_id")["worse_than_expected"].any()
    print(f"\nHospitals worse-than-expected on >=1 measure: {hosp.mean():.1%} of {len(hosp):,}")

    ax = by_cond["pct_worse"].mul(100).plot.barh(color="#c1440e")
    ax.set_xlabel("% of hospitals with ERR > 1.0")
    ax.set_ylabel("")
    ax.set_title("Where hospitals most often exceed expected readmissions")
    plt.tight_layout()
    plt.savefig(FIG / "01_pct_worse_by_condition.png", dpi=130)
    plt.close()


def err_by_characteristic(df: pd.DataFrame) -> None:
    section("2. ERR by hospital characteristic")
    scored = df[df["err"].notna()]

    for col, label in [
        ("ownership_group", "Ownership"),
        ("hospital_type", "Hospital type"),
        ("rating_band", "CMS overall rating"),
    ]:
        tbl = (
            scored.groupby(col, observed=True)
            .agg(n=("err", "size"), median_err=("err", "median"), pct_worse=("worse_than_expected", "mean"))
            .sort_values("median_err", ascending=False)
        )
        print(f"\n{label}:")
        print(tbl.to_string(formatters={"pct_worse": "{:.1%}".format, "median_err": "{:.3f}".format}))

    fig, ax = plt.subplots(figsize=(8, 4.5))
    order = scored.groupby("ownership_group")["err"].median().sort_values().index
    data = [scored.loc[scored["ownership_group"] == g, "err"].dropna() for g in order]
    ax.boxplot(data, tick_labels=order, orientation="horizontal", showfliers=False)
    ax.axvline(1.0, color="#c1440e", ls="--", lw=1, label="expected (ERR = 1.0)")
    ax.set_xlabel("Excess Readmission Ratio")
    ax.set_title("ERR distribution by ownership group")
    ax.legend()
    plt.tight_layout()
    plt.savefig(FIG / "02_err_by_ownership.png", dpi=130)
    plt.close()


def by_state(df: pd.DataFrame) -> None:
    section("3. Worse-than-expected share by state (top / bottom 8)")
    scored = df[df["err"].notna()]
    st = (
        scored.groupby("state")
        .agg(n=("err", "size"), pct_worse=("worse_than_expected", "mean"))
        .query("n >= 30")
        .sort_values("pct_worse", ascending=False)
    )
    fmt = {"pct_worse": "{:.1%}".format}
    print("Highest:\n", st.head(8).to_string(formatters=fmt))
    print("\nLowest:\n", st.tail(8).to_string(formatters=fmt))


def ols_characteristics(df: pd.DataFrame) -> None:
    section("4. OLS: residual ERR vs hospital characteristics")
    try:
        import statsmodels.formula.api as smf
    except ImportError:
        print("statsmodels not installed - skipping (pip install statsmodels)")
        return

    d = df.dropna(subset=["err", "ownership_group", "hospital_type", "condition"]).copy()
    d["rating_band"] = d["rating_band"].astype("object").fillna("unrated")
    model = smf.ols(
        "err ~ C(ownership_group) + C(rating_band) + C(condition) + C(hospital_type)",
        data=d,
    ).fit()
    print(model.summary().tables[1])
    print(f"\nR^2 = {model.rsquared:.3f}  (n = {int(model.nobs):,})")
    print("Interpretation: characteristics explain only a modest slice of the residual\n"
          "variation CMS's risk model leaves behind — most of it is hospital-specific.")


def escape_the_penalty(df: pd.DataFrame) -> None:
    section("5. 'Escape the penalty' simulation")
    sim = df[
        (df["err"] > 1.0)
        & df["n_discharges"].notna()
        & df["excess_readmissions"].notna()
    ].copy()

    # readmissions to avoid to bring predicted down to expected (ERR -> 1.0)
    sim["readmissions_to_avoid"] = np.ceil(sim["excess_readmissions"]).clip(lower=0)
    sim["modeled_dollars"] = sim["readmissions_to_avoid"] * AVG_READMISSION_PAYMENT

    per_hosp = (
        sim.groupby(["facility_id", "facility_name", "state"])
        .agg(
            measures_over=("err", "size"),
            readmissions_to_avoid=("readmissions_to_avoid", "sum"),
            modeled_dollars=("modeled_dollars", "sum"),
        )
        .reset_index()
        .sort_values("modeled_dollars", ascending=False)
    )

    print(f"Hospital-measures with ERR > 1.0 and usable counts: {len(sim):,}")
    print(f"Hospitals in scope: {len(per_hosp):,}")
    print(f"\nMedian readmissions to avoid per penalized hospital: "
          f"{per_hosp['readmissions_to_avoid'].median():.0f}")
    print(f"Median modeled Medicare $ at stake: "
          f"${per_hosp['modeled_dollars'].median():,.0f}  "
          f"(@ ${AVG_READMISSION_PAYMENT:,}/readmission — see assumption in source)")

    print("\nTop 10 hospitals by modeled dollars at stake:")
    print(
        per_hosp.head(10).to_string(
            index=False,
            formatters={"modeled_dollars": "${:,.0f}".format,
                        "readmissions_to_avoid": "{:.0f}".format},
        )
    )

    by_cond = (
        sim.groupby("condition")["readmissions_to_avoid"].sum().sort_values(ascending=False)
    )
    ax = by_cond.plot.bar(color="#1f6f8b")
    ax.set_ylabel("Total readmissions to avoid (all penalized hospitals)")
    ax.set_title("Where the avoidable readmissions concentrate")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(FIG / "05_readmissions_to_avoid_by_condition.png", dpi=130)
    plt.close()

    per_hosp.to_csv("reports/escape_the_penalty_by_hospital.csv", index=False)
    print("\nwrote reports/escape_the_penalty_by_hospital.csv")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    Path("reports").mkdir(exist_ok=True)
    df = load()
    penalized_share(df)
    err_by_characteristic(df)
    by_state(df)
    ols_characteristics(df)
    escape_the_penalty(df)
    print("\nFigures written to reports/figures/. Drop the key ones into the README.")


if __name__ == "__main__":
    main()
