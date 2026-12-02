import jwt

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password


def test_password_hash_verifies_without_storing_plaintext() -> None:
    password = "a-long-test-password-123"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrong-password", hashed)


def test_access_token_contains_subject_and_expiration() -> None:
    token, expires_in = create_access_token("42")
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])

    assert payload["sub"] == "42"
    assert payload["exp"] > payload["iat"]
    assert expires_in == settings.access_token_expire_minutes * 60
