"""
Data parsing utilities for converting scraped text to structured data.

This module provides functions for parsing common data types found in tax records:
currency amounts, year values, and boolean flags. The parsers handle various
text formats and normalize them to standard Python types.
"""

import re


def parse_currency(value: str):
    """
    Parse currency value from text string.
    
    This function extracts numeric values from currency strings by removing
    all non-numeric characters except decimal points. It handles formats like
    "$1,234.56", "$1234.56", or "1234.56" and converts them to float.
    
    Changing the regex pattern will affect how currency values are extracted.
    The function returns None for empty or invalid values.
    """
    if not value:
        return None

    cleaned = re.sub(r"[^\d.]", "", value)
    return float(cleaned) if cleaned else None


def parse_years(value: str):
    """
    Extract year values from text string.
    
    This function finds all four-digit year values in a string and returns
    them as a sorted list of unique years. It's used for extracting tax
    years from various text formats.
    
    Modifying the regex pattern will change how years are detected.
    The function returns an empty list if no years are found.
    """
    if not value:
        return []

    years = re.findall(r"\d{4}", value)
    return sorted(list(set(years)))


def parse_bool(value: str):
    """
    Parse boolean value from text string.
    
    This function determines if a text value represents a true condition
    by checking for keywords like "yes" or "delinquent". It's used for
    parsing status flags and boolean fields.
    
    Changing the keywords will affect how boolean values are interpreted.
    The function returns False for empty or unrecognized values.
    """
    if not value:
        return False

    value = value.lower()
    return "yes" in value or "delinquent" in value
