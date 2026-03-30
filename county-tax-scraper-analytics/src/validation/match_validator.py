"""
Data validation and matching utilities.

This module provides functions for normalizing text, calculating similarity
scores, and validating matches between input parcels and scraped candidates.
The matching logic uses fuzzy string matching to handle data variations.

The normalization functions remove formatting differences to enable accurate
comparison. Similarity scoring uses sequence matching to handle typos and
formatting variations.
"""

import re
from difflib import SequenceMatcher
from typing import Dict, Optional


def normalize_text(value: Optional[str]) -> str:
    """
    Normalize text for comparison by removing punctuation and extra whitespace.
    
    This function converts text to lowercase, removes all punctuation, and
    normalizes whitespace. This enables fuzzy matching despite formatting
    differences between input and scraped data.
    
    Changing the normalization rules will affect match accuracy. The current
    rules handle common variations in owner names and addresses.
    """
    if not value:
        return ""

    value = value.lower()
    value = re.sub(r"[^\w\s]", "", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize_parcel_id(parcel_id: Optional[str]) -> str:
    """
    Normalize parcel ID by extracting only numeric characters.
    
    This function removes all non-numeric characters from parcel IDs to handle
    format variations like "1-1360-1" vs "113601". This enables matching even
    when formats differ between input and scraped data.
    
    Modifying this function will affect how parcel IDs are compared. The
    numeric-only approach handles most format variations.
    """
    if not parcel_id:
        return ""

    return re.sub(r"[^\d]", "", parcel_id)


def similarity_score(a: str, b: str) -> float:
    """
    Calculate similarity score between two strings.
    
    This function uses sequence matching to calculate a similarity ratio between
    two strings. The score ranges from 0.0 (completely different) to 1.0
    (identical). It's used for fuzzy matching of owner names and addresses.
    
    The similarity threshold used for matching affects false positive and
    false negative rates. Current thresholds are tuned for real-world data.
    """
    if not a or not b:
        return 0.0

    return SequenceMatcher(None, a, b).ratio()


def validate_match(input_parcel: Dict, scraped_candidate: Dict) -> Dict:
    """
    Validate match between input parcel and scraped candidate.
    
    This function determines if a scraped candidate matches the input parcel
    by comparing parcel ID, owner name, and address. It returns a match
    status with confidence level and details about the match.
    
    Changing the similarity thresholds will affect match sensitivity. Higher
    thresholds reduce false positives but may miss valid matches with data
    variations.
    """
    result = {
        "match_status": "no_match",
        "match_method": None,
        "match_confidence": "low",
        "details": {}
    }

    input_pid = normalize_parcel_id(input_parcel.get("parcel_id"))
    scraped_pid = normalize_parcel_id(scraped_candidate.get("parcel_id"))

    input_owner = normalize_text(input_parcel.get("owner_name"))
    scraped_owner = normalize_text(scraped_candidate.get("owner_name"))

    input_address = normalize_text(input_parcel.get("property_address"))
    scraped_address = normalize_text(scraped_candidate.get("property_address"))

    if input_pid and scraped_pid and input_pid == scraped_pid:
        result.update({
            "match_status": "confirmed",
            "match_method": "parcel_id",
            "match_confidence": "high",
            "details": {"parcel_id_match": True}
        })
        return result

    owner_score = similarity_score(input_owner, scraped_owner)
    address_score = similarity_score(input_address, scraped_address)

    result["details"] = {
        "owner_similarity": round(owner_score, 2),
        "address_similarity": round(address_score, 2)
    }

    if owner_score >= 0.85 and address_score >= 0.7:
        result.update({
            "match_status": "confirmed",
            "match_method": "owner_and_address",
            "match_confidence": "medium"
        })
    elif owner_score >= 0.75 or address_score >= 0.75:
        result.update({
            "match_status": "ambiguous",
            "match_method": "partial_match",
            "match_confidence": "low"
        })

    return result
