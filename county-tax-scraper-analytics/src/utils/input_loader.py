"""
Input data loading utility for CSV files.

This module handles loading parcel data from CSV input files. It normalizes
county names and preserves leading zeros in parcel IDs by reading them as
strings. The function handles missing or invalid addresses gracefully.
"""

import pandas as pd


def load_parcels_from_csv(file_path: str):
    """
    Load parcel data from CSV file and normalize format.
    
    This function reads a CSV file with columns: County, Parcel Number,
    Owner Name, and Property Address. It normalizes county names to lowercase
    with underscores and preserves leading zeros in parcel IDs by reading
    them as strings rather than numbers.
    
    Changing the column mapping or normalization logic here will affect
    how input data is interpreted. The function handles missing addresses
    by setting them to None when "NO ADDRESS" is detected.
    """
    # Preserve leading zeros in parcel numbers by reading as string
    # This is critical as parcel IDs often start with zeros
    df = pd.read_csv(file_path, dtype={"Parcel Number": str})
    parcels = []
    for _, row in df.iterrows():
        parcels.append({
            "county": row["County"].strip().lower().replace(" ", "_"),
            "parcel_id": str(row["Parcel Number"]).strip(),
            "owner_name": row["Owner Name"],
            "property_address": None if "NO ADDRESS" in str(row["Property Address"]) else row["Property Address"]
        })
    return parcels