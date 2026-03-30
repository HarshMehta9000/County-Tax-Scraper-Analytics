from validation.match_validator import validate_match


def test_exact_parcel_match():
    input_parcel = {
        "parcel_id": "123-456",
        "owner_name": "John Smith",
        "property_address": "123 Main St"
    }

    scraped = {
        "parcel_id": "123456",
        "owner_name": "John Smith",
        "property_address": "123 Main Street"
    }

    result = validate_match(input_parcel, scraped)
    assert result["match_status"] == "confirmed"
