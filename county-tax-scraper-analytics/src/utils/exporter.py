"""
CSV export utility for scraped records.

This module handles exporting scraped data to CSV format with a fixed column
order. The column order is strictly defined to ensure consistent output format
across all runs. The exporter handles data cleaning and type conversion.
"""

import csv
import json
import re
from typing import Iterable


def _clean_text(value: str) -> str:
    """
    Normalize whitespace in text values.
    
    This function cleans up text by collapsing multiple whitespace characters
    into single spaces and trimming leading/trailing whitespace. This ensures
    consistent formatting in output files.
    """
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def export_to_csv(records: Iterable[dict], file_path: str):
    """
    Export records to CSV file with fixed column order.
    
    This function exports scraped records to CSV format with a predefined
    column order. The order is fixed to ensure consistency across all exports.
    Complex data types like dictionaries and lists are JSON-encoded as strings.
    
    Changing the FIELDNAMES list will affect the output CSV structure.
    The function automatically creates the output directory if it doesn't exist.
    """
    records = list(records)
    if not records:
        return

    # Create output directory if it doesn't exist
    # This ensures the export doesn't fail if the directory is missing
    from pathlib import Path
    output_dir = Path(file_path).parent
    if output_dir and not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)

    # Fixed column order for consistent output format
    # Changing this list will change the CSV structure
    # The order matches the expected output format for downstream processing
    FIELDNAMES = [
        "County",
        "Municipality",
        "Parcel ID",
        "Owner First Name",
        "Owner Last Name",
        "Owner Status",
        "Property Address",

        # Year-based tax columns (ONLY)
        "2025 Tax Amount", "2025 Tax Status",
        "2024 Tax Amount", "2024 Tax Status",
        "2023 Tax Amount", "2023 Tax Status",
        "2022 Tax Amount", "2022 Tax Status",
        "2021 Tax Amount", "2021 Tax Status",

        "Installment 1 Due Date",
        "Installment 1 Amount",
        "Installment 2 Due Date",
        "Installment 2 Amount",

        "Total Amount Due",
        "Total Interest",
        "Total Penalties",
    ]

    with open(file_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=FIELDNAMES,
            extrasaction="ignore"
        )
        writer.writeheader()

        for record in records:
            row = {}
            for key in FIELDNAMES:
                value = record.get(key)
                if isinstance(value, (dict, list)):
                    row[key] = json.dumps(value, ensure_ascii=False)
                elif isinstance(value, str):
                    row[key] = _clean_text(value)
                elif value is None:
                    row[key] = ""
                else:
                    row[key] = str(value)
            writer.writerow(row)
