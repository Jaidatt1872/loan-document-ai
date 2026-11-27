from app.core.security import (
    decrypt_sensitive_value,
    encrypt_sensitive_value,
    hash_password,
    mask_aadhaar,
    mask_account_number,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("MyBankSecret#2026")
    assert hashed != "MyBankSecret#2026"
    assert verify_password("MyBankSecret#2026", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_encryption_round_trip() -> None:
    secret = "ABCDE1234F"
    cipher = encrypt_sensitive_value(secret)
    assert cipher != secret
    assert decrypt_sensitive_value(cipher) == secret


def test_masking_helpers() -> None:
    assert mask_aadhaar("2345 6789 0123") == "XXXX-XXXX-0123"
    assert mask_account_number("001234567890") == "XXXXXXXX7890"
