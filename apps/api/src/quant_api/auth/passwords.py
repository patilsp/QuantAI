"""Argon2id password hashing and constant-time verification (ADR-010)."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_HASHER = PasswordHasher()

# Pre-computed dummy hash to equalize timing when a user email is not found.
_DUMMY_HASH = _HASHER.hash("quant-ai-timing-equalization-dummy-password")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if len(plain_password) < 12:
        raise ValueError("Password must be at least 12 characters long.")
    return _HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    """Verify a password against an Argon2id hash without leaking account existence."""
    target_hash = password_hash or _DUMMY_HASH
    try:
        verified = _HASHER.verify(target_hash, plain_password)
        return bool(verified and password_hash is not None)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
