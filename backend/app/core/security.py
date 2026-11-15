"""Password / PIN hashing (Argon2id) and opaque token creation + hashing.

Tokens are random strings (not JWT). Only their HMAC-SHA256 hash is stored
(auth_sessions.token_hash, devices.api_key_hash), so a database leak does not expose usable
tokens, and sessions can be revoked server-side.
"""

import hashlib
import hmac
import re
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

_hasher = PasswordHasher()  # Argon2id with library defaults
# Verified against when a username does not exist, so response time doesn't reveal valid usernames.
DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))

MIN_PASSWORD_LENGTH = 8
_PIN_RE = re.compile(r"^\d{4,8}$")


# ------------------------------------------------------------------ passwords
def validate_password_strength(password: str) -> None:
    """Raise ValueError with a user-friendly message if the password is too weak."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if password.isdigit() or password.isalpha():
        raise ValueError("Password must mix letters with digits or symbols.")
    if len(set(password)) < 5:
        raise ValueError("Password is too repetitive.")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (
        VerificationError,
        InvalidHashError,
    ):  # VerifyMismatchError is a VerificationError
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """True when Argon2 parameters were strengthened since this hash was made."""
    return _hasher.check_needs_rehash(password_hash)


# ------------------------------------------------------------------ PIN (fallback check-in)
def validate_pin(pin: str) -> None:
    if not _PIN_RE.match(pin):
        raise ValueError("PIN must be 4 to 8 digits.")


def hash_pin(pin: str) -> str:
    validate_pin(pin)
    return _hasher.hash(
        pin
    )  # short secret: ALSO rate-limit PIN attempts in the API layer


def verify_pin(pin: str, pin_hash: str | None) -> bool:
    if not pin_hash:
        verify_password(pin, DUMMY_HASH)  # keep timing similar
        return False
    return verify_password(pin, pin_hash)


# ------------------------------------------------------------------ tokens / API keys
def generate_token(nbytes: int = 32) -> str:
    """URL-safe random token for user sessions (~43 chars for 32 bytes)."""
    return secrets.token_urlsafe(nbytes)


def generate_device_api_key() -> str:
    """API key for a kiosk. Show it ONCE at creation, store only hash_token(key)."""
    return "dk_" + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Deterministic keyed hash (64 hex chars) so the database can look tokens up by hash."""
    return hmac.new(
        settings.secret_key.encode(), token.encode(), hashlib.sha256
    ).hexdigest()


def tokens_match(token: str, token_hash: str) -> bool:
    return hmac.compare_digest(hash_token(token), token_hash)
