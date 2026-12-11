import pytest
from cryptography.fernet import Fernet, InvalidToken

from app.shared.config import Settings
from app.shared.crypto import SecretCipher


def test_round_trip_does_not_store_plaintext() -> None:
    cipher = SecretCipher([Fernet.generate_key().decode()])

    token = cipher.encrypt("hunter2")

    assert "hunter2" not in token
    assert cipher.decrypt(token) == "hunter2"


def test_old_key_still_decrypts_after_rotation() -> None:
    old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    token = SecretCipher([old]).encrypt("hunter2")
    rotated = SecretCipher([new, old])

    assert rotated.decrypt(token) == "hunter2"
    assert SecretCipher([new]).decrypt(rotated.rotate(token)) == "hunter2"


def test_wrong_key_fails() -> None:
    token = SecretCipher([Fernet.generate_key().decode()]).encrypt("hunter2")

    with pytest.raises(InvalidToken):
        SecretCipher([Fernet.generate_key().decode()]).decrypt(token)


def test_settings_parse_comma_separated_keys() -> None:
    first, second = Fernet.generate_key().decode(), Fernet.generate_key().decode()

    settings = Settings(secrets_encryption_key=f"{first}, {second}")

    assert settings.secrets_encryption_keys == [first, second]


def test_settings_reject_invalid_key() -> None:
    with pytest.raises(ValueError, match="Fernet"):
        Settings(secrets_encryption_key="not-a-key")


def test_production_requires_key() -> None:
    with pytest.raises(ValueError, match="SECRETS_ENCRYPTION_KEY"):
        Settings(app_env="production", auth_secret_key="k" * 32)
