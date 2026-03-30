from validation.rule_validator import RuleValidator


def test_delinquent_without_amount():
    record = {
        "tax_data": {
            "is_delinquent": True,
            "delinquent_amount": None
        },
        "escrow_data": {}
    }

    validator = RuleValidator()
    result = validator.validate(record)

    assert len(result["validation_errors"]) == 1


def test_interest_without_delinquency():
    record = {
        "tax_data": {
            "is_delinquent": False,
            "interest": 120.50
        },
        "escrow_data": {}
    }

    validator = RuleValidator()
    result = validator.validate(record)

    assert len(result["validation_warnings"]) == 1
