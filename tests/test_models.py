import models


def test_valid_and_invalid_contacts():
    data = {
        "alice": {
            "phone": "+39 333 1234567",
            "email": "Alice@Example.COM",
            "tag": "work",
            "note": "lead",
        },
        "bad_email": {
            "phone": "12345",
            "email": "not-an-email",
            "tag": "friend",
            "note": "",
        },
        "short_phone": {
            "phone": "12",
            "email": "ok@example.com",
            "tag": "friend",
            "note": "",
        },
    }
    valid, errors = models.validate_contacts_dict(data)
    assert "alice" in valid
    assert valid["alice"].email == "alice@example.com"
    assert len(errors) == 2
