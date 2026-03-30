from utils.parsers import parse_currency, parse_years, parse_bool


def test_parse_currency():
    assert parse_currency("$1,234.56") == 1234.56
    assert parse_currency("") is None


def test_parse_years():
    years = parse_years("Delinquent for 2022, 2023")
    assert "2022" in years
    assert "2023" in years


def test_parse_bool():
    assert parse_bool("Yes - Delinquent") is True
    assert parse_bool("No") is False
