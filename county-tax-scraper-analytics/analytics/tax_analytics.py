"""
Tax Analytics Module
Runs five analytical reports across all scraped county output data:
  1. Highest tax-paying individuals per county
  2. Highest tax-paying entities (trusts, LLCs, corps) per county
  3. Tax burden comparison across municipalities
  4. Delinquency risk profiler (multi-year unpaid patterns)
  5. Year-over-year tax change analysis (2021→2025)

Usage:
    python analytics/tax_analytics.py                    # analyze all outputs
    python analytics/tax_analytics.py --county brown     # single county
    python analytics/tax_analytics.py --top 10           # top N results
"""

import pandas as pd
import numpy as np
from pathlib import Path
import argparse
import sys


# ── Entity detection patterns ──────────────────────────────
ENTITY_PATTERNS = [
    "TRUST", "LLC", "INC", "CORP", "LTD", "LP", "PARTNERS",
    "BANK", "ASSOC", "AUTHORITY", "HOUSING", "CHURCH",
    "COUNTY", "CITY OF", "TOWN OF", "SCHOOL", "FOUNDATION",
    "INVESTMENTS", "PROPERTIES", "HOLDINGS", "REALTY", "DEVELOPMENT",
]


def load_all_outputs(output_dir="outputs", county_filter=None):
    """Load and concatenate all county output CSVs."""
    out = Path(output_dir)
    csvs = sorted(out.glob("*.csv"))
    if not csvs:
        print(f"No output CSVs found in {out}/")
        sys.exit(1)

    frames = []
    for f in csvs:
        df = pd.read_csv(f)
        if county_filter and county_filter.lower() not in df["County"].iloc[0].lower():
            continue
        frames.append(df)

    if not frames:
        print(f"No data found for county filter: {county_filter}")
        sys.exit(1)

    combined = pd.concat(frames, ignore_index=True)

    # Clean tax amount columns — force numeric
    tax_year_cols = [c for c in combined.columns if "Tax Amount" in c]
    for col in tax_year_cols:
        combined[col] = pd.to_numeric(combined[col], errors="coerce").fillna(0)

    combined["Total Amount Due"] = pd.to_numeric(combined["Total Amount Due"], errors="coerce").fillna(0)
    # Forward-fill county names for rows with nulls
    combined["County"] = combined["County"].ffill().fillna("unknown")

    combined["owner_full"] = (
        combined["Owner First Name"].fillna("") + " " + combined["Owner Last Name"].fillna("")
    ).str.strip()

    return combined


def is_entity(name):
    """Check if an owner name looks like a company/trust/organization."""
    if pd.isna(name):
        return False
    upper = str(name).upper()
    return any(p in upper for p in ENTITY_PATTERNS)


# ── Report 1: Top Taxpaying Individuals ────────────────────
def top_individual_taxpayers(df, top_n=10):
    """Highest 2025 tax bills among individual (non-entity) owners."""
    df["is_entity"] = df["Owner Last Name"].apply(is_entity)
    individuals = df[~df["is_entity"]].copy()

    # Deduplicate by parcel (same parcel can have multiple owners)
    deduped = individuals.sort_values("2025 Tax Amount", ascending=False).drop_duplicates(
        subset=["County", "Parcel ID"], keep="first"
    )

    result = deduped.nlargest(top_n, "2025 Tax Amount")[
        ["County", "Municipality", "owner_full", "Property Address",
         "Parcel ID", "2025 Tax Amount", "Total Amount Due"]
    ].reset_index(drop=True)

    result.index += 1
    result.index.name = "Rank"
    return result


# ── Report 2: Top Taxpaying Entities ───────────────────────
def top_entity_taxpayers(df, top_n=10):
    """Highest 2025 tax bills among trusts, LLCs, corps, etc."""
    df["is_entity"] = df["Owner Last Name"].apply(is_entity)
    entities = df[df["is_entity"]].copy()

    deduped = entities.sort_values("2025 Tax Amount", ascending=False).drop_duplicates(
        subset=["County", "Parcel ID"], keep="first"
    )

    result = deduped.nlargest(top_n, "2025 Tax Amount")[
        ["County", "Municipality", "owner_full", "Property Address",
         "Parcel ID", "2025 Tax Amount", "Total Amount Due"]
    ].reset_index(drop=True)

    result.index += 1
    result.index.name = "Rank"
    return result


# ── Report 3: Municipality Tax Burden Comparison ───────────
def municipality_comparison(df):
    """Average and total tax burden per municipality, ranked."""
    # Deduplicate by parcel first
    deduped = df.drop_duplicates(subset=["County", "Parcel ID"], keep="first")

    grouped = (
        deduped.groupby(["County", "Municipality"])
        .agg(
            parcel_count=("Parcel ID", "count"),
            avg_2025_tax=("2025 Tax Amount", "mean"),
            median_2025_tax=("2025 Tax Amount", "median"),
            total_2025_tax=("2025 Tax Amount", "sum"),
            max_2025_tax=("2025 Tax Amount", "max"),
            total_outstanding=("Total Amount Due", "sum"),
        )
        .round(2)
        .sort_values("avg_2025_tax", ascending=False)
        .reset_index()
    )

    return grouped


# ── Report 4: Delinquency Risk Profiler ────────────────────
def delinquency_profiler(df):
    """
    Flag parcels with unpaid taxes across multiple years.
    Risk levels:
      CRITICAL — 2+ years delinquent
      HIGH     — current year delinquent + any historical unpaid
      MODERATE — current year delinquent only
      LOW      — all paid
    """
    deduped = df.drop_duplicates(subset=["County", "Parcel ID"], keep="first").copy()

    status_cols = {
        2025: "2025 Tax Status",
        2024: "2024 Tax Status",
        2023: "2023 Tax Status",
        2022: "2022 Tax Status",
        2021: "2021 Tax Status",
    }

    def is_unpaid(status):
        if pd.isna(status):
            return False
        s = str(status).lower()
        return any(kw in s for kw in ["delinquent", "no payment", "due", "unpaid"])

    for year, col in status_cols.items():
        deduped[f"unpaid_{year}"] = deduped[col].apply(is_unpaid)

    deduped["years_unpaid"] = sum(deduped[f"unpaid_{y}"] for y in status_cols.keys())

    def risk_level(row):
        if row["years_unpaid"] >= 2:
            return "CRITICAL"
        elif row["unpaid_2025"] and row["years_unpaid"] > 1:
            return "HIGH"
        elif row["unpaid_2025"]:
            return "MODERATE"
        return "LOW"

    deduped["risk_level"] = deduped.apply(risk_level, axis=1)

    # Only show at-risk parcels
    at_risk = deduped[deduped["risk_level"] != "LOW"].sort_values(
        ["years_unpaid", "Total Amount Due"], ascending=[False, False]
    )

    result = at_risk[
        ["County", "Municipality", "owner_full", "Parcel ID",
         "years_unpaid", "risk_level", "Total Amount Due",
         "2025 Tax Amount", "2025 Tax Status"]
    ].reset_index(drop=True)

    # Summary
    risk_summary = deduped["risk_level"].value_counts().to_dict()

    return result, risk_summary


# ── Report 5: Year-over-Year Tax Change ────────────────────
def yoy_tax_change(df):
    """
    Compute tax change from 2024 → 2025 per parcel.
    Flags biggest increases and decreases.
    Note: Many 2024 amounts show 0.0 (Paid), so we focus on
    parcels where both years have non-zero amounts.
    """
    deduped = df.drop_duplicates(subset=["County", "Parcel ID"], keep="first").copy()

    # Filter to parcels with meaningful data in both years
    has_both = deduped[
        (deduped["2025 Tax Amount"] > 0) & (deduped["2024 Tax Amount"] > 0)
    ].copy()

    if len(has_both) == 0:
        # Fall back to comparing 2025 vs 2023 if 2024 is all zeros
        has_both = deduped[
            (deduped["2025 Tax Amount"] > 0) & (deduped["2023 Tax Amount"] > 0)
        ].copy()
        compare_year = 2023
        has_both["prior_tax"] = has_both["2023 Tax Amount"]
    else:
        compare_year = 2024
        has_both["prior_tax"] = has_both["2024 Tax Amount"]

    has_both["tax_change"] = has_both["2025 Tax Amount"] - has_both["prior_tax"]
    has_both["pct_change"] = (
        (has_both["tax_change"] / has_both["prior_tax"]) * 100
    ).round(1)

    result = has_both[
        ["County", "Municipality", "owner_full", "Parcel ID",
         "prior_tax", "2025 Tax Amount", "tax_change", "pct_change"]
    ].sort_values("tax_change", ascending=False).reset_index(drop=True)

    result.rename(columns={"prior_tax": f"{compare_year} Tax"}, inplace=True)

    return result, compare_year


# ── Main ───────────────────────────────────────────────────
def run_analytics(output_dir="outputs", county_filter=None, top_n=10, save_dir="analytics"):
    save_path = Path(save_dir)
    save_path.mkdir(exist_ok=True)

    print("=" * 70)
    print("COUNTY TAX ANALYTICS")
    print("=" * 70)

    df = load_all_outputs(output_dir, county_filter)
    print(f"\nLoaded {len(df):,} records across {df['County'].nunique()} counties")
    print(f"Counties: {', '.join(df['County'].unique())}")
    print(f"Municipalities: {df['Municipality'].nunique()}")
    print()

    # ── Report 1 ──
    print("-" * 70)
    print(f"1. TOP {top_n} INDIVIDUAL TAXPAYERS (2025)")
    print("-" * 70)
    individuals = top_individual_taxpayers(df, top_n)
    print(individuals.to_string())
    individuals.to_csv(save_path / "01_top_individual_taxpayers.csv")
    print()

    # ── Report 2 ──
    print("-" * 70)
    print(f"2. TOP {top_n} ENTITY TAXPAYERS (2025)")
    print("-" * 70)
    entities = top_entity_taxpayers(df, top_n)
    print(entities.to_string())
    entities.to_csv(save_path / "02_top_entity_taxpayers.csv")
    print()

    # ── Report 3 ──
    print("-" * 70)
    print("3. TAX BURDEN BY MUNICIPALITY")
    print("-" * 70)
    muni = municipality_comparison(df)
    print(muni.to_string(index=False))
    muni.to_csv(save_path / "03_municipality_comparison.csv", index=False)
    print()

    # ── Report 4 ──
    print("-" * 70)
    print("4. DELINQUENCY RISK PROFILE")
    print("-" * 70)
    at_risk, risk_summary = delinquency_profiler(df)
    print(f"Risk distribution: {risk_summary}")
    print(f"\nAt-risk parcels: {len(at_risk)}")
    if len(at_risk) > 0:
        print(at_risk.head(15).to_string(index=False))
    at_risk.to_csv(save_path / "04_delinquency_risk.csv", index=False)
    print()

    # ── Report 5 ──
    print("-" * 70)
    print("5. YEAR-OVER-YEAR TAX CHANGE")
    print("-" * 70)
    yoy, compare_year = yoy_tax_change(df)
    if len(yoy) > 0:
        print(f"Comparing {compare_year} → 2025 ({len(yoy)} parcels with data in both years)")
        print(f"\nBiggest increases:")
        print(yoy.head(10).to_string(index=False))
        print(f"\nBiggest decreases:")
        print(yoy.tail(10).to_string(index=False))
    else:
        print("Insufficient multi-year data for comparison.")
    yoy.to_csv(save_path / "05_yoy_tax_change.csv", index=False)

    print()
    print("=" * 70)
    print(f"All reports saved to {save_path}/")
    print("=" * 70)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="County Tax Analytics")
    parser.add_argument("--county", help="Filter by county name")
    parser.add_argument("--top", type=int, default=10, help="Top N results (default: 10)")
    parser.add_argument("--output-dir", default="outputs", help="Scraped data directory")
    parser.add_argument("--save-dir", default="analytics", help="Analytics output directory")
    args = parser.parse_args()

    run_analytics(args.output_dir, args.county, args.top, args.save_dir)
